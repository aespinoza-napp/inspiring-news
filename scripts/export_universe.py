#!/usr/bin/env python3
"""
The universe's data as files (2026-12-10): what a backend's open map
routes serve, written as files, so the universe built static reads files and
no server answers for it (docs/decisions/deployment.md, "The universe on the
site").

    python3 scripts/export_universe.py --out <dir>                 # from http://localhost:8000/map
    python3 scripts/export_universe.py --out <dir> --map <url>     # another backend's map

It asks the backend, as a reader's browser does, for:

- the map (`/map/articles`)               -> data/articles.json
- what search and For you read            -> data/search.json
  (`/map/offline`: answered in the browser, universe/src/scripts/offline.ts)
- every story's links (`.../{id}/links`)  -> data/links/<id>.json
- every story's words, the site's posts   -> data/text/<id>.json
  (`.../{id}/text`; any other story is a 404, and so it is as a file)
- every photo any of those names           -> images/<file>, or --photos
  (`/map/images/<file>`)

and writes `data/export.json`: when, how many, and which photos. The bytes
are the backend's own, unchanged, so the files say exactly what the backend
says: the universe on the site shows the map as this machine shows it.

With `at_site` (2026-12-14, asked for by the author "in order to save
space"), a photo the site already has is not copied: the map and the links
name the site's own file of that size instead of "/images/<file>", and only
the rest is fetched and written. These are the only two payloads that name
photos; the bytes of every other file are still the backend's own.

Built with `PUBLIC_UNIVERSE_STATIC=1`, the universe reads these paths
(universe/src/scripts/data.ts); scripts/publish_universe.py builds it and
sends both to the site. Standard library only. Exits 1 when the map is empty
or anything it names could not be fetched, so a broken export is never
published.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_MAP = "http://localhost:8000/map"

# The backend's own patterns (src/api/map_routes.py, graph_source.IMAGE_FILE):
# nothing else is fetched or written, so a name can never leave the folder.
STORY_ID = re.compile(r"^[0-9a-f]{16}$")
IMAGE_FILE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}\.(?:png|jpe?g|webp|gif|avif)$")

# Loopback: a few at a time is plenty and spares the backend.
WORKERS = 8

TIMEOUT = 60.0


class ExportFailed(RuntimeError):
    """What made the export incomplete."""


def fetch(base: str, path: str) -> bytes | None:
    """The body of GET base+path, uncompressed; None for a 404."""

    request = urllib.request.Request(base + path, headers={"Accept-Encoding": "identity", "User-Agent": "export-universe"})

    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            if error.code < 500 or attempt == 2:
                raise ExportFailed(f"{path}: {error.code} {error.reason}") from error
        except (urllib.error.URLError, TimeoutError, ConnectionError) as error:
            if attempt == 2:
                raise ExportFailed(f"{path}: {error}") from error
        time.sleep(1 + attempt)

    raise ExportFailed(path)


def photos_in(value, found: set[str]) -> set[str]:
    """Every photo a payload names as a path under the map ("/images/<file>")."""

    if isinstance(value, str):
        if value.startswith("/images/") and IMAGE_FILE.match(value[len("/images/"):]):
            found.add(value[len("/images/"):])
    elif isinstance(value, dict):
        for item in value.values():
            photos_in(item, found)
    elif isinstance(value, list):
        for item in value:
            photos_in(item, found)

    return found


def pointed(value, at_site: dict[str, str]):
    """The payload with every "/images/<file>" the site has as the site's own address of it."""

    if isinstance(value, str):
        if value.startswith("/images/") and value[len("/images/"):] in at_site:
            return at_site[value[len("/images/"):]]
        return value
    if isinstance(value, dict):
        return {key: pointed(item, at_site) for key, item in value.items()}
    if isinstance(value, list):
        return [pointed(item, at_site) for item in value]

    return value


def at_the_site(body: bytes, at_site: dict[str, str] | None, used: set[str]) -> bytes:
    """
    A payload as the site's universe reads it: unchanged without addresses, or
    when it names none of them. The photos it names at the site go into `used`.
    """

    if not at_site:
        return body

    document = json.loads(body)
    used.update(name for name in photos_in(document, set()) if name in at_site)
    changed = pointed(document, at_site)

    return body if changed == document else json.dumps(changed, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def write(path: Path, body: bytes) -> None:

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_bytes(body)
    temporary.replace(path)


def export(base: str, out: Path, get=fetch, log=print, photos_dir: Path | None = None,
           at_site: dict[str, str] | None = None) -> dict:
    """
    Writes the universe's data under `out`, and its photos under `photos_dir`
    (out/images by default); the summary it also writes as data/export.json.
    `at_site`: photo file name -> the site's own address of that file, named
    in its place and never fetched.
    """

    base = base.rstrip("/")
    data = out / "data"
    photos_dir = photos_dir or out / "images"

    body = get(base, "/articles")

    if body is None:
        raise ExportFailed("/articles: 404, no map here")

    document = json.loads(body)
    ids = list(document.get("articles", {}).get("id") or [])

    if not ids:
        raise ExportFailed("the map has no story: nothing to deploy")

    if not all(isinstance(story, str) and STORY_ID.match(story) for story in ids):
        raise ExportFailed("the map names a story by something that is not an id")

    at_site = at_site or {}
    used: set[str] = set()
    body = at_the_site(body, at_site, used)
    document = json.loads(body)
    write(data / "articles.json", body)
    log(f"  the map: {len(ids)} stories, {len(body) / 1e3:.0f} KB")

    searched = get(base, "/offline")

    if searched is None:
        raise ExportFailed("/offline: 404, a backend from before the universe answered its search itself")

    offline = json.loads(searched)

    if [story.get("id") for story in offline.get("articles") or []] != ids:
        raise ExportFailed("/offline does not hold the map's stories: asked between two updates of the graph; run it again")

    write(data / "search.json", searched)
    log(f"  what the search and For you read, {len(searched) / 1e3:.0f} KB")

    photos = photos_in(document, set())

    def story(article_id: str) -> tuple[bytes, bytes | None]:
        links = get(base, f"/articles/{article_id}/links")
        if links is None:
            raise ExportFailed(f"story {article_id} is on the map and has no links")
        return links, get(base, f"/articles/{article_id}/text")

    with ThreadPoolExecutor(WORKERS) as pool:
        stories = list(pool.map(story, ids))

    texts = 0

    for article_id, (links, text) in zip(ids, stories):
        links = at_the_site(links, at_site, used)
        write(data / "links" / f"{article_id}.json", links)
        photos_in(json.loads(links), photos)
        if text is not None:
            write(data / "text" / f"{article_id}.json", text)
            texts += 1

    log(f"  each story's links, and {texts} stories' own words")

    def photo(name: str) -> tuple[str, bytes | None]:
        return name, get(base, f"/images/{name}")

    with ThreadPoolExecutor(WORKERS) as pool:
        fetched = list(pool.map(photo, sorted(photos)))

    missing = [name for name, content in fetched if content is None]

    if missing:
        raise ExportFailed(f"{len(missing)} photos the map names are not served, {missing[0]} first")

    size = 0

    for name, content in fetched:
        write(photos_dir / name, content)
        size += len(content)

    log(f"  {len(fetched)} photos, {size / 1e6:.1f} MB" + (f"; {len(used)} more are the site's own files" if used else ""))

    summary = {
        "exportedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "from": base,
        "stories": len(ids),
        "texts": texts,
        "photos": len(fetched),
        "photoBytes": size,
        "photoNames": [name for name, _ in fetched],
        "photosAtSite": len(used),
        "layout": document.get("layout"),
    }
    write(data / "export.json", json.dumps(summary, indent=1).encode("utf-8"))

    return summary


def main(argv=None) -> int:

    parser = argparse.ArgumentParser(description="Write the universe's data as files, for the universe built static.")
    parser.add_argument("--out", required=True, help="the folder to write into (data/ and images/ under it)")
    parser.add_argument("--photos", help="the folder for the photos, if not <out>/images")
    parser.add_argument("--map", default=DEFAULT_MAP, help=f"the backend's map routes, default {DEFAULT_MAP}")
    args = parser.parse_args(argv)

    out = Path(args.out)

    print(f"Exporting the universe from {args.map} into {out}")

    try:
        summary = export(args.map, out, photos_dir=Path(args.photos) if args.photos else None)
    except ExportFailed as failed:
        print(f"Not exported: {failed}", file=sys.stderr)
        return 1

    print(f"Done: {summary['stories']} stories, {summary['texts']} with their words, {summary['photos']} photos.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
