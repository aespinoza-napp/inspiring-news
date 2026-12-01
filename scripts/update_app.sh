#!/usr/bin/env bash
#
# Bring the app up to date with what the site publishes. Run it after each
# publication:
#
#   ./scripts/update_app.sh
#
# scripts/update_app.py says what it does and takes the options
# (--dry-run to only look). Run from backend/, whose environment has Pillow
# and whose .env it reads.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

cd "$ROOT/backend"
exec uv run --no-sync python "$ROOT/scripts/update_app.py" "$@"
