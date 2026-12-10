#!/usr/bin/env bash
# One update of the deployed universe (2026-12-10; docs/decisions/
# deployment.md, "The universe on Google Cloud, not used"; deploy/universe/README.md). Run as
# root by the updater VM's startup script on every boot - the weekly
# schedule's, or a person's `terraform output update_now` - and the VM
# powers off at the end, whatever happened.
#
#  1. Docker, gcloud and uv, the first time.
#  2. backend/.env, from the committed example; its passwords are made
#     once on this disk and never leave it.
#  3. The seed, the first time: this machine's graph, lake and photos as
#     scripts/gcp_seed.sh uploaded them. Without one, the first update
#     brings every post of the site in from nothing (~40 minutes).
#  4. Neo4j, inference/ and the backend (docker/docker-compose.updater.yml).
#  5. scripts/update_app.py --no-start --no-prototype --no-news: the site's
#     new and changed posts into the graph, their entities read, unchecked;
#     the photos. The same command as after a publication on the laptop.
#  6. What the universe shows, from the backend's own answers:
#     the graph's snapshot (src/services/news_map/snapshot.py) for the
#     search, and the files (scripts/export_universe.py) for the rest.
#  7. The universe built static (PUBLIC_UNIVERSE_STATIC=1).
#  8. Deployed: the search's image (when the code changed), the snapshot,
#     then the site on Firebase Hosting. Nothing is deployed when the
#     export fails, so a broken update leaves the last good universe up.
#  9. A report, gs://<seed bucket>/updates/latest.json; power off.
#
# Configuration, from the startup script (updater/startup.sh.tftpl):
#   PROJECT_ID REGION SEED_BUCKET SNAPSHOT_BUCKET IMAGE_REPO API_SERVICE HOSTING_SITE
# UPDATER_STAY_ON=1 keeps the VM on afterwards, for a person looking at it.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
STATE=/var/lib/universe-updater
WORK="$(mktemp -d /var/tmp/universe-update.XXXXXX)"
BACKEND=http://127.0.0.1:8000

# Pinned, like everything the images use: the universe's own build image
# (docker/caddy.Dockerfile) and backend.Dockerfile's uv.
NODE_IMAGE=node:22.20-alpine3.22
UV_IMAGE=ghcr.io/astral-sh/uv:0.7.2
FIREBASE_TOOLS=firebase-tools@14

STARTED="$(date +%s)"
UPDATED=""      # update_app.py's exit: 0 = the app shows exactly what the site publishes
STORIES=""
DEPLOYED=false
REVISION="$(git -C "$REPO_DIR" rev-parse --short=12 HEAD 2>/dev/null || echo unknown)"

log() { echo "universe-updater: $*"; }

# ---------------------------------------------------------------------
# The end: a report, then power off - also when a step above failed.
# ---------------------------------------------------------------------

report() {
  local status="$1" file="$WORK/report.json"
  python3 - "$file" "$status" "$UPDATED" "$STORIES" "$DEPLOYED" "$REVISION" "$STARTED" <<'PY' || return 0
import json, sys, time
from datetime import datetime, timezone
path, status, updated, stories, deployed, revision, started = sys.argv[1:]
json.dump({
    "finishedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "seconds": int(time.time() - int(started)),
    "exit": int(status),
    "siteInStep": updated == "0",
    "updateExit": int(updated) if updated else None,
    "stories": int(stories) if stories else None,
    "deployed": deployed == "true",
    "revision": revision,
}, open(path, "w"), indent=1)
PY
  gcloud storage cp "$file" "gs://$SEED_BUCKET/updates/latest.json" --quiet >/dev/null 2>&1 || true
  gcloud storage cp "$file" "gs://$SEED_BUCKET/updates/$(date -u +%Y%m%dT%H%M%SZ).json" --quiet >/dev/null 2>&1 || true
}

finish() {
  local status=$?
  report "$status"
  rm -rf "$WORK"
  log "finished with exit $status in $(( $(date +%s) - STARTED )) s (deployed: $DEPLOYED)"
  if [ "${UPDATER_STAY_ON:-}" != 1 ]; then
    log "powering off"
    poweroff
  fi
}
trap finish EXIT

# ---------------------------------------------------------------------
# 1. Tools
# ---------------------------------------------------------------------

install_tools() {
  if ! command -v docker >/dev/null || ! docker compose version >/dev/null 2>&1; then
    log "installing Docker Engine and the compose plugin"
    apt-get update -q
    apt-get install -y -q ca-certificates curl git
    install -m 0755 -d /etc/apt/keyrings
    curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian $(. /etc/os-release && echo "$VERSION_CODENAME") stable" \
      > /etc/apt/sources.list.d/docker.list
    apt-get update -q
    apt-get install -y -q docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  fi

  # Google's Debian images carry it; installed if this one does not.
  if ! command -v gcloud >/dev/null; then
    log "installing the Google Cloud CLI"
    curl -fsSL https://packages.cloud.google.com/apt/doc/apt-key.gpg -o /etc/apt/keyrings/cloud.google.asc
    echo "deb [signed-by=/etc/apt/keyrings/cloud.google.asc] https://packages.cloud.google.com/apt cloud-sdk main" \
      > /etc/apt/sources.list.d/google-cloud-sdk.list
    apt-get update -q
    apt-get install -y -q google-cloud-cli
  fi

  # uv from its image, as backend.Dockerfile takes it: no script piped to a shell.
  if [ ! -x /usr/local/bin/uv ]; then
    log "installing uv"
    local box
    box="$(docker create "$UV_IMAGE" /uv)"
    docker cp "$box:/uv" /usr/local/bin/uv
    docker rm "$box" >/dev/null
  fi
}

# ---------------------------------------------------------------------
# 2. backend/.env
# ---------------------------------------------------------------------

render_env() {
  install -d -m 0700 "$STATE"
  local secrets="$STATE/secrets.env"

  # Made once, kept on this disk: Neo4j takes its password when its volume
  # is new, so it must stay the same. Nothing outside this VM uses them.
  if [ ! -s "$secrets" ]; then
    ( umask 077
      python3 -c 'import secrets
for key in ("NEO4J_PASSWORD", "STORAGE_API_KEY", "SEARXNG_SECRET"):
    print(f"{key}={secrets.token_hex(24)}")' > "$secrets" )
  fi

  local keys="NEO4J_PASSWORD|STORAGE_API_KEY|SEARXNG_SECRET|GRAPH_ENABLED|LAKE_ENABLED|MAP_SOURCE|MAP_SITE_ONLY|MAP_GRAPH_SOURCE_ID|GROQ_API_KEY"

  ( umask 077
    {
      grep -Ev "^($keys)=" "$REPO_DIR/backend/.env-example"
      echo
      echo "# Rendered by deploy/universe/updater/run.sh on every boot - edits are overwritten."
      cat "$secrets"
      echo "GRAPH_ENABLED=true"
      echo "LAKE_ENABLED=true"
      # What the universe shows: the site's posts, from the whole graph.
      echo "MAP_SOURCE=graph"
      echo "MAP_SITE_ONLY=true"
      echo "MAP_GRAPH_SOURCE_ID="
    } > "$REPO_DIR/backend/.env.tmp" )
  mv "$REPO_DIR/backend/.env.tmp" "$REPO_DIR/backend/.env"
}

compose() {
  ( cd "$REPO_DIR/docker"
    # The project name deploy/gcp/'s VM uses: the seed is restored into its
    # volumes (bootstrap.sh seed).
    docker compose -p inspiring-news -f docker-compose.yml -f docker-compose.prod.yml \
      -f docker-compose.updater.yml --env-file ../backend/.env "$@" )
}

# ---------------------------------------------------------------------
# 4. The stack, and waiting for it
# ---------------------------------------------------------------------

wait_for_backend() {
  # inference/ loads its models when it starts: minutes, the first time
  # after they download. /healthz is 503 here anyway (no language model);
  # what matters is Neo4j and inference/ (scripts/update_app.py NEEDED).
  python3 - "$BACKEND" <<'PY'
import json, sys, time, urllib.error, urllib.request
base = sys.argv[1]
for _ in range(180):
    try:
        with urllib.request.urlopen(base + "/healthz", timeout=10) as answer:
            body = json.load(answer)
    except urllib.error.HTTPError as error:
        body = json.loads(error.read() or b"{}")
    except (OSError, ValueError):
        body = {}
    checks = body.get("checks") or {}
    if all((checks.get(name) or {}).get("ok") for name in ("neo4j", "inference")):
        sys.exit(0)
    time.sleep(10)
print("universe-updater: Neo4j or inference/ never answered", file=sys.stderr)
sys.exit(1)
PY
}

# ---------------------------------------------------------------------
# 8. Deploying
# ---------------------------------------------------------------------

deploy_api() {
  local image="$IMAGE_REPO/api:$REVISION" current
  gcloud auth configure-docker "${REGION}-docker.pkg.dev" --quiet >/dev/null 2>&1

  if ! gcloud artifacts docker images describe "$image" >/dev/null 2>&1; then
    log "building the search's image for $REVISION"
    docker build -q -f "$REPO_DIR/docker/universe-api.Dockerfile" -t "$image" "$REPO_DIR/backend" >/dev/null
    docker push -q "$image" >/dev/null
  fi

  current="$(gcloud run services describe "$API_SERVICE" --region "$REGION" --format='value(spec.template.spec.containers[0].image)')"
  if [ "$current" != "$image" ]; then
    log "pointing Cloud Run at $image"
    gcloud run services update "$API_SERVICE" --region "$REGION" --image "$image" --quiet >/dev/null
  fi
}

deploy_hosting() {
  sed -e "s/__SITE__/$HOSTING_SITE/" -e "s/__SERVICE__/$API_SERVICE/g" -e "s/__REGION__/$REGION/g" \
    "$REPO_DIR/deploy/universe/hosting/firebase.json" > "$WORK/firebase.json"

  # firebase-tools signs in as this VM's account (Application Default
  # Credentials, from the metadata server: hence the host's network).
  docker run --rm --network host -v "$WORK:/w" -w /w -v universe-npm-cache:/root/.npm "$NODE_IMAGE" \
    npx --yes "$FIREBASE_TOOLS" deploy --only hosting --project "$PROJECT_ID" --non-interactive \
    --message "universe $REVISION, $STORIES stories"
}

# ---------------------------------------------------------------------

main() {
  log "starting at $REVISION"
  install_tools
  render_env

  log "the seed, where there is none yet"
  SEED_BUCKET="$SEED_BUCKET" bash "$REPO_DIR/deploy/gcp/vm/bootstrap.sh" seed

  log "Neo4j, inference and the backend (the first boot builds them and downloads the models)"
  compose up -d --build --remove-orphans neo4j inference backend
  wait_for_backend

  log "the site's posts into the graph"
  ( cd "$REPO_DIR/backend" && uv sync --frozen --no-dev --quiet )
  set +e
  ( cd "$REPO_DIR/backend" && uv run --no-sync python "$REPO_DIR/scripts/update_app.py" --no-start --no-prototype --no-news )
  UPDATED=$?
  set -e
  # Not in step with the site (a post or a photo that failed) is said in
  # the report and tried again next time; the universe is still deployed
  # with what the backend shows, which is what the laptop would show.
  log "update_app.py exited $UPDATED"

  log "the graph's snapshot"
  compose exec -T backend python -m src.services.news_map.snapshot /app/data/universe-snapshot.json
  docker cp "$(compose ps -q backend):/app/data/universe-snapshot.json" "$WORK/universe-snapshot.json"

  log "the universe's files"
  python3 "$REPO_DIR/scripts/export_universe.py" --out "$WORK/public" --map "$BACKEND/map"
  STORIES="$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["stories"])' "$WORK/public/data/export.json")"

  log "building the universe, static"
  docker run --rm --network host -e PUBLIC_UNIVERSE_STATIC=1 -v "$REPO_DIR/universe:/src:ro" -v "$WORK/build:/out" \
    -v universe-npm-cache:/root/.npm "$NODE_IMAGE" \
    sh -c 'cp -r /src /app && rm -rf /app/node_modules /app/dist && cd /app && npm ci --no-audit --no-fund --silent && npx astro build --outDir /out >/dev/null'
  cp -r "$WORK/build/." "$WORK/public/"

  log "deploying: the search, the snapshot, the site"
  deploy_api
  gcloud storage cp "$WORK/universe-snapshot.json" "gs://$SNAPSHOT_BUCKET/universe-snapshot.json" --quiet
  deploy_hosting
  DEPLOYED=true

  log "deployed $STORIES stories"
}

main "$@"
