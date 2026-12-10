#!/usr/bin/env bash
#
# The one verification command. `make check`, or ./scripts/check.sh.
#
# It exists so nobody - human or agent - has to rediscover that the slow
# model-stack tests are excluded by a registered `slow` marker (not a
# flag to remember), that a growing set of backend tests need the
# inference/ service reachable and skip - rather than fail - when it
# isn't (see backend/tests/conftest.py's require_inference), or that the
# frontend is typechecked from a different directory.
#
# One command means one habit and one unambiguous answer to "am I done".
#
# Usage:
#   ./scripts/check.sh            backend + inference + frontend
#   ./scripts/check.sh fast       invariants only - seconds, no models
#   ./scripts/check.sh backend    backend only
#   ./scripts/check.sh inference  inference only - real models, no mocks
#   ./scripts/check.sh frontend   frontend only
#   ./scripts/check.sh livecheck  the live-conversation listener, no models
#   ./scripts/check.sh universe   the News Universe app (universe/): typecheck
#   ./scripts/check.sh universe-e2e  the same app, built, in headless Chrome (needs Chrome)
#   ./scripts/check.sh wordpress  the universe on a WordPress of its own: the
#                                 plugin, publishing, the page, the publish
#                                 trigger - needs Docker and Chrome
#   ./scripts/check.sh slow       the slow model-stack tests, only
#   ./scripts/check.sh graph      the graph against a real Neo4j - fails,
#                                 not skips, when it is not running
#   ./scripts/check.sh gcp        the Google Cloud deployment against Floci,
#                                 a local emulator - needs Docker only
#   ./scripts/check.sh lake       the lake's lineage holds together (read-only)
#   ./scripts/check.sh e2e        the built frontend in headless Chrome against
#                                 a stub backend: the reader, the job polling

set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET="${1:-all}"

# The `slow` marker is excluded by pyproject's addopts, so no flag to
# remember here. `./scripts/check.sh slow` runs those instead.
PYTEST_ARGS=(-q)

failures=0

step() {
  printf '\n\033[1m==> %s\033[0m\n' "$1"
}

fail() {
  printf '\033[31m✗ %s\033[0m\n' "$1"
  failures=$((failures + 1))
}

pass() {
  printf '\033[32m✓ %s\033[0m\n' "$1"
}

run_fast() {
  step "Invariants (the rules from CLAUDE.md, as tests)"
  if (cd "$ROOT/backend" && uv run pytest tests/test_invariants.py -q); then
    pass "invariants"
  else
    fail "invariants"
  fi
}

run_backend() {
  step "Backend tests"
  if (cd "$ROOT/backend" && uv run pytest "${PYTEST_ARGS[@]}"); then
    pass "backend tests"
  else
    fail "backend tests"
  fi
}

run_slow() {
  step "Slow tests (full model stack over data/raw)"
  if (cd "$ROOT/backend" && uv run pytest -m slow -q); then
    pass "slow tests"
  else
    fail "slow tests"
  fi
}

# Not part of `all`, like `slow`: it needs a running Neo4j, and a check
# that fails on every machine without one trains people to ignore it.
# Asked for explicitly, a missing Neo4j is a failure - the old
# test_connection.py skipped, so it passed whether a database existed or
# not.
run_graph() {
  step "Graph tests (a real Neo4j at NEO4J_URI)"
  if (cd "$ROOT/backend" && uv run pytest -m neo4j -q); then
    pass "graph tests"
  else
    fail "graph tests"
  fi
}

# Not part of `all` either: it needs Docker and pulls two images. The
# Terraform in deploy/gcp/ applied to Floci (a local Google Cloud
# emulator), the VM's .env rendered from the secrets it created, then
# destroyed. See deploy/gcp/emulator-check.sh for what it cannot prove.
run_gcp() {
  step "Google Cloud deployment against Floci (deploy/gcp/)"
  if "$ROOT/deploy/gcp/emulator-check.sh"; then
    pass "gcp deployment (emulated)"
  else
    fail "gcp deployment (emulated)"
  fi
}

run_inference() {
  step "Inference service tests (real models, no mocks)"
  if (cd "$ROOT/inference" && uv run pytest -q); then
    pass "inference tests"
  else
    fail "inference tests"
  fi
}

run_frontend() {
  step "Frontend typecheck"
  if (cd "$ROOT/frontend" && npx tsc --noEmit); then
    pass "frontend typecheck"
  else
    fail "frontend typecheck"
  fi
}

run_lake() {
  step "The lake's integrity (the running stack's lake, else this machine's)"
  # Read-only. Inside the container when it runs: that is where the app's
  # lake is, a named volume this machine's backend/data/lake is not.
  if docker ps --format '{{.Names}}' 2>/dev/null | grep -q '^docker-backend-1$'; then
    if docker exec docker-backend-1 python -m src.services.lake_integrity; then
      pass "lake integrity"
    else
      fail "lake integrity"
    fi
  elif (cd "$ROOT/backend" && uv run python -m src.services.lake_integrity); then
    pass "lake integrity"
  else
    fail "lake integrity"
  fi
}

# The readers' 3D app, a separate Astro project (docs/decisions/news-map.md,
# "The universe"): typechecked from its own directory, like the frontend.
run_universe() {
  step "Universe typecheck"
  if (cd "$ROOT/universe" && npx astro sync >/dev/null && npx tsc --noEmit); then
    pass "universe typecheck"
  else
    fail "universe typecheck"
  fi
}

# The built universe in headless Chrome, on synthetic stories. Not part of
# `all`, for e2e's reasons below.
run_universe_e2e() {
  step "Universe end to end (built, headless Chrome with software WebGL)"
  if (cd "$ROOT" && python3 scripts/e2e_universe.py); then
    pass "universe e2e"
  else
    fail "universe e2e"
  fi
  # As deployed on the site: built static, its data as files.
  step "Universe end to end, built static as deployed"
  if (cd "$ROOT" && python3 scripts/e2e_universe.py --static); then
    pass "universe e2e (static)"
  else
    fail "universe e2e (static)"
  fi
}

# The universe on the site (2026-12-10): wordpress/inspiring-news-universe on
# a WordPress in Docker, scripts/publish_universe.py, the page in Chrome. Its
# own containers on a free port, removed after; not part of `all`.
run_wordpress() {
  step "The universe on a WordPress site (Docker, headless Chrome)"
  if (cd "$ROOT" && python3 scripts/e2e_wordpress.py); then
    pass "wordpress"
  else
    fail "wordpress"
  fi
}

# Builds the frontend and needs Chrome, so not part of `all` (like graph,
# which needs Neo4j). Standard library only.
run_e2e() {
  step "Frontend end to end (built, headless Chrome, stub backend)"
  if (cd "$ROOT" && python scripts/e2e.py); then
    pass "frontend e2e"
  else
    fail "frontend e2e"
  fi
}

# Its own venv: it hears and tells voices apart with models the backend must
# not import (invariant 13). The tests replace every model, so seconds.
run_livecheck() {
  step "Live-conversation listener tests"
  if (cd "$ROOT/livecheck" && uv run --extra test python -m pytest -q); then
    pass "livecheck tests"
  else
    fail "livecheck tests"
  fi
}

case "$TARGET" in
  fast)      run_fast ;;
  slow)      run_slow ;;
  graph)     run_graph ;;
  gcp)       run_gcp ;;
  backend)   run_backend ;;
  inference) run_inference ;;
  frontend)  run_frontend ;;
  livecheck) run_livecheck ;;
  universe)  run_universe ;;
  universe-e2e) run_universe_e2e ;;
  wordpress) run_wordpress ;;
  e2e)       run_e2e ;;
  lake)      run_lake ;;
  all)       run_backend; run_inference; run_frontend; run_livecheck; run_universe ;;
  *)
    echo "Unknown target '$TARGET'. Use: all | fast | slow | graph | gcp | backend | inference | frontend | livecheck | universe | universe-e2e | wordpress | e2e | lake" >&2
    exit 2
    ;;
esac

printf '\n'

if [ "$failures" -gt 0 ]; then
  printf '\033[31m%d check(s) failed.\033[0m\n' "$failures"
  exit 1
fi

printf '\033[32mAll checks passed.\033[0m\n'
