"""
Keeps the app in step with what the site publishes (2026-12-01, asked for
by the author: only the site's own articles in the app, and one command
after each publication, scripts/update_app.py).

    POST /imports/site   every post the site publishes now (wordpress_site.py)
    GET  /imports/site   progress, then each post's result

Given the whole list, it brings in what is new or says something else, and
keeps `site.json`: the posts the app shows (MAP_SITE_ONLY,
news_map/graph_source.py), each at the address its story has in the graph.
A post that is no longer published leaves that list at once. **Nothing is
deleted**: the lake keeps every run and the graph every story.

Each published post is one of:

- `new`: never brought in;
- `moved`: at another address, which is another story in the graph. The
  category is part of a post's address here, so 16 of 187 had moved by
  1 Dec. Its old story is shown until the new one is in, then never;
- `changed`: its title, words or date say something else. WordPress's own
  date does not tell: it called 185 of 187 posts modified, when 35 had a
  new title and none new words (wordpress_site.plain);
- `missing`: brought in before, and not in the graph now;
- `kept`: its story in the graph is a fact-checked one. Bringing it in
  again would replace its verdict with none, so it is shown as it is,
  unless `replace_checked`;
- `same`: nothing to do. Its labels are still brought up to date.

Each entry of `site.json` also carries the post's text and its list of
sources (2026-12-02), which the app shows as the story
(GET /map/articles/{id}/text).

Each is brought in as an export's posts are (wordpress_import.py): enriched,
not fact-checked, never publishable, never evidence. One counts as done only
when the graph has it. The graph's write never fails an analysis
(AnalysisService._store_graph), so a post could be "imported" and never
reach the app; here it is tried again the next time.

What was last brought in is read from `site.json`, and for a post that is
not there, from the lake, which holds the export's import.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from collections import Counter
from logging import getLogger
from pathlib import Path

from src.config.thresholds import PipelineThresholds
from src.models.storage.lineage import DataLayer
from src.services.imports.wordpress import Export, Post, _host
from src.services.imports.wordpress_import import _now, outcome, source_id, to_news
from src.services.imports.wordpress_site import plain
from src.services.reader.views import reader_id

logger = getLogger(__name__)

# What is brought in, in the order a person would want to see it.
BROUGHT_IN = ("new", "moved", "changed", "missing")
KINDS = (*BROUGHT_IN, "kept", "same")

# More posts than this gone at once is more likely a mistake than a choice.
MAX_REMOVALS = 5
MAX_REMOVED_SHARE = 0.1

READ_TIMEOUT = 15.0

NODES = """
MATCH (a:Article)
WHERE a.url CONTAINS $host
RETURN a.url AS url, a.fact_checked AS checked, a.overall_verdict AS verdict
"""


class SiteRefused(ValueError):
    """The list is not one the app can be kept in step with."""


class TooManyRemovals(RuntimeError):
    """The list would take more posts out of the app than is likely on purpose."""


def fingerprint(title: str | None, text: str | None, published_at: str | None) -> str:
    """What a post says: its title, its words and its date, however WordPress dresses them."""

    return hashlib.sha256("\n".join((plain(title), plain(text), (published_at or "")[:19])).encode("utf-8")).hexdigest()


def read_site_file(path: Path) -> dict | None:
    """site.json, or None when there is none. Raises ValueError for one that cannot be read as it."""

    try:
        found = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None

    if not isinstance(found, dict) or not isinstance(found.get("posts"), dict) or not all(
        isinstance(post, dict) and isinstance(post.get("url"), str) for post in found["posts"].values()
    ):
        raise ValueError(f"{path} is not the site's list of posts")

    return found


class SiteSync:

    def __init__(self, analysis_service, graph, lake, path: Path):

        self.analysis_service = analysis_service
        self.graph = graph
        self.lake = lake
        self.path = Path(path)

        self._lock = threading.Lock()
        self._state: dict = {"running": False}

    def state(self) -> dict:

        with self._lock:
            return {**self._state, "results": list(self._state.get("results") or [])}

    # ------------------------------------------------------------------

    def start(self, export: Export, dry: bool = False, allow_removals: bool = False, replace_checked: bool = False) -> dict:
        """
        Compare the list with what is there and, unless `dry`, bring the app
        into step with it in the background. Raises SiteRefused for a list it
        cannot use, TooManyRemovals, RuntimeError while one runs, and
        GraphUnavailable when Neo4j is down: what it could not write there
        would not be in the app.
        """

        host = _host(export.base_url)
        _check(export, host)

        with self._lock:
            if self._state.get("running"):
                raise RuntimeError("The app is already being updated.")
            # Taken now, so that two requests cannot both start.
            before = self._state
            self._state = {"running": True}

        started = False

        try:
            saved = read_site_file(self.path) or {}

            if saved.get("site") not in (None, host):
                raise SiteRefused(f"The app is kept in step with {saved['site']}, not with {host}.")

            known = dict(saved.get("posts") or {})
            kinds, entries = self._plan(export, host, known, replace_checked)
            listed = {str(post.wp_id) for post in export.posts}
            gone = [known[wp_id] for wp_id in known if wp_id not in listed]

            if len(gone) > max(MAX_REMOVALS, int(len(known) * MAX_REMOVED_SHARE)) and not allow_removals:
                raise TooManyRemovals(
                    f"{len(gone)} of the app's {len(known)} posts are not in the list. Nothing was changed: "
                    "if the site did take them down, run it again allowing it."
                )

            plan = {
                "site": host,
                "published": export.items,
                "withoutText": export.items - len(export.posts),
                "counts": {kind: sum(1 for found in kinds.values() if found == kind) for kind in KINDS},
                "posts": [
                    {"wpId": post.wp_id, "kind": kinds[post.wp_id], "title": post.title, "url": post.url}
                    for post in export.posts if kinds[post.wp_id] != "same"
                ],
                "removed": [{"title": post.get("title"), "url": post["url"]} for post in gone],
            }

            if dry:
                return {"dry": True, **plan}

            # What is gone leaves the app now, not after the new ones are in.
            self._save(host, entries)

            todo = [post for kind in BROUGHT_IN for post in export.posts if kinds[post.wp_id] == kind]

            with self._lock:
                self._state = {
                    "running": True, **plan, "total": len(todo), "done": 0,
                    "startedAt": _now(), "finishedAt": None, "error": None, "summary": None, "results": [],
                }

            threading.Thread(
                target=self._run, args=(export, host, todo, kinds, entries), name="site-sync", daemon=True,
            ).start()
            started = True

            return self.state()

        finally:
            if not started:
                with self._lock:
                    self._state = before

    # ------------------------------------------------------------------

    def _plan(self, export: Export, host: str, known: dict[str, dict], replace_checked: bool) -> tuple[dict[int, str], dict[str, dict]]:
        """
        Each post's kind, and what the app shows until it is brought in: its
        story as the graph has it now, if it has one.
        """

        nodes: dict[str, dict] = {}

        for row in self.graph.read(NODES, {"host": host}, timeout=READ_TIMEOUT).rows:
            if _host(str(row["url"])) == host:
                found = nodes.setdefault(reader_id(str(row["url"])), {"url": str(row["url"]), "checked": False})
                found["checked"] = found["checked"] or bool(row.get("checked"))

        earlier = self._from_the_lake(source_id(export)) if any(str(post.wp_id) not in known for post in export.posts) else {}

        kinds: dict[int, str] = {}
        entries: dict[str, dict] = {}

        for post in export.posts:

            wp_id = str(post.wp_id)
            here = nodes.get(reader_id(post.url))
            before = known.get(wp_id) or earlier.get(wp_id)

            if here and here["checked"]:
                kind = "changed" if replace_checked else "kept"
            elif before is None:
                kind = "new"
            elif reader_id(before["url"]) != reader_id(post.url):
                kind = "moved"
            elif here is None:
                kind = "missing"
            elif before.get("fingerprint") != fingerprint(post.title, post.text, post.published_at):
                kind = "changed"
            else:
                kind = "same"

            kinds[post.wp_id] = kind

            if kind in ("kept", "same"):
                entries[wp_id] = _entry(post, (before or {}).get("importedAt"))
            elif kind in ("moved", "changed"):
                shown = before or _entry(post, None)
                if reader_id(shown["url"]) in nodes:
                    entries[wp_id] = {**shown, **_labels(post)}

        return kinds, entries

    def _from_the_lake(self, source: str) -> dict[str, dict]:
        """What was last brought in of each post of this site, by its WordPress id."""

        found: dict[str, tuple[str, dict]] = {}

        for record in self.lake.list(DataLayer.RAW):

            article = record.get("article") or {}
            metadata = article.get("metadata") or {}

            if metadata.get("imported_from") != source or metadata.get("wp_id") is None or not article.get("url"):
                continue

            wp_id, fetched = str(metadata["wp_id"]), str(record.get("fetched_at") or "")

            if wp_id not in found or fetched > found[wp_id][0]:
                found[wp_id] = (fetched, {
                    "url": str(article["url"]),
                    "title": article.get("title"),
                    "fingerprint": fingerprint(article.get("title"), article.get("content"), _utc(article.get("published_at"))),
                    "publishedAt": _utc(article.get("published_at")),
                    "importedAt": fetched or None,
                })

        return {wp_id: entry for wp_id, (_, entry) in found.items()}

    def _run(self, export: Export, host: str, todo: list[Post], kinds: dict[int, str], entries: dict[str, dict]) -> None:

        source = source_id(export)
        thresholds = PipelineThresholds()

        try:
            for post in todo:

                started = time.perf_counter()
                phases: dict[str, dict] = {}

                try:
                    result = self.analysis_service.analyze_news(
                        to_news(post, source),
                        thresholds=thresholds,
                        on_phase=lambda phase, data: phases.__setitem__(phase, data),
                        # As an export's posts (wordpress_import.py): checked
                        # by nobody, never evidence, and with their names.
                        verify=False,
                        remember=False,
                        extractor="wordpress_site",
                        unchecked_entities=True,
                    )
                    if "graph_stored" not in phases:
                        result = {"error": "It was not written to Neo4j: " + str(
                            (phases.get("graph_failed") or {}).get("error") or "the graph is off")}
                except Exception as exc:
                    logger.warning("Bringing in %s failed", post.url, exc_info=True)
                    result = {"error": str(exc)}

                line = {
                    **outcome(post, result), "kind": kinds[post.wp_id], "seconds": round(time.perf_counter() - started, 2),
                }

                if "error" not in result:
                    # Shown from now, and kept if this process stops half way.
                    entries[str(post.wp_id)] = _entry(post, _now())
                    self._save(host, entries)

                with self._lock:
                    self._state["results"].append(line)
                    self._state["done"] += 1

        except Exception as exc:
            logger.exception("Updating the app failed")
            with self._lock:
                self._state["error"] = str(exc)

        finally:
            with self._lock:
                results = self._state["results"]
                failed = [line for line in results if "error" in line]
                self._state["summary"] = {
                    "broughtIn": len(results) - len(failed),
                    "failed": len(failed),
                    "byKind": dict(Counter(line["kind"] for line in results if "error" not in line)),
                    "shown": len(entries),
                }
                self._state["finishedAt"] = _now()
                self._state["running"] = False

    def _save(self, host: str, entries: dict[str, dict]) -> None:
        """Written whole and then put in place: the map reads it while this writes."""

        self.path.parent.mkdir(parents=True, exist_ok=True)
        partial = self.path.with_suffix(".json.part")
        partial.write_text(
            json.dumps({"site": host, "updatedAt": _now(), "posts": entries}, ensure_ascii=False, indent=1), encoding="utf-8",
        )
        os.replace(partial, self.path)


def _check(export: Export, host: str) -> None:

    if not host or not export.posts:
        raise SiteRefused("The list has no site or no posts.")

    if len({post.wp_id for post in export.posts}) != len(export.posts):
        raise SiteRefused("The list has a post twice.")

    for post in export.posts:
        if post.status != "publish":
            raise SiteRefused(f"Post {post.wp_id} is not published ({post.status}).")
        if _host(post.url) != host or not post.url.startswith(("https://", "http://")):
            raise SiteRefused(f"Post {post.wp_id} is not on {host}.")


def _labels(post: Post) -> dict:
    return {"categories": list(post.categories), "tags": list(post.tags)}


def _entry(post: Post, imported_at: str | None) -> dict:

    return {
        "url": post.url,
        "title": post.title,
        "publishedAt": post.published_at,
        **_labels(post),
        "fingerprint": fingerprint(post.title, post.text, post.published_at),
        "importedAt": imported_at,
        # What the app reads as the story (2026-12-02, asked for by the author:
        # "include the text to the news app"): the post's own words as the site
        # publishes them and its list of sources, each {text, url}. Kept in the
        # entry, not beside it, so the text is always that of the version the
        # app shows: a changed post keeps its old entry, old text included,
        # until the new one is in the graph (_plan). The site's own posts only;
        # another outlet's body never leaves the server (map_routes.py).
        "text": post.text,
        "sources": [dict(item) for item in post.source_list],
    }


def _utc(value) -> str | None:
    """The lake's date as a post's is, "2026-11-28T04:30:00+00:00": it may end in "Z"."""

    return value.replace("Z", "+00:00") if isinstance(value, str) else None
