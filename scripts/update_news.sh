#!/usr/bin/env bash
#
# The discovery flow: the news the pipeline proposes, into the lake and the
# knowledge graph - discovered by topic group, ranked, chosen by the AI,
# downloaded and enriched, not fact-checked. ./scripts/update_app.sh runs it
# after the published flow (./scripts/update_site.sh); this runs it alone:
#
#   ./scripts/update_news.sh
#
# scripts/update_news.py says what it does and takes the options
# (--dry-run to only look). Run from backend/, whose .env it reads.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

cd "$ROOT/backend"
exec uv run --no-sync python "$ROOT/scripts/update_news.py" "$@"
