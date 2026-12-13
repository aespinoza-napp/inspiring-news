#!/usr/bin/env bash
#
# Bring the app up to date after each publication: Inspiring News's two
# flows, one after the other. Run it after each publication:
#
#   ./scripts/update_app.sh
#
# The published flow alone is ./scripts/update_site.sh (what inspiringnews.ai
# has published, into the app); the discovery flow alone is
# ./scripts/update_news.sh (the news the pipeline proposes, into the database).
#
# scripts/update_app.py says what it does and takes the options
# (--dry-run to only look). Run from backend/, whose environment has Pillow
# and whose .env it reads.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

cd "$ROOT/backend"
exec uv run --no-sync python "$ROOT/scripts/update_app.py" "$@"
