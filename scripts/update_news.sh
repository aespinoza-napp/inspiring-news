#!/usr/bin/env bash
#
# The news the pipeline proposes, into the lake and the knowledge graph:
# discovered, chosen by the AI, downloaded and enriched, not fact-checked.
# ./scripts/update_app.sh runs it as its last step; this runs it alone:
#
#   ./scripts/update_news.sh
#
# scripts/update_news.py says what it does and takes the options
# (--dry-run to only look). Run from backend/, whose .env it reads.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

cd "$ROOT/backend"
exec uv run --no-sync python "$ROOT/scripts/update_news.py" "$@"
