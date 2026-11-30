"""
/photos: an AI photo for an article, and a person's verdict on it
(src/services/photos/, docs/decisions/photos.md). Registered in main.py,
behind the API key: painting one spends money on Modal's GPU, and the
sessions hold unpublished work.

- GET  /photos/config                                     what can be asked, and whether Modal is set up
- GET  /photos/preprompt                                  the current pre-prompt, every version, the default
- PUT  /photos/preprompt                                  {text, note}: save it as the current one
- GET  /photos/sessions                                   every session, newest first
- POST /photos/sessions                                   {text | draftId, title, indications}: 202, the prompt being written
- GET  /photos/sessions/{id}                              one session
- POST /photos/sessions/{id}/prompt                       {indications}: 202, a new prompt from the model
- PUT  /photos/sessions/{id}/prompt                       {prompt}: a person's edit of the latest, as a new prompt
- POST /photos/sessions/{id}/photos                       {model, gpu, aspect, steps, guidance, seed, count, promptIndex}: 202, painting
- PUT  /photos/sessions/{id}/photos/{pid}/judgement       {verdict, reasons, note}
- GET  /photos/sessions/{id}/photos/{pid}/image           the image
- GET  /photos/summary                                    the verdicts per pre-prompt, per reason, and the cost
- GET  /photos/dataset?format=jsonl|csv&all=false         one row per judged photo
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from fastapi.responses import FileResponse, Response
from pydantic import Field

from src.api.routes import require_storage_key
from src.container import get_draft_store, get_photo_studio
from src.models.photos.photo import ASPECTS, PhotoSessionSummary, PhotoVerdict, VERDICTS
from src.models.writer.draft import CamelModel
from src.services.llms import asked_first
from src.services.photos.painter import GPUS, MODELS, resolve_model
from src.services.photos.preprompt import DEFAULT_PREPROMPT, DEFAULT_PREPROMPT_ID, FIXED_RULES
from src.services.photos.prompt_writer import MAX_ARTICLE_CHARS, MAX_PROMPT_CHARS
from src.services.photos.reasons import PHOTO_REASONS, VERDICT_LABELS
from src.services.photos.store import SessionBusy, SessionNotFound
from src.services.photos.studio import MAX_PHOTOS_PER_REQUEST, MAX_TEXT_CHARS, InvalidRequest, draft_text

router = APIRouter(prefix="/photos", dependencies=[Depends(require_storage_key)])

ID_PATTERN = r"^[0-9a-f]{16}$"

MAX_PREPROMPT_CHARS = 6000

MAX_INDICATIONS_CHARS = 2000

# Steps and guidance per model are painter.MODELS'; these are the
# outer bounds a request is held to before the model's own range.
STEP_RANGE = (1, 50)
GUIDANCE_RANGE = (0.0, 10.0)
DEFAULT_ASPECT = "16:9"


class NewSessionRequest(CamelModel):

    text: str = Field("", max_length=MAX_TEXT_CHARS)

    title: str = Field("", max_length=300)

    # A draft to take the title and text from, when no text is given.
    draft_id: str | None = Field(None, pattern=ID_PATTERN)

    indications: str = Field("", max_length=MAX_INDICATIONS_CHARS)


class PromptRequest(CamelModel):

    indications: str = Field("", max_length=MAX_INDICATIONS_CHARS)


class PromptEdit(CamelModel):

    prompt: str = Field(..., max_length=MAX_PROMPT_CHARS * 2)


class PaintRequest(CamelModel):

    # A model id from painter.MODELS; None, PHOTO_MODEL.
    model: str | None = None

    # A Modal GPU type from painter.GPUS; None, PHOTO_GPU.
    gpu: str | None = None

    aspect: str = DEFAULT_ASPECT

    # None: the model's own default (painter.MODELS).
    steps: int | None = Field(None, ge=STEP_RANGE[0], le=STEP_RANGE[1])

    guidance: float | None = Field(None, ge=GUIDANCE_RANGE[0], le=GUIDANCE_RANGE[1])

    seed: int | None = Field(None, ge=0, lt=2**32 - MAX_PHOTOS_PER_REQUEST)

    count: int = Field(1, ge=1, le=MAX_PHOTOS_PER_REQUEST)

    prompt_index: int | None = Field(None, ge=0)


class JudgementRequest(CamelModel):

    verdict: PhotoVerdict

    reasons: list[str] = Field(default_factory=list, max_length=len(PHOTO_REASONS))

    note: str = Field("", max_length=2000)


class PrepromptRequest(CamelModel):

    text: str = Field(..., min_length=1, max_length=MAX_PREPROMPT_CHARS)

    note: str = Field("", max_length=300)


def _dump(model) -> dict:

    return model.model_dump(mode="json", by_alias=True)


def _session_or_404(session_id: str):

    session = get_photo_studio().store.get(session_id)

    if session is None:
        raise HTTPException(status_code=404, detail="No photo session with this id.")

    return session


def _run(action):
    """The studio's refusals as HTTP: 404, 409 busy, 422 for a request it cannot do."""

    try:
        return action()
    except SessionNotFound:
        raise HTTPException(status_code=404, detail="No photo session (or photo) with this id.")
    except SessionBusy as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    except InvalidRequest as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.get("/config")
def config():

    studio = get_photo_studio()

    return {
        "configured": studio.painter.configured(),
        # The GPUs and models a photo can be asked on, with their prices
        # and defaults (painter.GPUS, MODELS).
        "gpus": [{"gpu": gpu, **details} for gpu, details in GPUS.items()],
        "models": [{"model": model, **details} for model, details in MODELS.items()],
        # The model a prompt goes to first now (Groq's, under Groq first).
        "promptModel": asked_first(studio.writer.llm.local_model) if hasattr(studio.writer.llm, "local_model") else None,
        "aspects": [{"aspect": aspect, "width": width, "height": height} for aspect, (width, height) in ASPECTS.items()],
        "defaults": {"model": studio.default_model, "gpu": studio.default_gpu, "aspect": DEFAULT_ASPECT, "count": 1},
        "limits": {
            "guidance": list(GUIDANCE_RANGE),
            "count": MAX_PHOTOS_PER_REQUEST,
            "articleCharsRead": MAX_ARTICLE_CHARS,
            "promptChars": MAX_PROMPT_CHARS,
        },
        "verdicts": [{"verdict": verdict, "label": VERDICT_LABELS[verdict]} for verdict in VERDICTS],
        "reasons": PHOTO_REASONS,
    }


@router.get("/preprompt")
def get_preprompt():

    store = get_photo_studio().store

    return {
        "current": _dump(store.current_preprompt()),
        "versions": [_dump(version) for version in store.preprompt_versions()],
        "defaultId": DEFAULT_PREPROMPT_ID,
        "defaultText": DEFAULT_PREPROMPT,
        # Shown, not editable: what always holds, whatever the brief says.
        "fixedRules": FIXED_RULES,
    }


@router.put("/preprompt")
def save_preprompt(request: PrepromptRequest):

    if not request.text.strip():
        raise HTTPException(status_code=422, detail="The pre-prompt is empty.")

    get_photo_studio().store.save_preprompt(request.text, request.note)

    return get_preprompt()


@router.get("/sessions")
def list_sessions():

    return {"sessions": [_dump(PhotoSessionSummary.of(session)) for session in get_photo_studio().store.list()]}


@router.post("/sessions", status_code=202)
def create_session(request: NewSessionRequest):

    text, title = request.text, request.title

    if request.draft_id and not text.strip():

        draft = get_draft_store().get(request.draft_id)

        if draft is None:
            raise HTTPException(status_code=404, detail="No draft with this id.")

        draft_title, text = draft_text(draft)
        title = title or draft_title

    studio = get_photo_studio()

    return _dump(_run(lambda: studio.create(text, title=title, draft_id=request.draft_id, indications=request.indications)))


@router.get("/sessions/{session_id}")
def get_session(session_id: str = Path(pattern=ID_PATTERN)):

    return _dump(_session_or_404(session_id))


@router.post("/sessions/{session_id}/prompt", status_code=202)
def write_prompt(request: PromptRequest | None = None, session_id: str = Path(pattern=ID_PATTERN)):

    studio = get_photo_studio()

    return _dump(_run(lambda: studio.write_prompt(session_id, (request or PromptRequest()).indications)))


@router.put("/sessions/{session_id}/prompt")
def edit_prompt(request: PromptEdit, session_id: str = Path(pattern=ID_PATTERN)):

    studio = get_photo_studio()

    return _dump(_run(lambda: studio.edit_prompt(session_id, request.prompt)))


@router.post("/sessions/{session_id}/photos", status_code=202)
def paint(request: PaintRequest | None = None, session_id: str = Path(pattern=ID_PATTERN)):

    request = request or PaintRequest()
    studio = get_photo_studio()
    variant = (resolve_model(request.model) or request.model) if request.model else studio.default_model
    defaults = MODELS.get(variant, MODELS["sd35-large"])

    return _dump(_run(lambda: studio.paint(
        session_id,
        aspect=request.aspect,
        steps=request.steps if request.steps is not None else defaults["steps"],
        guidance=request.guidance if request.guidance is not None else (defaults["guidance"] or 0.0),
        seed=request.seed,
        count=request.count,
        prompt_index=request.prompt_index,
        gpu=request.gpu,
        variant=variant,
    )))


@router.put("/sessions/{session_id}/photos/{photo_id}/judgement")
def judge(
    request: JudgementRequest,
    session_id: str = Path(pattern=ID_PATTERN),
    photo_id: str = Path(pattern=ID_PATTERN),
):

    studio = get_photo_studio()

    return _dump(_run(lambda: studio.judge(session_id, photo_id, request.verdict, request.reasons, request.note)))


@router.get("/sessions/{session_id}/photos/{photo_id}/image")
def image(session_id: str = Path(pattern=ID_PATTERN), photo_id: str = Path(pattern=ID_PATTERN)):

    session = _session_or_404(session_id)
    photo = next((item for item in session.photos if item.id == photo_id), None)
    path = get_photo_studio().store.image_path(session_id, photo.file) if photo else None

    if path is None:
        raise HTTPException(status_code=404, detail="No such photo.")

    return FileResponse(
        path,
        media_type="image/jpeg" if path.suffix == ".jpg" else "image/png",
        filename=f"inspiring-news-{session_id}-{photo_id}{path.suffix}",
        content_disposition_type="inline",
    )


@router.get("/summary")
def summary():

    return get_photo_studio().summary()


@router.get("/dataset")
def dataset(format: str = Query("jsonl", pattern="^(jsonl|csv)$"), all: bool = False):

    studio = get_photo_studio()
    rows = studio.dataset(judged_only=not all)

    if format == "csv":
        return Response(
            studio.as_csv(rows),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="photo-verdicts.csv"'},
        )

    return Response(
        studio.as_jsonl(rows),
        media_type="application/x-ndjson; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="photo-verdicts.jsonl"'},
    )
