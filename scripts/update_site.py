#!/usr/bin/env python3
"""
The published flow alone (2026-12-10): what inspiringnews.ai has already
published, brought into the app. Steps 1-7 of ./scripts/update_app.sh, which
runs this flow and then the discovery flow (./scripts/update_news.sh):

    ./scripts/update_site.sh
    ./scripts/update_site.sh --dry-run           # only say what it would do

1. Reads the site's published posts from its WordPress API (WORDPRESS_URL).
2. Starts what it needs (Neo4j, inference/ and the backend); stops nothing.
3. Says what there is to do.
4. Downloads the new photos and makes their light WebP copies.
5. Brings in what is new or says something else: enriched (topics, names,
   embeddings) into the lake and the graph. No admission and no fact-check:
   the post is published already, and Inspiring News checked its story
   before writing it. A post taken down is no longer shown.
6. Rebuilds the mobile prototype and checks the app shows exactly what the
   site publishes.
7. Publishes the universe on the site, when the two agree and an
   administrator's application password is set.

scripts/update_app.py holds the steps and says more about each. It exits 0
only when the app and the site agree.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import update_app  # noqa: E402 - after the path it is found on


def main(argv=None) -> int:

    args = update_app.options(__doc__, news=False).parse_args(argv)

    # The discovery flow is ./scripts/update_news.sh's.
    args.no_news = True
    args.site_only = True

    return update_app.run(args)


if __name__ == "__main__":
    sys.exit(main())
