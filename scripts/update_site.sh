#!/usr/bin/env bash
#
# The published flow alone: what inspiringnews.ai has already published,
# brought into the app (its posts, photos, the mobile prototype and the
# universe on the site). ./scripts/update_app.sh runs it, then the discovery
# flow (./scripts/update_news.sh); this runs it alone:
#
#   ./scripts/update_site.sh
#
# scripts/update_site.py says what it does and takes the options
# (--dry-run to only look). Run from backend/, whose environment has Pillow
# and whose .env it reads.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

cd "$ROOT/backend"
exec uv run --no-sync python "$ROOT/scripts/update_site.py" "$@"
