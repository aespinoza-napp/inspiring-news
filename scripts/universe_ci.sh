#!/usr/bin/env bash
#
# The universe on the site, updated on a GitHub runner (2026-12-10;
# .github/workflows/universe.yml, docs/decisions/deployment.md, "The
# universe on the site"). Free: a public repository's runner costs nothing,
# and the site keeps the result as files.
#
#   scripts/universe_ci.sh start    # Neo4j, inference/ and the backend, on this machine only
#   scripts/universe_ci.sh update   # scripts/update_app.py: the site's posts in, the universe out
#   scripts/universe_ci.sh stop     # stops them, and leaves the state readable for the cache
#
# The state between runs (the graph, the lake, the photos) is what the
# workflow caches; without it the first run brings in every post again,
# which is slower and the same in the end. Everything listens on 127.0.0.1
# only and lives as long as the job: the Neo4j password below protects
# nothing else, and the backend's key is new on every run.
#
# A graph built here holds the site's posts as they are, unchecked: a
# verdict from an analysis on another machine is not in it.

set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STATE="$ROOT/.universe-state"
LOGS="$ROOT/.universe-logs"
NEO4J_IMAGE="neo4j:5"  # the same as docker/docker-compose.yml's
NEO4J_NAME="universe-neo4j"
NEO4J_PASSWORD="universe-ci-only"

# The runner's ports are free; elsewhere (a rehearsal beside the dev stack)
# they can be moved.
BACKEND_PORT="${UNIVERSE_CI_BACKEND_PORT:-8000}"
INFERENCE_PORT="${UNIVERSE_CI_INFERENCE_PORT:-8001}"
NEO4J_PORT="${UNIVERSE_CI_NEO4J_PORT:-7687}"
export BACKEND_URL="http://127.0.0.1:$BACKEND_PORT"

# The models load for minutes on a fresh runner (several GB to download).
READY_SECONDS=1500

say() { printf '\n== %s\n' "$*"; }

# A service in a process group of its own (setsid), so that stopping it
# stops uv, uvicorn and whatever they started, not only the first of them.
start_service() {  # folder port
  (cd "$ROOT/$1" && exec setsid nohup uv run uvicorn src.main:app --host 127.0.0.1 --port "$2" > "$LOGS/$1.log" 2>&1) &
  echo $! > "$STATE/$1.pid"
}

stop_service() {  # folder
  local file="$STATE/$1.pid" pid
  [ -f "$file" ] || return 0
  pid="$(cat "$file")"
  kill -TERM -- "-$pid" 2>/dev/null || { pkill -TERM -P "$pid" 2>/dev/null; kill -TERM "$pid" 2>/dev/null; } || true
  # Gone before the state is cached: the backend holds the vector store open.
  for _ in $(seq 1 30); do
    pgrep -g "$pid" > /dev/null || kill -0 "$pid" 2>/dev/null || break
    sleep 1
  done
  kill -KILL -- "-$pid" 2>/dev/null || true
  rm -f "$file"
}

start() {
  mkdir -p "$STATE/neo4j" "$STATE/images" "$LOGS" "$ROOT/backend/data/lake" "$ROOT/backend/data/imports" "$ROOT/backend/data/vector_db"

  # backend/.env is not in git; this one is the runner's. The WordPress
  # settings come from the environment (the workflow's secrets), never a file.
  if [ -e "$ROOT/backend/.env" ]; then
    echo "backend/.env exists: this is not a fresh runner. Stopping rather than overwriting it." >&2
    exit 2
  fi
  local key
  key="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
  cat > "$ROOT/backend/.env" <<EOF
# Written by scripts/universe_ci.sh for one GitHub run.
NEO4J_PASSWORD=$NEO4J_PASSWORD
NEO4J_URI=bolt://127.0.0.1:$NEO4J_PORT
INFERENCE_URL=http://127.0.0.1:$INFERENCE_PORT
STORAGE_API_KEY=$key
MAP_SOURCE=graph
MAP_SITE_ONLY=true
MAP_IMAGES_DIR=../.universe-state/images
MAP_GRAPH_LABELS=../research/wordpress-import/data/wordpress-labels.json
EOF

  say "Neo4j"
  docker run -d --name "$NEO4J_NAME" -p "127.0.0.1:$NEO4J_PORT:7687" \
    -e "NEO4J_AUTH=neo4j/$NEO4J_PASSWORD" \
    -e NEO4J_server_memory_heap_initial__size=512m -e NEO4J_server_memory_heap_max__size=1g \
    -e NEO4J_server_memory_pagecache_size=512m \
    -v "$STATE/neo4j:/data" "$NEO4J_IMAGE" > /dev/null

  say "inference/ and the backend"
  (cd "$ROOT/inference" && uv sync --frozen --quiet)
  (cd "$ROOT/backend" && uv sync --frozen --quiet)
  start_service inference "$INFERENCE_PORT"
  start_service backend "$BACKEND_PORT"

  say "Waiting for Neo4j and the models"
  python3 - "$READY_SECONDS" "$BACKEND_URL" <<'PY'
import json, sys, time, urllib.error, urllib.request

deadline = time.monotonic() + float(sys.argv[1])
last = None
while time.monotonic() < deadline:
    try:
        with urllib.request.urlopen(sys.argv[2] + "/healthz", timeout=10) as answer:
            checks = json.load(answer)["checks"]
    except urllib.error.HTTPError as error:
        checks = json.load(error).get("checks", {})
    except (OSError, ValueError):
        checks = {}
    ready = {name: bool(checks.get(name, {}).get("ok")) for name in ("neo4j", "inference")}
    if ready != last:
        print(f"  {ready}", flush=True)
        last = ready
    if all(ready.values()):
        sys.exit(0)
    time.sleep(10)
print("Neo4j or inference/ did not come up: see .universe-logs/.", file=sys.stderr)
sys.exit(1)
PY
}

update() {
  local flags=(--no-start --no-prototype --no-news)

  # As on the laptop, in the backend's environment (update_app.sh): the
  # photos' light copies need its Pillow, not whatever the runner has.
  if [ "${FORCE:-false}" = "true" ]; then
    "$ROOT/scripts/update_app.sh" "${flags[@]}" --no-universe
    python3 "$ROOT/scripts/publish_universe.py" --force --map "$BACKEND_URL/map"
  else
    "$ROOT/scripts/update_app.sh" "${flags[@]}"
  fi
}

stop() {
  stop_service backend
  stop_service inference

  if docker inspect "$NEO4J_NAME" > /dev/null 2>&1; then
    # Stopped, not killed: the store is flushed before it is cached.
    docker stop -t 60 "$NEO4J_NAME" > /dev/null
    docker rm "$NEO4J_NAME" > /dev/null
    # Neo4j wrote it as its own user; the cache reads it as the runner's.
    # Through Docker, which can, rather than sudo, which may ask.
    docker run --rm --entrypoint chown -v "$STATE/neo4j:/data" "$NEO4J_IMAGE" -R "$(id -u):$(id -g)" /data
  fi
}

case "${1:-}" in
  start) start ;;
  update) update ;;
  stop) stop ;;
  *) echo "Use: $0 start | update | stop" >&2; exit 2 ;;
esac
