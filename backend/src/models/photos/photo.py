"""
A photo session: one article's text, the prompts written for its photo,
the photos an image model (SD 3.5 or FLUX.1) painted from them, and a person's verdict on each
(src/services/photos/, docs/decisions/photos.md).

Everything a photo was made from is kept on the photo itself - the exact
prompt, the pre-prompt's id, the size, steps, guidance and seed - so a
verdict can be read later against what produced it, after the session's
prompt has been rewritten or edited many times.

camelCase over the API and on disk, like the drafts (CamelModel).
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from src.models.writer.draft import CamelModel

# What a person says about a photo for its article: publish it as it is,
# close but not this one, or not at all.
PhotoVerdict = Literal["use", "almost", "reject"]

VERDICTS: tuple[PhotoVerdict, ...] = ("use", "almost", "reject")

# Who wrote a prompt: the model, from the article and the pre-prompt, or a
# person editing the model's.
PromptOrigin = Literal["model", "person"]

# What is running on a session now. One at a time, as on a draft.
PhotoBusy = Literal["prompting", "generating"]

Aspect = Literal["16:9", "3:2", "4:5", "1:1", "9:16"]

# About a megapixel each, both sides multiples of 16 (the models' latent
# grid, after the VAE's 8x and the 2x2 patches). 16:9 for the article's header, 4:5 for an
# Instagram post, 9:16 for stories and TikTok. A larger photo costs GPU
# seconds roughly in proportion to its pixels.
ASPECTS: dict[str, tuple[int, int]] = {
    "16:9": (1344, 768),
    "3:2": (1216, 832),
    "4:5": (896, 1120),
    "1:1": (1024, 1024),
    "9:16": (768, 1344),
}


class PhotoPrompt(CamelModel):
    """One prompt for the session's photo, as the model wrote it or a person edited it."""

    # What the image model is asked, in English.
    prompt: str

    # The one moment the photo shows, in a sentence.
    scene: str = ""

    # Why that moment, for this story.
    rationale: str = ""

    # What was left out on purpose, and why.
    avoid: list[str] = Field(default_factory=list)

    # Alt text, in the article's language.
    alt: str = ""

    # The article's language, as the model read it.
    language: str | None = None

    origin: PromptOrigin

    # The model that answered (Groq's, or the local one when Groq could
    # not); None for a person's edit.
    model: str | None = None

    # The pre-prompt it was written under (PrepromptVersion.id). A
    # person's edit keeps the one of the prompt it started from.
    preprompt_id: str

    # This photo's own indications, beside the pre-prompt.
    indications: str = ""

    # How many characters of the article the model was given: the opening,
    # when the article is longer than that.
    read_chars: int = 0

    seconds: float | None = None

    at: str


class PhotoJudgement(CamelModel):

    verdict: PhotoVerdict

    # Ids from PHOTO_REASONS (src/services/photos/reasons.py).
    reasons: list[str] = Field(default_factory=list)

    note: str = ""

    at: str


class Photo(CamelModel):

    id: str

    # The image's file name in the session's folder.
    file: str

    # Which of the session's prompts it was painted from.
    prompt_index: int

    # That prompt's text as sent, and what it was written under: a photo
    # stands on its own, whatever happens to the session's prompts later.
    prompt: str

    prompt_origin: PromptOrigin

    preprompt_id: str

    aspect: Aspect

    width: int

    height: int

    steps: int

    guidance: float

    seed: int

    # Which model was asked for (an id from painter.MODELS, e.g.
    # "sd35-large"), and what the Modal app reported painting with.
    variant: str = "sd35-large"

    model: str

    # The GPU type it was asked on (Modal's name, which sets the price),
    # and the one it ran on as CUDA named it.
    gpu: str

    device: str = ""

    # Seconds the GPU spent painting it, as Modal measured.
    seconds: float | None = None

    # From the request to the answer, as this process measured: a cold
    # start (the GPU's container starting, the weights loading) is in here
    # and not in `seconds`.
    round_trip_seconds: float

    # `seconds` times the GPU's price: the painting only. A cold start and
    # the minutes the container stays up afterwards are billed too.
    cost_usd: float | None = None

    at: str

    judgement: PhotoJudgement | None = None


class PhotoSession(CamelModel):

    id: str

    title: str = ""

    # The article as given (a draft's title, subtitle and body without its
    # [n] citations, or text pasted in).
    text: str

    # The draft it came from, when it did.
    draft_id: str | None = None

    prompts: list[PhotoPrompt] = Field(default_factory=list)

    photos: list[Photo] = Field(default_factory=list)

    busy: PhotoBusy | None = None

    # What the running step is at, e.g. "photo 2 of 3".
    progress: str | None = None

    error: str | None = None

    # The step `error` came from ("prompting", "generating"), so the page
    # shows it beside the button that started it.
    error_step: PhotoBusy | None = None

    created_at: str

    updated_at: str


class PhotoSessionSummary(CamelModel):
    """A row of the sessions list: no text, no prompts."""

    id: str

    title: str

    draft_id: str | None = None

    photos: int

    judged: int

    verdicts: dict[str, int]

    # The newest photo, for a thumbnail.
    latest_photo_id: str | None = None

    busy: PhotoBusy | None = None

    created_at: str

    updated_at: str

    @classmethod
    def of(cls, session: PhotoSession) -> "PhotoSessionSummary":

        verdicts = {verdict: 0 for verdict in VERDICTS}

        for photo in session.photos:
            if photo.judgement is not None:
                verdicts[photo.judgement.verdict] += 1

        return cls(
            id=session.id,
            title=session.title or session.text[:80],
            draft_id=session.draft_id,
            photos=len(session.photos),
            judged=sum(verdicts.values()),
            verdicts=verdicts,
            latest_photo_id=session.photos[-1].id if session.photos else None,
            busy=session.busy,
            created_at=session.created_at,
            updated_at=session.updated_at,
        )


class PrepromptVersion(CamelModel):
    """
    One version of the newsroom's brief for its photos. The id is the
    text's hash, so the same words are always the same version and a photo
    names exactly the brief it was made under.
    """

    id: str

    text: str

    # None for the built-in default, which was never saved.
    saved_at: str | None = None

    note: str = ""
