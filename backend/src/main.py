import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.api import account_routes, draft_routes, map_routes, package_routes, photo_routes, publish_routes, review_routes, rewrite_routes
from src.api.routes import router
from src.config.settings import settings
from src.container import job_store
from src.services.job_journal import JobJournal
from src.services.llms import ask_groq_first, groq_key
from src.services.log_format import configure_logging
from src.services.scraper.request_stats import request_stats
from src.services.scraper.sightings import sightings
from src.services.selection.judgements import selection_judgements
from src.services.selection.rounds import selection_rounds
from src.services.trends.ledger import trend_ledger

# Python's root logger defaults to WARNING, so plain logger.info() calls
# (e.g. src/services/job_runner.py's per-phase timing) would silently
# never print. INFO here makes that timing visible. In text mode uvicorn's
# own access/error logging (which configures itself) is left alone; in
# JSON mode it is routed through the same JSON handler.
configure_logging(settings.LOG_FORMAT)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Groq first (src/services/llms.py): the app's calls only. The harness,
    # the experiments and the scripts never run this, and ask the model
    # they name.
    ask_groq_first(True)

    if groq_key():
        logger.info(
            "LLM: Groq first (%s; GROQ_MODELS %s), else the local model (%s)",
            settings.GROQ_MODEL, settings.GROQ_MODELS or "none", settings.LLM_MODEL,
        )
    else:
        logger.info("LLM: %s only (no GROQ_API_KEY)", settings.LLM_MODEL)

    # Attached at startup rather than built into the container: importing
    # the app (as the API tests do) must not start writing job journals
    # into the real lake. TestClient only runs this when used as a
    # context manager, which those tests do not do.
    if settings.LAKE_ENABLED:
        job_store.attach_journal(
            JobJournal(settings.LAKE_PATH / "journal"),
            keep_finished=settings.JOB_STORE_KEEP_FINISHED,
        )

        # Same reasoning: counts persist only for the real app, so the
        # tests' fetches never land in the lake's stats file.
        request_stats.attach(settings.LAKE_PATH / "stats" / "scraper_requests.json")

        # When ingestion first saw each article, for the freshness report.
        sightings.attach(settings.LAKE_PATH / "stats" / "sightings.json")

        # Every candidate round: what was found, what the AI proposed,
        # what was sent to analysis (src/services/selection/rounds.py).
        selection_rounds.attach(settings.LAKE_PATH / "stats" / "selection")

        # Every judgement made on /discover, as one dataset in the lake
        # (src/services/selection/judgements.py); the rounds from before
        # it, once, the first time the folder has no log.
        selection_judgements.attach(settings.LAKE_PATH / "judgements")

        try:
            selection_judgements.backfill(selection_rounds.list(limit=100_000))
        except Exception:
            logger.warning("Could not backfill the judgements from the rounds", exc_info=True)

        # Which queued article came from which trend, for the writing flow
        # (src/services/trends/ledger.py).
        trend_ledger.attach(settings.LAKE_PATH / "stats" / "trends" / "articles.json")

    yield


app = FastAPI(lifespan=lifespan)

app.include_router(router)

# The writing flow (docs/decisions/writing.md), one module per stage.
app.include_router(draft_routes.router)
app.include_router(review_routes.router)
app.include_router(rewrite_routes.router)
app.include_router(publish_routes.router)
app.include_router(package_routes.router)

# AI photos for an article, and a person's verdict on each
# (docs/decisions/photos.md). Behind the key: a photo is GPU money.
app.include_router(photo_routes.router)

# The readers' news map (docs/goals.md, "News map"): open, like /reader.
app.include_router(map_routes.router)

# Readers' accounts (docs/goals.md, N5): the session cookie, not the key.
app.include_router(account_routes.router)

logger = logging.getLogger(__name__)

# Both of these are safe defaults for localhost and unsafe anywhere else,
# so say so at startup rather than letting the choice be silent.
if settings.STORAGE_API_KEY is None:
    logger.warning(
        "STORAGE_API_KEY is not set: every endpoint is open to anyone who "
        "can reach this process - analyses that cost minutes of CPU and can "
        "start a headless browser, ingestion, the graph console, and "
        "/storage/*, which returns full article bodies and lineage. Set it "
        "before exposing this beyond localhost."
    )

if not settings.URL_GUARD_ENABLED:
    logger.warning(
        "URL_GUARD_ENABLED is false: this service will fetch any URL it is "
        "given, including private and link-local addresses."
    )