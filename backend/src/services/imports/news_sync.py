"""
The news the pipeline proposes, into the database (2026-12-02, asked for by
the author: "preset the pipeline ... according to the actual news proposed by
the pipeline, download them from the web and insert it to the knowledge
graph", enriched and not fact-checked; what is already in the database is
never changed - "we assume them are not change it" - and each run takes only
what is new; the app keeps showing only the site's posts).

    POST /imports/news   discover, let the AI choose, bring in its picks
    GET  /imports/news   progress, then each article's line

Run by scripts/update_news.py, which scripts/update_app.py calls after the
site's posts. For each topic group in turn:

1. **A round** (SelectionService.create_round): the group's sources, read
   from their feeds and section pages, ranked best first, leaving out what
   the lake already holds and what the person marked not for us on
   /discover. Saved with the others and marked `preset: "news"`, so the
   page lists it and a person can still send its picks to a full check.
2. **The AI's choice of it** (start_ai_selection, then polled): the same
   selection /discover asks for, one at a time, so a person's own on that
   page is waited for, never run over.
3. **Each pick**, best first, up to `per_group` (at most 2: the AI proposes
   no more from one topic group, by the author's rule of 10 Nov,
   ai_selector.AI_PICKS_PER_TOPIC):
   - `stored` when the lake or the graph already has it, by host and path:
     never fetched or written again. A graph node is MERGEd by its URL, so
     writing it again would replace what is there, a fact-checked
     article's verdict included. The graph is asked again just before the
     write, since a person may have checked it meanwhile;
   - `analysing` when an analysis of it is queued or running (a person sent
     it from /discover while this ran): left to that full check;
   - else fetched with the extraction cascade (purpose `ingestion`) and
     brought in as the site's posts are (site_sync.py): enriched, through
     admission (recorded, deciding nothing), into the lake and the graph,
     not fact-checked, never publishable, never evidence, with its names.
     It counts only when the graph took it: that write is fail-soft
     (AnalysisService._store_graph).

Every run is kept in `data/imports/news/<id>.json`: its rounds, the AI's
picks and each article's line. What it brings in is in the lake and the
graph; with MAP_SITE_ONLY on, the app shows none of it.
"""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from collections import Counter
from logging import getLogger
from pathlib import Path

from src.config.thresholds import PipelineThresholds
from src.config.topics import TOPIC_GROUPS
from src.services.imports.wordpress_import import _now
from src.services.selection.ai_selector import AI_PICKS_PER_TOPIC
from src.services.scraper.article_stats import comparable_url

logger = getLogger(__name__)

# What the AI proposes from one topic group: at most two, the author's rule
# for a short list (2026-11-10, ai_selector.cap_picks). The first run of 2 Dec
# asked for 4 a group and every round gave 2. Ten a run over the five groups;
# more needs that rule changed, the author's call.
DEFAULT_PER_GROUP = AI_PICKS_PER_TOPIC
MAX_PER_GROUP = AI_PICKS_PER_TOPIC

# How long the AI's choice of one round may take: ten candidates a call at
# AI_SELECTION_TIMEOUT (240 s) each, and room for a person's own selection on
# /discover running first.
CHOICE_SECONDS = 900.0
POLL_SECONDS = 2.0

READ_TIMEOUT = 15.0

PING = "RETURN 1 AS ok"

# Every article the graph holds, by address. Read once a round: a few hundred
# to a few thousand rows.
ARTICLE_URLS = """
MATCH (a:Article)
RETURN a.url AS url
"""


class NewsRefused(ValueError):
    """The request is not one the step can run."""


def _fetcher(analysis_service):
    """The page as an analysis by URL fetches it: the cascade, counted as ingestion."""

    from src.services.fact_checker.retrieval.scraper import EvidenceScraper

    def fetch(url: str):
        return analysis_service.extractor.extract(
            EvidenceScraper.GENERIC_SOURCE, url, PipelineThresholds(), purpose="ingestion",
        )

    return fetch


class NewsSync:

    def __init__(self, selection, analysis_service, graph, lake_urls, folder: Path,
                 fetch=None, busy_urls=None, clock=time.monotonic, pause=time.sleep):
        """
        `selection` is the SelectionService behind /discover; `lake_urls()`
        every article the lake holds by host and path (IngestionService
        .stored_urls); `busy_urls()` those an analysis is queued or running
        for (JobStore.in_flight); `fetch(url)` a News or None, by default the
        extraction cascade.
        """

        self.selection = selection
        self.analysis_service = analysis_service
        self.graph = graph
        self.lake_urls = lake_urls
        self.folder = Path(folder)
        self.fetch = fetch or _fetcher(analysis_service)
        self.busy_urls = busy_urls or set
        self.clock = clock
        self.pause = pause

        self._lock = threading.Lock()
        self._state: dict = {"running": False}

    def state(self) -> dict:

        with self._lock:
            return {
                **self._state,
                "rounds": [dict(round_) for round_ in self._state.get("rounds") or []],
                "results": list(self._state.get("results") or []),
            }

    # ------------------------------------------------------------------

    def start(self, groups: list[str] | None = None, per_group: int = DEFAULT_PER_GROUP, per_source: int = 3,
              min_score: float | None = None, scorer: str = "llm") -> dict:
        """
        Runs in the background; poll state(). `groups`: the positive
        edition's, all five by default, one round each. Raises NewsRefused
        for a request it cannot run, RuntimeError while one runs and
        GraphUnavailable when Neo4j is down.
        """

        groups = list(dict.fromkeys(groups or TOPIC_GROUPS))
        unknown = [group for group in groups if group not in TOPIC_GROUPS]

        if unknown:
            raise NewsRefused(f"Unknown topic groups: {', '.join(unknown)}. Known: {', '.join(TOPIC_GROUPS)}.")

        if not 1 <= per_group <= MAX_PER_GROUP:
            raise NewsRefused(f"Between 1 and {MAX_PER_GROUP} articles a group.")

        if scorer not in ("llm", "laya"):
            raise NewsRefused('The scorer is "llm" or "laya".')

        # GraphUnavailable now, not a failed line per article later: what the
        # graph cannot take is not brought in at all.
        self.graph.read(PING, {}, timeout=READ_TIMEOUT)

        with self._lock:

            if self._state.get("running"):
                raise RuntimeError("The news are already being brought in.")

            self._state = {
                "running": True,
                "id": uuid.uuid4().hex[:16],
                "groups": groups,
                "perGroup": per_group,
                "perSource": per_source,
                "minScore": min_score,
                "scorer": scorer,
                "startedAt": _now(),
                "finishedAt": None,
                "stage": "starting",
                "error": None,
                "summary": None,
                "rounds": [],
                "total": 0,
                "done": 0,
                "results": [],
            }

        threading.Thread(target=self._run, name="news-sync", daemon=True).start()

        return self.state()

    # ------------------------------------------------------------------

    def _run(self) -> None:

        seen: set[str] = set()

        try:
            for group in self._state["groups"]:
                self._group(group, seen)

        except Exception as exc:
            logger.exception("Bringing in the news failed")
            with self._lock:
                self._state["error"] = str(exc)

        finally:
            with self._lock:
                results = self._state["results"]
                failed = [line for line in results if "error" in line]
                self._state["summary"] = {
                    "broughtIn": sum(1 for line in results if line["kind"] == "new" and "error" not in line),
                    "alreadyStored": sum(1 for line in results if line["kind"] == "stored"),
                    "beingAnalysed": sum(1 for line in results if line["kind"] == "analysing"),
                    "failed": len(failed),
                    "roundsFailed": sum(1 for round_ in self._state["rounds"] if round_.get("error")),
                    "byGroup": dict(Counter(line["group"] for line in results if line["kind"] == "new" and "error" not in line)),
                }
                self._state["stage"] = "finished"
                self._state["finishedAt"] = _now()
                record = json.loads(json.dumps({**self._state, "running": False}, default=str))

            # Kept before the run says it ended, so whoever polls for the
            # end finds it on disk, and no other run starts meanwhile.
            self._save(record)

            with self._lock:
                self._state["running"] = False

    def _stage(self, stage: str) -> None:
        with self._lock:
            self._state["stage"] = stage

    def _group(self, group: str, seen: set[str]) -> None:
        """One group's round, the AI's choice of it, and its picks brought in."""

        state = self._state
        line = {"group": group, "roundId": None, "candidates": 0, "picks": 0, "error": None}

        with self._lock:
            state["rounds"].append(line)

        def note(**changes) -> None:
            with self._lock:
                line.update(changes)

        self._stage(f"reading {group}'s sources")

        try:
            round_ = self.selection.create_round([group], None, state["perSource"])
        except Exception as exc:
            logger.warning("The %s round could not be made", group, exc_info=True)
            note(error=f"Its sources could not be read: {exc}")
            return

        round_["preset"] = "news"
        self.selection.rounds.save(round_)
        note(roundId=round_["id"], candidates=len(round_.get("candidates") or []))

        if not round_.get("candidates"):
            return

        self._stage(f"choosing from {group}'s {len(round_['candidates'])}")
        chosen = self._choose(round_["id"])

        if "error" in chosen:
            note(error=chosen["error"])
            return

        titles = {candidate.get("url"): candidate for candidate in round_["candidates"]}
        picks = [pick for pick in chosen.get("picks") or [] if pick.get("url") in titles][: state["perGroup"]]
        note(picks=len(picks), model=chosen.get("model"))

        with self._lock:
            state["total"] += len(picks)

        self._stage(f"bringing in {group}'s picks")
        stored = self._stored()

        for pick in picks:
            self._bring_in(group, round_["id"], pick, titles[pick["url"]], stored, seen)

    def _choose(self, round_id: str) -> dict:
        """The AI's selection of the round, once done: its picks best first, or `error`."""

        from src.services.selection.selection_service import SelectionBusy

        state = self._state
        deadline = self.clock() + CHOICE_SECONDS
        options = {"limit": min(MAX_PER_GROUP, max(state["perGroup"], 1)), "scorer": state["scorer"]}

        if state["minScore"] is not None:
            options["min_score"] = state["minScore"]

        while True:
            try:
                self.selection.start_ai_selection(round_id, **options)
                break
            except SelectionBusy:
                # A person's own selection on /discover: waited for.
                if self.clock() > deadline:
                    return {"error": "Another AI selection kept running; none was made for this round."}
                self.pause(POLL_SECONDS)

        while True:
            chosen = self.selection.get(round_id).get("aiSelection") or {}

            if chosen.get("status") == "done":
                picks = sorted(chosen.get("picks") or [], key=lambda pick: -(pick.get("score") or 0))
                return {**chosen, "picks": picks}

            if chosen.get("status") == "failed":
                return {"error": f"The AI's selection failed: {chosen.get('error') or 'no reason given'}"}

            if self.clock() > deadline:
                return {"error": "The AI's selection did not finish in time."}

            self.pause(POLL_SECONDS)

    def _stored(self) -> set[str]:
        """Every article the lake or the graph holds, by host and path."""

        return set(self.lake_urls()) | self._in_graph()

    def _in_graph(self) -> set[str]:
        """Every article the graph holds now, by host and path."""

        return {
            comparable_url(str(row["url"]))
            for row in self.graph.read(ARTICLE_URLS, {}, timeout=READ_TIMEOUT).rows
            if row.get("url")
        }

    def _bring_in(self, group: str, round_id: str, pick: dict, candidate: dict, stored: set[str], seen: set[str]) -> None:

        url = pick["url"]
        started = time.perf_counter()
        line = {
            "group": group, "roundId": round_id, "url": url, "title": candidate.get("title") or url,
            "source": candidate.get("source"), "score": pick.get("score"), "reason": pick.get("reason"),
        }

        if comparable_url(url) in stored or comparable_url(url) in seen:
            self._line({**line, "kind": "stored", "seconds": 0.0})
            return

        if comparable_url(url) in self.busy_urls():
            self._line({**line, "kind": "analysing", "seconds": 0.0})
            return

        seen.add(comparable_url(url))

        try:
            news = self.fetch(url)

            if news is None:
                result = {"error": "Could not extract the article from its page."}

            elif comparable_url(news.url) in stored or (news.url != url and comparable_url(news.url) in seen):
                # Its page names another address, one the database has.
                self._line({**line, "kind": "stored", "seconds": round(time.perf_counter() - started, 2), "storedAs": news.url})
                return

            elif {comparable_url(url), comparable_url(news.url)} & self.busy_urls():
                # Sent to a full check while it was being fetched.
                self._line({**line, "kind": "analysing", "seconds": round(time.perf_counter() - started, 2)})
                return

            elif {comparable_url(url), comparable_url(news.url)} & self._in_graph():
                # Checked, or brought in, since this round began: never written over.
                self._line({**line, "kind": "stored", "seconds": round(time.perf_counter() - started, 2), "storedAs": news.url})
                return

            else:
                seen.add(comparable_url(news.url))
                news = news.model_copy(update={"metadata": {
                    **(news.metadata or {}), "discovered_by": "news_sync", "round_id": round_id, "group": group,
                    "ai_score": pick.get("score"),
                }})
                phases: dict[str, dict] = {}
                result = self.analysis_service.analyze_news(
                    news,
                    thresholds=PipelineThresholds(),
                    on_phase=lambda phase, data: phases.__setitem__(phase, data),
                    # As the site's posts (site_sync.py): checked by nobody,
                    # never evidence for a later check, with their names.
                    verify=False,
                    remember=False,
                    # Fetched, so the cascade's name, as an analysis by URL records it.
                    extractor="trafilatura",
                    unchecked_entities=True,
                )
                if "error" not in result and "graph_stored" not in phases:
                    result = {"error": "It was not written to Neo4j: " + str(
                        (phases.get("graph_failed") or {}).get("error") or "the graph is off")}

        except Exception as exc:
            logger.warning("Bringing in %s failed", url, exc_info=True)
            result = {"error": str(exc)}

        seconds = round(time.perf_counter() - started, 2)

        if "error" in result:
            self._line({**line, "kind": "new", "seconds": seconds, "error": result["error"]})
            return

        validity = result.get("validity") or {}
        self._line({
            **line,
            "kind": "new",
            "seconds": seconds,
            "title": result.get("title") or line["title"],
            "passedFilters": bool(validity.get("isValid")),
            "rejectedFor": validity.get("reasons") or [],
            "topics": [topic.get("topic") for topic in (result.get("topics") or [])][:3],
            "entities": sum(len(names) for names in (result.get("entities") or {}).values()),
            "runId": (result.get("storage") or {}).get("runId"),
        })

    def _line(self, line: dict) -> None:
        with self._lock:
            self._state["results"].append(line)
            self._state["done"] += 1

    def _save(self, record: dict) -> None:
        """The run as it ended, written whole and then put in place."""

        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            path = self.folder / f"{record['id']}.json"
            partial = path.with_suffix(".json.part")
            partial.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(partial, path)
        except OSError:
            logger.warning("The news run %s could not be kept", record.get("id"), exc_info=True)
