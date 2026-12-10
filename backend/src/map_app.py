"""
The deployed universe's one server-side piece (2026-12-10): the news map's
routes and nothing else, for Cloud Run (docker/universe-api.Dockerfile).

Asked for by the author: the universe on the web with "the minimum things
needed" and resources on demand (docs/decisions/deployment.md, "The
universe on Google Cloud, not used"). Firebase Hosting serves the page, the map, each
story's links and words and the photos as files; only what depends on what
a reader types or follows - the search and For you - needs code, and it is
this: the same routes as the backend's (src/api/map_routes.py), over the
graph's snapshot (MAP_SOURCE=snapshot), so they answer as the backend does.

- **Only the map.** No accounts (there is no database here to keep them
  in, and Cloud Run's disk goes with each instance), no analysis, no lake,
  no key: every route is open, as the map's are on the backend.
- **Twice mounted**: at /map, as the backend has it, and at /api/map, the
  path Firebase Hosting forwards unchanged (deploy/universe/hosting).
- **No OpenAPI page**: nothing here is for a person to browse.
- Scaled to zero: an instance starts on the first search after a quiet
  spell, reads the snapshot (well under a second for the site's posts) and
  answers; GET /healthz reads it too, so a failed start is seen.
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException

from src.api import map_routes
from src.config.settings import settings
from src.container import get_map_index
from src.services.log_format import configure_logging

configure_logging(settings.LOG_FORMAT)

app = FastAPI(title="Inspiring News Universe: search and For you", openapi_url=None, docs_url=None, redoc_url=None)

app.include_router(map_routes.router)
app.include_router(map_routes.router, prefix="/api")


@app.get("/healthz")
def healthz() -> dict:
    """Whether the snapshot is read: 200 with how many stories, else 503 saying why."""

    try:
        with map_routes.graph_reachable():
            stories = len(get_map_index().articles())
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001 - an uptime check wants a status, not a trace
        raise HTTPException(status_code=503, detail=type(exc).__name__)

    return {"status": "ok", "source": settings.MAP_SOURCE, "stories": stories}
