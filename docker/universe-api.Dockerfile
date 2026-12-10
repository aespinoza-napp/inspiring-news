# The deployed universe's search and For you (src/map_app.py), for Cloud
# Run (2026-12-10; docs/decisions/deployment.md, "The universe on Google Cloud, not used").
# Built from backend/ by the updater (deploy/universe/updater/run.sh):
#
#   docker build -f docker/universe-api.Dockerfile backend
#
# The backend's code, without what the map never runs: no headless browser
# (the `browser` extra and its Chromium, most of backend.Dockerfile's
# size), no data but the source list (each source's country dates a story
# by its zone, as on the backend), no .env. The graph is the snapshot file
# Cloud Run mounts from the bucket (MAP_SNAPSHOT), never Neo4j.
# universe-api.Dockerfile.dockerignore, beside this file, says what of
# backend/ is sent to the build.

FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.7.2 /uv /usr/local/bin/uv

WORKDIR /app

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_HTTP_TIMEOUT=180 \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONPATH=/app

# The dependencies alone: src/ is a namespace package read from /app
# (PYTHONPATH), as in backend.Dockerfile, so the project is not installed.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project --no-dev

COPY src ./src
COPY data/sources ./data/sources

# Settings creates data/* on import: the one folder this process writes,
# and the snapshot's site list and labels go to /tmp.
RUN useradd --create-home --uid 10001 universe && chown universe /app/data

ENV PATH="/app/.venv/bin:$PATH" \
    MAP_SOURCE=snapshot \
    MAP_SITE_ONLY=true \
    LOG_FORMAT=json \
    LAKE_ENABLED=false \
    GRAPH_ENABLED=false \
    # Settings refuses to start without one; there is no Neo4j to use it on.
    NEO4J_PASSWORD=unused-there-is-no-neo4j

USER universe

# Cloud Run says which port in $PORT.
CMD ["sh", "-c", "exec uvicorn src.map_app:app --host 0.0.0.0 --port ${PORT:-8080}"]
