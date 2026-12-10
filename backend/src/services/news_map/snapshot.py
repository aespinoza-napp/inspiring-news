"""
The universe's graph as one file (2026-12-10), so the deployed universe
needs no database.

Asked for by the author: the universe on the web "with the minimum things
needed", resources on demand, and the graph updated each publication or
once a week by a machine that runs only while it updates
(docs/decisions/deployment.md, "The universe on Google Cloud, not used"). The graph changes
only then, so a reader never needs Neo4j: what the map read from it the
last time is enough.

- **Written where the graph is** (the updater VM, or this machine):
  `python -m src.services.news_map.snapshot <out.json>` reads the same
  ARTICLES query GraphMapIndex reads, keeps only the rows the map would
  show (with MAP_SITE_ONLY, the site's posts: every node whose host and
  path is a post's, so the map still picks the later of two), and writes
  them with the site's list and the WordPress labels into one JSON file.
  The posts' words and lists of sources are left out: the deployed
  universe serves them as files (scripts/export_universe.py), and search
  and For you never read them.
- **Read in place of Neo4j** (MAP_SOURCE=snapshot, MAP_SNAPSHOT=<file>):
  SnapshotGraph answers GraphMapIndex's one read from the file, so
  everything after the read - place, names, links, search, For you - is
  the graph map's own code on the graph map's own rows. The same rows in
  give the same map out; tests/services/news_map/test_snapshot.py holds
  the two to each other.
- **One file, so one write.** Cloud Storage replaces an object whole, and
  the service reading it (Cloud Run, through a Cloud Storage volume) sees
  the old snapshot or the new one, never the rows of one with the site's
  list of the other. A changed file is read again with the next refresh
  (GraphMapIndex.REFRESH_SECONDS).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
from datetime import datetime, timezone
from logging import getLogger
from pathlib import Path

from src.database.neo4j_client import GraphUnavailable, ReadResult
from src.services.imports.site_sync import read_site_file
from src.services.news_map.graph_source import ARTICLES, READ_TIMEOUT, SiteNotRead
from src.services.reader.views import reader_id

logger = getLogger(__name__)

SNAPSHOT_VERSION = 1

# What a site post keeps in the snapshot: what places it and labels it.
# Its text and sources are served as files by the hosting, never by the
# service that reads this.
LEFT_OUT = ("text", "sources")


def build_snapshot(graph, site_path: str | Path | None, labels_path: str | None,
                   source_id: str | None = None, site_only: bool = False) -> dict:
    """
    The rows GraphMapIndex would read, with what it reads beside them. With
    `site_only`, only the nodes of the site's posts, and no list of them is
    SiteNotRead, as the map itself answers.
    """

    rows = graph.read(ARTICLES, {"source": source_id or None}, timeout=READ_TIMEOUT).rows

    site = read_site_file(Path(site_path)) if site_path else None

    if site_only and site is None:
        raise SiteNotRead("The app shows only what the site publishes, and it has not been read yet.")

    if site_only:
        shown = {reader_id(post["url"]) for post in site["posts"].values()}
        rows = [row for row in rows if reader_id(str(row.get("url"))) in shown]

    if site is not None:
        site = {**site, "posts": {
            key: {field: value for field, value in post.items() if field not in LEFT_OUT}
            for key, post in site["posts"].items()
        }}

    labels = None

    if labels_path:
        try:
            labels = json.loads(Path(labels_path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            # As the map takes it: a missing or broken file is no labels.
            logger.warning("Snapshot: the WordPress labels at %s could not be read", labels_path, exc_info=True)

    return {
        "snapshot": SNAPSHOT_VERSION,
        "createdAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sourceId": source_id or None,
        "siteOnly": bool(site_only),
        "rows": rows,
        "site": site,
        "labels": labels,
    }


def _atomic_write(path: Path, text: str) -> None:

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


def write_snapshot(document: dict, path: str | Path) -> Path:
    """The snapshot as one file, replaced whole."""

    path = Path(path)
    # default=str: a date the driver returned as an object rather than the
    # ISO string the writer stores (graph_writer._iso) is kept as text.
    _atomic_write(path, json.dumps(document, ensure_ascii=False, separators=(",", ":"), default=str))

    return path


class SnapshotGraph:
    """
    Stands in for GraphClient where the graph is a snapshot file: it
    answers ARTICLES from the file's rows, `$source` applied as the query
    applies it, and keeps the site's list and the labels it carries as
    files beside it (`site_path`, `labels_path`) for GraphMapIndex to read
    as it reads them from the backend's disk.

    A file that is missing or cannot be read is GraphUnavailable, as Neo4j
    down is: before the first read the map answers 503, after it the last
    read is served.
    """

    def __init__(self, path: str | Path, unpack_dir: str | Path):

        self.path = Path(path)
        self.unpack_dir = Path(unpack_dir)
        self.site_path = self.unpack_dir / "site.json"
        self.labels_path = self.unpack_dir / "labels.json"

        self._lock = threading.Lock()
        self._stamp: tuple[int, int] | None = None
        self._rows: list[dict] = []

    def read(self, query: str, params: dict | None = None, timeout: float | None = None,
             max_rows: int | None = None) -> ReadResult:

        if query != ARTICLES:
            raise ValueError("A snapshot answers the map's read of its articles only.")

        rows = self._load()
        source = (params or {}).get("source")
        found = [dict(row) for row in rows if source is None or row.get("source_id") == source]

        return ReadResult(["url"], found[:max_rows] if max_rows is not None else found, False, [])

    def _load(self) -> list[dict]:

        with self._lock:

            try:
                stat = self.path.stat()
            except OSError as exc:
                raise GraphUnavailable(f"the snapshot {self.path} cannot be read: {exc}") from exc

            stamp = (stat.st_mtime_ns, stat.st_size)

            if stamp == self._stamp:
                return self._rows

            try:
                document = json.loads(self.path.read_text(encoding="utf-8"))
                version = document.get("snapshot")
                rows = document["rows"]
                if version != SNAPSHOT_VERSION or not isinstance(rows, list):
                    raise ValueError(f"not a snapshot of version {SNAPSHOT_VERSION}")
            except (OSError, ValueError, KeyError, AttributeError) as exc:
                raise GraphUnavailable(f"the snapshot {self.path} cannot be read: {exc}") from exc

            # Written only when they change, so their stamps - part of the
            # map's version and ETag - move with the snapshot alone.
            self._unpack(self.site_path, document.get("site"))
            self._unpack(self.labels_path, document.get("labels") or {"articles": {}})

            self._rows = [row for row in rows if isinstance(row, dict)]
            self._stamp = stamp

            logger.info("News map: snapshot of %s, %d articles", document.get("createdAt"), len(self._rows))

            return self._rows

    @staticmethod
    def _unpack(path: Path, content) -> None:

        if content is None:
            path.unlink(missing_ok=True)
            return

        text = json.dumps(content, ensure_ascii=False, sort_keys=True)

        try:
            if path.read_text(encoding="utf-8") == text:
                return
        except OSError:
            pass

        _atomic_write(path, text)

    def verify_connection(self) -> None:
        self._load()

    def close(self) -> None:
        pass


def main(argv=None) -> int:
    """Writes the snapshot of the graph this process is configured for."""

    parser = argparse.ArgumentParser(description="Write the universe's graph as one file (MAP_SOURCE=snapshot).")
    parser.add_argument("out", help="the file to write, e.g. /app/data/universe-snapshot.json")
    args = parser.parse_args(argv)

    from src.config.settings import settings
    from src.container import get_graph_client

    try:
        document = build_snapshot(
            get_graph_client(), settings.SITE_PATH, settings.MAP_GRAPH_LABELS or None,
            source_id=settings.MAP_GRAPH_SOURCE_ID or None, site_only=settings.MAP_SITE_ONLY,
        )
    except (GraphUnavailable, SiteNotRead, ValueError) as exc:
        print(f"No snapshot: {exc}", file=sys.stderr)
        return 1

    if not document["rows"]:
        print("No snapshot: the map would show no story.", file=sys.stderr)
        return 1

    path = write_snapshot(document, args.out)
    posts = len((document["site"] or {}).get("posts") or {})
    print(f"{path}: {len(document['rows'])} graph articles"
          + (f" for the site's {posts} posts" if document["siteOnly"] else "") + f", {path.stat().st_size / 1e6:.1f} MB")

    return 0


if __name__ == "__main__":
    sys.exit(main())
