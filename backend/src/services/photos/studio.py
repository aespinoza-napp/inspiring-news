"""
The photo studio behind /photos (docs/decisions/photos.md): an article's
text to a prompt (PhotoPromptWriter, an LLM under the pre-prompt), the
prompt to photos (ModalPainter: SD 3.5 or FLUX.1 on Modal, on the GPU chosen), and a person's
verdict on each, counted per pre-prompt so the brief can be judged by
what it produced.

Writing a prompt and painting run in the background (PhotoStore's
`busy`), because a cold GPU takes minutes; a verdict is immediate, and
allowed while a later photo of the same session is still being painted.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import logging
import re
import secrets
import threading
from collections import Counter

from src.models.photos.photo import ASPECTS, Photo, PhotoJudgement, PhotoPrompt, PhotoSession, VERDICTS
from src.services.photos.painter import GPUS, MODELS, NOT_CONFIGURED, ModalPainter, resolve_model
from src.services.photos.preprompt import DEFAULT_PREPROMPT_ID
from src.services.photos.prompt_writer import MAX_PROMPT_CHARS, PhotoPromptWriter
from src.services.photos.reasons import PHOTO_REASONS, REASON_IDS, REASON_PART
from src.services.photos.store import PhotoStore, SessionNotFound, new_id, now

logger = logging.getLogger(__name__)

MAX_TEXT_CHARS = 40_000

MAX_PHOTOS_PER_REQUEST = 4

# One photo at a time from this process: the Modal app runs one container
# per GPU type (max_containers=1, the cost cap), so a second request would
# only queue there, waiting, and run past its timeout.
_PAINTING = threading.Lock()

# A draft cites its sources as [1] or [1, 3]; not words of the article.
_CITATION = re.compile(r"\s*\[\d+(?:\s*[,-]\s*\d+)*\]")


def draft_text(draft) -> tuple[str, str]:
    """A draft's title, and its title, subtitle and body without citations, as the article."""

    content = draft.content
    body = _CITATION.sub("", content.body or "")

    return content.title, "\n\n".join(part for part in (content.title, content.subtitle, body) if part.strip())


class InvalidRequest(ValueError):
    pass


class PhotoStudio:

    def __init__(
        self,
        store: PhotoStore,
        writer: PhotoPromptWriter,
        painter: ModalPainter,
        default_gpu: str = "A10",
        default_model: str = "sd35-large",
    ):

        self.store = store
        self.writer = writer
        self.painter = painter
        # What the page starts on (PHOTO_GPU, PHOTO_MODEL; a model by its id
        # or its Hugging Face repository). An unknown name falls back rather
        # than stopping the backend - and says so, since a silent fallback
        # paints with a model nobody chose.
        self.default_gpu = default_gpu if default_gpu in GPUS else "A10"
        self.default_model = resolve_model(default_model) or "sd35-large"

        if default_gpu not in GPUS:
            logger.warning("PHOTO_GPU=%r is not one of %s: /photos starts on the A10", default_gpu, ", ".join(GPUS))
        if resolve_model(default_model) is None:
            logger.warning("PHOTO_MODEL=%r is not one of %s: /photos starts on sd35-large", default_model, ", ".join(MODELS))

    # ------------------------------------------------------------------
    # Sessions and prompts
    # ------------------------------------------------------------------

    def create(self, text: str, title: str = "", draft_id: str | None = None, indications: str = "") -> PhotoSession:
        """A new session, its first prompt being written in the background."""

        text = text.strip()

        if not text:
            raise InvalidRequest("Give the article's text, or a draft to take it from.")

        created = now()

        session = PhotoSession(
            id=new_id(),
            title=title.strip()[:300],
            text=text[:MAX_TEXT_CHARS],
            draft_id=draft_id,
            created_at=created,
            updated_at=created,
        )

        self.store.save(session)

        return self.write_prompt(session.id, indications)

    def write_prompt(self, session_id: str, indications: str = "") -> PhotoSession:
        """A new prompt from the model, under the current pre-prompt; appended, never replacing one."""

        session = self._session(session_id)
        preprompt = self.store.current_preprompt()

        def work() -> None:

            prompt = self.writer.write(
                session.text,
                preprompt.text,
                preprompt.id,
                title=session.title,
                indications=indications,
            )

            self.store.update(session_id, lambda current: current.prompts.append(prompt))

        return self.store.run_in_background(session_id, "prompting", work)

    def edit_prompt(self, session_id: str, text: str) -> PhotoSession:
        """
        A person's version of the latest prompt, appended as a prompt of
        its own (`origin: person`): the model's stays, so what the model
        wrote and what a person changed can be told apart in the verdicts.
        """

        text = " ".join(text.split())

        if not text:
            raise InvalidRequest("The prompt is empty.")

        if len(text) > MAX_PROMPT_CHARS:
            raise InvalidRequest(f"Keep the prompt under {MAX_PROMPT_CHARS} characters: the models' T5 encoder reads about that much.")

        def change(session: PhotoSession) -> None:

            if session.busy == "prompting":
                raise InvalidRequest("A prompt is being written: wait for it, then edit that one.")

            base = session.prompts[-1] if session.prompts else None

            if base is not None and base.prompt == text:
                raise InvalidRequest("That is the prompt as it is.")

            session.prompts.append(
                PhotoPrompt(
                    prompt=text,
                    scene=base.scene if base else "",
                    rationale=base.rationale if base else "",
                    avoid=list(base.avoid) if base else [],
                    alt=base.alt if base else "",
                    language=base.language if base else None,
                    origin="person",
                    model=None,
                    preprompt_id=base.preprompt_id if base else self.store.current_preprompt().id,
                    indications=base.indications if base else "",
                    read_chars=base.read_chars if base else 0,
                    at=now(),
                )
            )

        return self.store.update(session_id, change)

    # ------------------------------------------------------------------
    # Painting
    # ------------------------------------------------------------------

    def paint(
        self,
        session_id: str,
        aspect: str,
        steps: int,
        guidance: float,
        seed: int | None = None,
        count: int = 1,
        prompt_index: int | None = None,
        gpu: str | None = None,
        variant: str | None = None,
    ) -> PhotoSession:
        """
        `count` photos of one prompt (the latest unless `prompt_index`),
        one after another, each saved as it arrives so the page shows it
        and it can be judged while the next is painted. Seeds are `seed`,
        `seed + 1`, ...; a random one when none is given, recorded either
        way, so any photo can be painted again. On `gpu` with `variant`,
        the defaults when None.
        """

        gpu = gpu or self.default_gpu
        variant = resolve_model(variant) or variant if variant else self.default_model

        if aspect not in ASPECTS:
            raise InvalidRequest(f"Unknown aspect {aspect!r}.")

        if gpu not in GPUS:
            raise InvalidRequest(f"Unknown GPU {gpu!r}: one of {', '.join(GPUS)}.")

        if variant not in MODELS:
            raise InvalidRequest(f"Unknown model {variant!r}: one of {', '.join(MODELS)}.")

        low, high = MODELS[variant]["stepRange"]

        if not low <= steps <= high:
            raise InvalidRequest(f"{MODELS[variant]['label']} takes {low} to {high} steps.")

        if MODELS[variant]["guidance"] is None:
            # Distilled without guidance (SD 3.5 Large Turbo, FLUX.1
            # [schnell]): whatever was sent, none is used, and the record
            # says so.
            guidance = 0.0

        if not 1 <= count <= MAX_PHOTOS_PER_REQUEST:
            raise InvalidRequest(f"Between 1 and {MAX_PHOTOS_PER_REQUEST} photos at a time.")

        if not self.painter.configured():
            raise InvalidRequest(NOT_CONFIGURED)

        session = self._session(session_id)

        if not session.prompts:
            raise InvalidRequest("There is no prompt yet: write one first.")

        index = len(session.prompts) - 1 if prompt_index is None else prompt_index

        if not 0 <= index < len(session.prompts):
            raise InvalidRequest("No prompt with that number.")

        prompt = session.prompts[index]
        width, height = ASPECTS[aspect]
        first_seed = seed if seed is not None else secrets.randbelow(2**32 - MAX_PHOTOS_PER_REQUEST)

        def work() -> None:

            for number in range(count):

                self.store.update(session_id, lambda current: setattr(current, "progress", f"photo {number + 1} of {count}"))

                with _PAINTING:
                    painted = self.painter.paint(prompt.prompt, width, height, steps, guidance, first_seed + number, gpu=gpu, model=variant)

                photo_id = new_id()
                file = self.store.save_image(session_id, photo_id, painted.data, "jpg" if painted.format == "jpeg" else "png")

                photo = Photo(
                    id=photo_id,
                    file=file,
                    prompt_index=index,
                    prompt=prompt.prompt,
                    prompt_origin=prompt.origin,
                    preprompt_id=prompt.preprompt_id,
                    aspect=aspect,
                    width=painted.width,
                    height=painted.height,
                    steps=steps,
                    guidance=guidance,
                    seed=painted.seed,
                    variant=variant,
                    model=painted.model,
                    gpu=gpu,
                    device=painted.device,
                    seconds=painted.seconds,
                    round_trip_seconds=painted.round_trip_seconds,
                    cost_usd=(
                        round(painted.seconds * GPUS[gpu]["usdPerSecond"], 5) if painted.seconds is not None else None
                    ),
                    at=now(),
                )

                self.store.update(session_id, lambda current: current.photos.append(photo))

        return self.store.run_in_background(session_id, "generating", work)

    # ------------------------------------------------------------------
    # Verdicts
    # ------------------------------------------------------------------

    def judge(self, session_id: str, photo_id: str, verdict: str, reasons: list[str], note: str = "") -> PhotoSession:
        """A person's verdict on one photo; a second one replaces the first."""

        if verdict not in VERDICTS:
            raise InvalidRequest(f"Unknown verdict {verdict!r}.")

        unknown = [reason for reason in reasons if reason not in REASON_IDS]

        if unknown:
            raise InvalidRequest(f"Unknown reasons: {', '.join(unknown)}.")

        def change(session: PhotoSession) -> None:

            photo = next((item for item in session.photos if item.id == photo_id), None)

            if photo is None:
                raise SessionNotFound(photo_id)

            photo.judgement = PhotoJudgement(
                verdict=verdict,
                reasons=list(dict.fromkeys(reasons)),
                note=note.strip()[:2000],
                at=now(),
            )

        return self.store.update(session_id, change)

    # ------------------------------------------------------------------
    # What the verdicts say
    # ------------------------------------------------------------------

    def summary(self) -> dict:
        """
        The verdicts counted per pre-prompt version, per who wrote the
        prompt, and per reason - with the reasons of the photos not used
        split by part (the prompt or the image), which says which to
        change next - and what the photos cost on the GPU.
        """

        photos = [(session, photo) for session in self.store.list() for photo in session.photos]

        def tally(items) -> dict:

            judged = [photo for photo in items if photo.judgement is not None]
            counts = Counter(photo.judgement.verdict for photo in judged)

            return {
                "photos": len(items),
                "judged": len(judged),
                **{verdict: counts.get(verdict, 0) for verdict in VERDICTS},
                # Share of the judged ones worth using as they are.
                "useRate": round(counts.get("use", 0) / len(judged), 3) if judged else None,
            }

        versions = {version.id: version for version in self.store.preprompt_versions()}
        current = self.store.current_preprompt()
        used = {photo.preprompt_id for _, photo in photos}

        preprompts = []

        # The built-in brief first, as the baseline every saved one is
        # measured against; then the saved ones as they were saved.
        for version_id in dict.fromkeys([DEFAULT_PREPROMPT_ID, *versions, *sorted(used), current.id]):

            version = versions.get(version_id) or self.store.preprompt(version_id)

            preprompts.append({
                "id": version_id,
                "savedAt": version.saved_at if version else None,
                "note": version.note if version else "",
                "isDefault": version_id == DEFAULT_PREPROMPT_ID,
                "current": version_id == current.id,
                "excerpt": (version.text[:160] if version else "(text not kept)"),
                **tally([photo for _, photo in photos if photo.preprompt_id == version_id]),
            })

        reason_counts = Counter(
            reason for _, photo in photos if photo.judgement for reason in photo.judgement.reasons
        )

        not_used = [photo for _, photo in photos if photo.judgement and photo.judgement.verdict != "use"]

        def naming(part: str) -> int:
            return sum(1 for photo in not_used if any(REASON_PART.get(reason) == part for reason in photo.judgement.reasons))

        seconds = [photo.seconds for _, photo in photos if photo.seconds is not None]

        # The GPU's seconds per step and megapixel, measured per model and
        # GPU: what the page estimates the next photo's time and cost from.
        # A diffusion step costs about in proportion to the pixels, and a
        # photo to its steps; each GPU and model at its own speed.
        timed = [photo for _, photo in photos if photo.seconds is not None]
        rates = {}

        for photo in timed:
            entry = rates.setdefault(f"{photo.variant}/{photo.gpu}", {"variant": photo.variant, "gpu": photo.gpu, "photos": 0, "seconds": 0.0, "work": 0.0, "usd": 0.0})
            entry["photos"] += 1
            entry["seconds"] += photo.seconds
            entry["work"] += photo.steps * photo.width * photo.height / 1e6
            entry["usd"] += photo.cost_usd or 0.0

        return {
            "preprompts": preprompts,
            "byOrigin": {
                origin: tally([photo for _, photo in photos if photo.prompt_origin == origin])
                for origin in ("model", "person")
            },
            "reasons": [{**reason, "count": reason_counts.get(reason["id"], 0)} for reason in PHOTO_REASONS],
            "notUsed": {
                "photos": len(not_used),
                "namingPrompt": naming("prompt"),
                "namingImage": naming("image"),
                "namingNeither": sum(
                    1 for photo in not_used
                    if not any(REASON_PART.get(reason) in ("prompt", "image") for reason in photo.judgement.reasons)
                ),
            },
            "cost": {
                "photos": len(photos),
                "gpuSeconds": round(sum(seconds), 1),
                "usd": round(sum(photo.cost_usd or 0.0 for _, photo in photos), 4),
                "medianSeconds": sorted(seconds)[len(seconds) // 2] if seconds else None,
                "rates": [
                    {
                        "variant": entry["variant"],
                        "gpu": entry["gpu"],
                        "photos": entry["photos"],
                        "seconds": round(entry["seconds"], 1),
                        "usd": round(entry["usd"], 4),
                        "secondsPerStepMegapixel": round(entry["seconds"] / entry["work"], 4) if entry["work"] else None,
                    }
                    for entry in rates.values()
                ],
            },
        }

    def dataset(self, judged_only: bool = True) -> list[dict]:
        """One row per photo: what it was made from, and the verdict."""

        rows = []

        for session in sorted(self.store.list(), key=lambda item: item.created_at):

            text_hash = hashlib.sha256(session.text.encode("utf-8")).hexdigest()[:16]

            for photo in session.photos:

                if judged_only and photo.judgement is None:
                    continue

                prompt = session.prompts[photo.prompt_index] if 0 <= photo.prompt_index < len(session.prompts) else None
                judgement = photo.judgement

                rows.append({
                    "session_id": session.id,
                    "photo_id": photo.id,
                    "title": session.title,
                    "draft_id": session.draft_id,
                    "text_sha256": text_hash,
                    "text_excerpt": session.text[:300],
                    "preprompt_id": photo.preprompt_id,
                    "prompt_origin": photo.prompt_origin,
                    "prompt_model": prompt.model if prompt else None,
                    "indications": prompt.indications if prompt else "",
                    "scene": prompt.scene if prompt else "",
                    "prompt": photo.prompt,
                    "aspect": photo.aspect,
                    "width": photo.width,
                    "height": photo.height,
                    "steps": photo.steps,
                    "guidance": photo.guidance,
                    "seed": photo.seed,
                    "variant": photo.variant,
                    "image_model": photo.model,
                    "gpu": photo.gpu,
                    "device": photo.device,
                    "seconds": photo.seconds,
                    "cost_usd": photo.cost_usd,
                    "verdict": judgement.verdict if judgement else None,
                    "reasons": list(judgement.reasons) if judgement else [],
                    "note": judgement.note if judgement else "",
                    "judged_at": judgement.at if judgement else None,
                    "image": f"images/{session.id}/{photo.file}",
                })

        return rows

    @staticmethod
    def as_jsonl(rows: list[dict]) -> str:

        return "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)

    @staticmethod
    def as_csv(rows: list[dict]) -> str:

        buffer = io.StringIO()

        if not rows:
            return ""

        writer = csv.DictWriter(buffer, fieldnames=list(rows[0]))
        writer.writeheader()

        for row in rows:
            writer.writerow({**row, "reasons": "|".join(row["reasons"])})

        return buffer.getvalue()

    # ------------------------------------------------------------------

    def _session(self, session_id: str) -> PhotoSession:

        session = self.store.get(session_id)

        if session is None:
            raise SessionNotFound(session_id)

        return session
