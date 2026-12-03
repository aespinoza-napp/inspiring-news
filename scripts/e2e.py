#!/usr/bin/env python3
"""
End-to-end checks of the frontend, as a reader and a poller meet it:
`./scripts/check.sh e2e`.

    python scripts/e2e.py [--no-build]

The frontend has no test runner and takes no dependency beyond next and
react (frontend/CLAUDE.md), so this is the standard library and a headless
Chrome: it builds the frontend, serves it with `next start` against a stub
backend run here, and reads the pages as a browser renders them
(`--dump-dom`, after the page's scripts ran).

What it holds:

- **The polling incident** (frontend/CLAUDE.md, "Two things that must not
  be removed"): /api/jobs/<id> polled twice must reach the backend twice
  and return its newer answer. Next.js caches GET fetches by default, and
  the route's `cache: "no-store"` is what stops it; without it the second
  poll returned the first, stale snapshot - reproduced live once.
- **The polling hook's `cancelled` guard** (the second of those two
  things): a job started on the Analyze page whose first poll is still in
  flight when the page is left must not go on polling. Driven over the
  DevTools protocol (`--remote-debugging-pipe`): the stub holds that poll
  for three seconds, the page navigates away meanwhile, and no poll may
  arrive afterwards; without the guard one arrives every second. Once for
  a single job (`useAnalysisJob`) and once in bulk mode
  (`useBatchAnalysisJobs`, the same guard).
- **The reader in its three languages**: the feed, an article with its
  verdict panel and the badge links to the guide, the guide, a story and
  a withdrawn story's real 404, the RSS feed and the sitemap (well-formed
  XML, absolute links), and an operator page still in English.
- **You against the AI on /discover** (docs/decisions/selection.md, "The
  person against the AI"): two picks ticked with a note and recorded blind
  reach the backend as such, with two reasons pressed at once (why this
  one and not another); a story marked not for us, with why, stays in the
  list untickable and shows in what the ranking was taught; asked for its five, the AI reads the round
  and **Analyse stays disabled while it does** (the 2026-11-24 bug: a
  round sent meanwhile was recorded as the person's alone); the comparison
  then shows, a kept photo relayed as an image through the rounds proxy
  and a feed's picture shown from its own link.
- **The universe's link and robots.txt**: /universe redirects to the
  address in the environment, whatever its URL asks for, and robots.txt
  lets a crawler read only pages served without the password, with the
  sitemap's absolute address.
- **A story from a trend loads nothing from TikTok until the reader
  clicks** (docs/decisions/trends.md, "The story"): Chrome is told that
  tiktok.com is a local port that only counts connections - http, https
  or a preconnect alike. Rendered, the facade is there and nothing
  connected; clicked (over the DevTools protocol), the player's iframe
  appears and TikTok is connected to.

Not in `./scripts/check.sh` (all): it builds the frontend (a minute) and
needs Chrome, like `graph` needs Neo4j, and a POSIX system. Exits 1
when a check fails, 2 when Chrome is missing, the server never answers
or it is run on Windows.
"""

from __future__ import annotations

import argparse
import base64
import fcntl
import json
import re
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import xml.dom.minidom
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"

STORY_ID = "0123456789abcdef"
ARTICLE_ID = "fedcba9876543210"

SUMMARY = {
    "overall": "UNVERIFIED", "display": "UNVERIFIED", "confidence": 0.62, "claimsTotal": 4, "claimsChecked": 2,
    "counts": {"TRUE": 1}, "notJudged": 1, "searchUnavailable": 1, "llmUnreachable": 0, "noAnswer": 0,
    "sourcesCited": 1, "belowAnchorFloor": False,
}
CARD = {
    "id": ARTICLE_ID, "url": "https://elpais.com/a", "headline": "Las renovables superan al carbón",
    "titleExtracted": True, "source": {"id": "elpais", "name": "El País", "domain": "elpais.com"},
    "language": "es", "topic": "Energy", "publishedAt": "2026-10-01T08:00:00", "checkedAt": "2026-10-02T09:00:00",
    "excerpt": "Por primera vez, las renovables generaron más que el carbón.", "verdict": SUMMARY,
}
SOURCE = {
    "url": "https://ine.es/x", "title": "Informe anual", "domain": "ine.es", "origin": "web",
    "publishedAt": "2026-09-12T00:00:00", "snippet": "", "cited": True, "stance": "supports",
    "quote": "generaron el 52%", "reliabilityKnown": False, "foundBy": ["anchor"],
    "scores": {"relevance": 0.7, "pertinence": 0.6, "semantic": 0.8, "lexical": 0.5, "recency": 0.9, "reliability": 0.5},
}
ARTICLE = {
    **CARD, "author": "Ana Pérez", "summary": "Por primera vez...", "topics": [], "keywords": [],
    "claimsAvailable": True, "uncheckedClaims": [], "uncheckedTotal": 0,
    "checkedWith": {"model": "llama3.2:3b", "pipelineVersion": "1.4"},
    "claims": [
        {"index": 0, "text": "Las renovables generaron el 52%.", "verdict": "TRUE", "confidence": 0.8,
         "outcome": "judged", "explanation": "", "modelVerdict": None, "note": None, "searchUnavailable": False,
         "independentDomains": 1, "agreements": [], "discrepancies": [], "sources": [SOURCE], "notUsed": [],
         "notUsedTotal": 0},
        {"index": 1, "text": "El carbón cayó un 30%.", "verdict": "UNVERIFIED", "confidence": 0.0,
         "outcome": "search_unavailable", "explanation": "", "modelVerdict": None, "note": None,
         "searchUnavailable": True, "independentDomains": 0, "agreements": [], "discrepancies": [], "sources": [],
         "notUsed": [], "notUsedTotal": 0},
    ],
}
VIDEO_ID = "6718335390845095173"

STORY = {
    "id": STORY_ID, "sourceArticleId": ARTICLE_ID, "language": "ca",
    "content": {"title": "Les plaques solars arriben a les escoles", "subtitle": "Un pla", "body": "El pla [1]."},
    "sources": [{"url": "https://ine.es/a", "title": "Informe", "domain": "ine.es", "origin": "evidence",
                 "publishedAt": "2026-09-12T00:00:00"}],
    "factChecks": [], "metadata": {"slug": "x", "seoDescription": "", "keywords": [], "topic": "Energy", "tags": []},
    "disclosure": {"aiWritten": True, "models": ["writer"], "humanEdited": False},
    "publishedAt": "2026-10-15T10:00:00Z",
    "trend": {"name": "farmear aura", "signalName": "Typed by a person", "video": {
        "provider": "tiktok", "id": VIDEO_ID, "url": f"https://www.tiktok.com/@scout2015/video/{VIDEO_ID}",
        "title": "Scramble up ur name", "author": "scout2015"}},
}
FEED = {"total": 1, "offset": 0, "limit": 20, "items": [CARD], "topics": [{"topic": "Energy", "count": 1}],
        "languages": [{"language": "es", "count": 1}], "lake": {"analysed": 3, "publishable": 1}}
# The Devastating edition's, which the stub gives as the backend does: only
# to a question that names the edition (backend routes.py::reader_edition).
BAD_ID = "ba0ba0ba0ba0ba0b"
BAD_CARD = {**CARD, "id": BAD_ID, "headline": "Un ataque deja trece muertos en una estación", "topic": "War & Armed Conflict"}
BAD_ARTICLE = {**ARTICLE, **BAD_CARD}
BAD_FEED = {**FEED, "items": [BAD_CARD], "topics": [{"topic": "War & Armed Conflict", "count": 1}]}
STORIES = {"total": 1, "offset": 0, "limit": 4, "published": 1, "topics": [], "languages": [], "items": [{
    "id": STORY_ID, "language": "ca", "title": STORY["content"]["title"], "subtitle": "Un pla", "description": "",
    "topic": "Energy", "publishedAt": "2026-10-15T10:00:00Z", "sourceArticleId": ARTICLE_ID,
    "disclosure": STORY["disclosure"]}]}


# One article's journey (backend GET /trace): a round that listed it and
# sent it on, the job, one run through all three layers, published, and a
# draft published as a story.
TRACE_URL = "https://example.org/solar-schools"
TRACE_JOB = "0123456789abcdef0123456789abcdef"
TRACE = {
    "key": ARTICLE_ID, "resolvedFrom": "url", "url": TRACE_URL, "title": "Solar panels reach the schools",
    "discovery": [{
        "roundId": "round1", "startedAt": "2026-11-01T09:00:00+00:00", "edition": "positive", "lens": None,
        "groups": ["planet"], "url": TRACE_URL, "title": "Solar panels reach the schools", "source": "BBC News",
        "place": 2, "shown": True, "rank": {"score": 0.71}, "sameStoryAs": None,
        "ai": {"picked": True, "score": 8, "reason": "constructive and concrete", "model": "m"},
        "queued": True, "queuedAt": "2026-11-01T09:05:00+00:00", "selectedBy": "ai+user",
        "jobId": TRACE_JOB, "queueError": None,
    }],
    "jobs": [{"jobId": TRACE_JOB, "url": TRACE_URL, "status": "done", "createdAt": "2026-11-01T09:05:01",
              "updatedAt": "2026-11-01T09:07:30", "error": None, "eventCount": 42}],
    "runs": [{
        "runId": "run1", "articleId": "a1", "url": TRACE_URL, "contentHash": "abc123", "codeRevision": "d047709",
        "startedAt": "2026-11-01T09:05:10", "pipelineVersion": "1", "components": {"llm_model": "llama3.2:3b"},
        "thresholdOverrides": {}, "layers": {"raw": "rawrecord1", "processed": "procrecord1", "exploitation": "exprecord1"},
        "writes": [{"at": "2026-11-01T09:05:10", "layer": "raw", "recordId": "rawrecord1", "parentLayer": None, "parentRecordId": None}],
        "reached": "exploitation",
        "fetch": {"extractor": "trafilatura", "fetchedAt": "2026-11-01T09:05:10", "contentLength": 4200, "title": "x", "language": "en"},
        "outcome": {"publishable": True, "validationPassed": True, "rejectionReasons": [], "isDuplicate": False,
                    "verdict": "TRUE", "verdictConfidence": 0.8, "claimsTotal": 3, "claimsChecked": 3,
                    "primaryTopic": "Energy", "impactScore": 0.62, "citedEvidence": 4},
    }],
    "reader": {"published": True, "id": ARTICLE_ID, "title": "Solar panels reach the schools", "verdict": None, "checkedAt": None},
    "drafts": [{"id": STORY_ID, "title": "Les plaques solars arriben a les escoles", "status": "published", "busy": None,
                "edition": "positive", "language": "ca", "createdAt": "2026-11-01T10:00:00", "updatedAt": "2026-11-01T11:00:00",
                "revisions": 2, "published": [], "storyId": STORY_ID}],
}


# A running job on Live whose one claim was restated before its search
# (backend restatement.py): the reported speech, what it is checked as.
SAMUDA = ("Samuda argued Jamaica was different because, although the country had \u201cconquered our crime "
          "monster\u201d, it had \u201cspent 30 years being in the top three most murderous countries on the planet\u201d.")
SAMUDA_CHECKED = "Jamaica has spent 30 years being in the top three most murderous countries on the planet."
RESTATED_JOB = {
    "jobId": "1234567890abcdef1234567890abcdef", "url": "https://www.theguardian.com/world/jamaica-beaches",
    "kind": "article", "status": "running", "eventCount": 4, "result": None, "error": None,
    "createdAt": "2026-11-03T09:00:00", "updatedAt": "2026-11-03T09:01:00",
    "events": [
        {"phase": "claims_selected", "at": "2026-11-03T09:00:10", "data": {"count": 1, "claims": [{"index": 0, "text": SAMUDA}]}},
        {"phase": "restating_claim", "at": "2026-11-03T09:00:11", "data": {"claim": SAMUDA, "claimIndex": 0}},
        {"phase": "claim_restated", "at": "2026-11-03T09:00:30", "data": {"claim": SAMUDA, "claimIndex": 0, "restatement": {
            "kind": "attributed", "speaker": "Matthew Samuda, Jamaica's minister", "used": True, "note": None,
            "standalone": "Jamaica's minister Matthew Samuda argued that Jamaica had spent 30 years among the three most murderous countries.",
            "checkable": SAMUDA_CHECKED,
            "questions": ["Was Jamaica among the three highest murder rates in the world for 30 years?"]}}},
        {"phase": "searching_web", "at": "2026-11-03T09:00:31", "data": {"claim": SAMUDA, "claimIndex": 0,
            "queries": ["Jamaica \"30\"", "Jamaica spent years three most murderous countries planet"],
            "queryKinds": ["anchor", "proposition"]}},
    ],
}


def map_frame() -> tuple[list, list]:
    """The backend's frame in its shape: five sectors, 23 anchors (backend/src/services/news_map/layout.py)."""

    import math

    sizes = [("society", "Society", 4), ("science", "Science", 4), ("environment", "Environment", 5),
             ("culture", "Culture", 5), ("health", "Health", 5)]
    slot = 2 * math.pi / (23 + 0.6 * 5)
    groups, topics, cursor, index = [], [], 0.0, 0
    for key, name, size in sizes:
        start = cursor
        for _ in range(size):
            angle = math.pi / 2 - (cursor + 0.5) * slot
            radius = 0.88 if index % 2 == 0 else 0.6
            topics.append({"key": f"{key}{index}", "name": f"{name} topic {index}", "group": key,
                           "x": round(radius * math.cos(angle), 4), "y": round(radius * math.sin(angle), 4)})
            cursor += 1
            index += 1
        groups.append({"key": key, "name": name, "angle": math.pi / 2 - (start + cursor) / 2 * slot, "span": size * slot})
        cursor += 0.6
    return groups, topics


MAP_GROUPS, MAP_TOPICS = map_frame()
MAP_ETAG = '"map-e2e-1"'
MAP = {
    "layout": 1, "groups": MAP_GROUPS, "topics": MAP_TOPICS, "day": None, "count": 2,
    "sources": ["El País", "BBC"], "entities": [{"k": "person:ada lovelace", "n": "Ada Lovelace", "t": "person"}],
    "articles": {
        "id": [ARTICLE_ID, "00000000000000aa"],
        "title": ["Las renovables superan al carbón", "Volunteers plant 40,000 trees"],
        "lang": ["es", "en"], "day": ["2026-10-01", "2026-10-02"], "src": [0, 1], "g": [2, 2],
        "t": [[10], [9]], "e": [[0], [0]], "v": ["TRUE", "UNVERIFIED"],
        "x": [MAP_TOPICS[10]["x"], MAP_TOPICS[9]["x"]], "y": [MAP_TOPICS[10]["y"], MAP_TOPICS[9]["y"]],
        "approx": [None, None],
    },
}
MAP_ENTITIES = {"layout": 1, "count": 1, "entities": [
    {"k": "person:ada lovelace", "n": "Ada Lovelace", "t": "person", "c": 2, "x": 0.1, "y": -0.5}]}
MAP_LINKS = {"id": ARTICLE_ID, "title": "Las renovables superan al carbón", "x": 0, "y": 0,
             "topics": [{"key": "energy", "name": "Energy", "confidence": 0.6}],
             "entities": [{"key": "person:ada lovelace", "name": "Ada Lovelace", "type": "person", "articles": 2}],
             "related": [{"id": "00000000000000aa", "title": "Volunteers plant 40,000 trees", "x": 0, "y": 0,
                          "score": 1.3, "via": [{"kind": "entity", "via": "Ada Lovelace", "weight": 1.0}]}]}

MAP_FOR_YOU = {"weights": {"topic": 0.35, "entity": 0.25, "nearness": 0.2, "freshness": 0.2}, "coldStart": False,
               "considered": 2, "items": [{
                   "id": ARTICLE_ID, "title": "Las renovables superan al carbón", "source": "El País", "day": "2026-10-01",
                   "verdict": "TRUE", "x": 0, "y": 0, "score": 0.42, "mainPart": "topic",
                   "parts": {"topic": 0.35, "entity": 0.0, "nearness": 0.0, "freshness": 0.07},
                   "reasons": ["you follow Energy"]}]}
MAP_SEARCH = {"query": "renovables", "semantic": "used", "results": [
    {"kind": "article", "id": ARTICLE_ID, "title": "Las renovables superan al carbón", "x": 0, "y": 0,
     "reason": "in the title"}]}

# /discover: one round, compared with the AI (selection_service.py).
ROUND_ID = "0a1b2c3d4e5f6071"
KEPT_PHOTO = "00112233445566ff.png"
# A 1x1 PNG: what a kept photo, and a feed's picture, are served as.
PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)

DISCOVER_CATALOGUE = {
    "edition": "positive",
    "sources": [{"id": "example", "name": "Example", "language": "en", "groups": ["health"]}],
    "groups": [{"id": "health", "name": "Health", "topics": [{"id": "medicine", "name": "Medicine"}], "sources": 1}],
    "maxGroups": 3, "maxSelected": 20, "compared": 5, "listed": 20, "maxListed": 40,
    "topicEmphasis": 0.6, "signals": [],
    "pickReasons": [
        {"id": "positive", "label": "Positive impact", "hint": "A real change."},
        {"id": "trending", "label": "Trending", "hint": "People are sharing it now."},
        {"id": "diversity", "label": "Adds variety", "hint": "Something the other picks do not cover."},
    ],
    "rejectReasons": [
        {"id": "no_impact", "label": "No positive impact", "hint": "Nothing in it makes things better."},
        {"id": "politics", "label": "Politics", "hint": "Party politics."},
    ],
}


def feedback_summary() -> dict:
    """GET /ingest/feedback, from what the page marked."""

    return {
        "edition": "positive",
        "rejected": [
            {"url": url, "host": "news.example", "title": f"Story {url.rsplit('/', 1)[1]}", "sourceName": "Example",
             "reasons": mark["reasons"], "note": None, "roundId": ROUND_ID, "at": "2026-11-24T10:05:00+00:00"}
            for url, mark in Stub.round_rejected.items()
        ],
        "blockedSites": [], "chosen": 2,
        "weights": [{"rejected": 10, "chosen": 5, "weight": 0.5}, {"rejected": 3, "chosen": 3, "weight": 0.25}],
        "leaveOutLean": 0.08,
        "lowerMinimum": {"rejected": 3, "chosen": 3}, "leaveOutMinimum": {"rejected": 40, "chosen": 20},
    }


def story(number: int) -> str:
    return f"https://news.example/{number}"


def discover_round(stage: str, port: int) -> dict:
    """The round at each stage: open, recorded, the AI reading it, compared."""

    round_ = {
        "id": ROUND_ID, "startedAt": "2026-11-24T10:00:00+00:00", "groups": ["health"], "topics": ["medicine"],
        "perSource": 1, "sources": [], "reserve": [],
        "candidates": [
            {
                "url": story(n), "source": "example", "sourceName": "Example", "language": "en", "groups": ["health"],
                "title": f"Story {n}", "titleFrom": "feed", "summary": "What changed, for whom.",
                # The first one's picture is a link to another host, as a feed gives it.
                "image": f"http://127.0.0.1:{port}/img/feed.png" if n == 1 else None,
                "publishedAt": None, "method": "rss",
            }
            for n in range(1, 7)
        ],
        "totals": {"sources": 1, "discovered": 6, "alreadyStored": 0, "candidates": 6, "deferred": 0, "failed": 0},
        "aiSelection": None, "queued": None, "personSelection": None, "comparison": None, "photos": {},
        "rejected": dict(Stub.round_rejected),
    }

    if stage == "open":
        return round_

    round_["personSelection"] = {
        "at": "2026-11-24T10:01:00+00:00", "urls": [story(1), story(2)], "limit": 5, "blind": True,
        "shown": [story(n) for n in range(1, 7)], "notes": {story(1): "a cure that reaches people"},
        "reasons": {story(1): ["positive", "diversity"]},
    }
    round_["photos"] = {story(2): {"image": "https://cdn.example/2.png", "file": KEPT_PHOTO, "contentType": "image/png", "bytes": len(PNG_1PX)}}

    if stage == "recorded":
        return round_

    if stage == "running":
        round_["aiSelection"] = {"status": "running", "startedAt": "2026-11-24T10:02:00+00:00", "limit": 5, "minScore": 6}
        return round_

    scored = [{"url": story(n), "score": score, "reason": "a change for many"} for n, score in zip(range(1, 7), (3, 9, 8, 2, 1, 0))]
    round_["aiSelection"] = {
        "status": "done", "startedAt": "2026-11-24T10:02:00+00:00", "finishedAt": "2026-11-24T10:03:00+00:00",
        "limit": 5, "minScore": 6, "model": "stub", "calls": 1, "elapsedMs": 1000,
        "picks": [scored[1], scored[2]], "scored": scored,
    }
    round_["comparison"] = {
        "blind": True, "over": 6, "person": 2, "ai": 2, "both": [story(2)], "personOnly": [story(1)], "aiOnly": [story(3)],
        "precision": 0.5, "recall": 0.5, "jaccard": 0.3333, "kappa": 0.25, "aiScores": {story(1): 3, story(2): 9},
        "reasons": {"positive": {"picks": 1, "aiAlso": 0}, "diversity": {"picks": 1, "aiAlso": 0}},
        "aiLimit": 5, "aiMinScore": 6, "aiModel": "stub", "at": "2026-11-24T10:03:00+00:00",
    }
    return round_


HELD_SECONDS = 3.0


class Stub(BaseHTTPRequestHandler):
    """
    The backend's open reader routes; one job, which finishes on its
    second poll; and one that never finishes, whose first poll is held.
    """

    job_polls = 0
    slow_polls: list[float] = []
    # /discover's round: its stage, what was posted to it, and the AI's polls.
    round_stage = "open"
    round_posts: list[tuple[str, dict]] = []
    ai_polls = 0
    # What the page marked not for us: url -> the mark.
    round_rejected: dict[str, dict] = {}
    # Every other GET that reached the stub, so a check can say a proxy
    # forwarded nothing.
    paths: list[str] = []
    lock = threading.Lock()

    def do_POST(self):

        path = self.path.split("?")[0]
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))

        if path.startswith(f"/ingest/rounds/{ROUND_ID}/"):
            action = path.rsplit("/", 1)[1]
            with Stub.lock:
                Stub.round_posts.append((action, json.loads(body or b"{}")))
                if action == "person-selection":
                    Stub.round_stage = "recorded"
                    return self._json(200, discover_round("recorded", self.server.server_address[1])["personSelection"])
                if action == "ai-selection":
                    Stub.round_stage, Stub.ai_polls = "running", 0
                    return self._json(202, discover_round("running", self.server.server_address[1])["aiSelection"])
                if action == "reject":
                    asked = json.loads(body or b"{}")
                    if asked.get("undo"):
                        Stub.round_rejected.pop(asked["url"], None)
                    else:
                        Stub.round_rejected[asked["url"]] = {
                            "at": "2026-11-24T10:05:00+00:00", "reasons": asked.get("reasons") or [],
                            "note": None, "site": bool(asked.get("site")),
                        }
                    return self._json(200, {"rejected": dict(Stub.round_rejected), "counts": {"rejected": len(Stub.round_rejected), "chosen": 2, "blockedSites": 0}})
            return self._json(409, {"detail": "The AI is choosing from this round; send it once it is done."})

        if path == "/analyze/jobs":
            return self._json(202, {"jobId": "slow1", "status": "queued", "reused": False})

        if path == "/analyze/jobs/batch":
            return self._json(202, {"jobs": [{"url": "https://example.org/a", "jobId": "slow2", "reused": False}]})

        if path == "/map/for-you":
            return self._json(200, MAP_FOR_YOU)

        return self._json(404, {"detail": "Not found"})

    def _held_poll(self) -> None:
        """Count it; hold the first one, so the page can be left while it is in flight."""

        with Stub.lock:
            Stub.slow_polls.append(time.monotonic())
            first = len(Stub.slow_polls) == 1
        if first:
            time.sleep(HELD_SECONDS)

    def do_GET(self):

        path = self.path.split("?")[0]

        if path == "/analyze/jobs/job1":
            with Stub.lock:
                Stub.job_polls += 1
                polls = Stub.job_polls
            body = {"jobId": "job1", "status": "running" if polls == 1 else "done", "events": [], "polls": polls}
            return self._json(200, body)

        if path == "/analyze/jobs/slow1":
            self._held_poll()
            return self._json(200, {"jobId": "slow1", "url": "https://example.org/a", "status": "running", "events": []})

        if path == "/analyze/jobs/batch":
            self._held_poll()
            return self._json(200, {"jobs": [{"jobId": "slow2", "url": "https://example.org/a", "status": "running", "events": []}]})

        if path == "/ingest/sources":
            return self._json(200, DISCOVER_CATALOGUE)

        if path == "/ingest/rounds":
            return self._json(200, {"rounds": []})

        if path == "/ingest/feedback":
            with Stub.lock:
                return self._json(200, feedback_summary())

        if path == f"/ingest/rounds/{ROUND_ID}":
            with Stub.lock:
                # The AI reads for two polls (four seconds), then has chosen.
                if Stub.round_stage == "running":
                    Stub.ai_polls += 1
                    if Stub.ai_polls > 2:
                        Stub.round_stage = "compared"
                stage = Stub.round_stage
            return self._json(200, discover_round(stage, self.server.server_address[1]))

        if path in (f"/ingest/rounds/{ROUND_ID}/photos/{KEPT_PHOTO}", "/img/feed.png"):
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(PNG_1PX)))
            self.end_headers()
            self.wfile.write(PNG_1PX)
            return None

        if path == "/map/articles" and self.headers.get("If-None-Match") == MAP_ETAG:
            self.send_response(304)
            self.send_header("ETag", MAP_ETAG)
            self.end_headers()
            return None

        with Stub.lock:
            Stub.paths.append(path)

        if path.startswith("/reader/") and "edition=devastating" in self.path:
            bad = {"/reader/articles": BAD_FEED, f"/reader/articles/{BAD_ID}": BAD_ARTICLE, "/reader/stories": {**STORIES, "total": 0, "items": []}}
            return self._json(200, bad[path]) if path in bad else self._json(404, {"detail": "Not found"})

        routes = {
            "/reader/articles": FEED, f"/reader/articles/{ARTICLE_ID}": ARTICLE,
            "/reader/stories": STORIES, f"/reader/stories/{STORY_ID}": STORY,
            "/map/articles": MAP, "/map/entities": MAP_ENTITIES, f"/map/articles/{ARTICLE_ID}/links": MAP_LINKS,
            "/map/search": MAP_SEARCH,
        }

        if path in routes:
            return self._json(200, routes[path])

        if path == "/trace":
            return self._json(200, TRACE)

        if path == "/analyze/jobs":
            return self._json(200, {"jobs": [RESTATED_JOB]})

        return self._json(404, {"detail": "Not found"})

    def _json(self, status, body):

        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        if body is MAP:
            self.send_header("ETag", MAP_ETAG)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def free_port() -> int:

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def find_chrome() -> str | None:

    for name in (os.environ.get("CHROME"), "google-chrome", "chromium", "chromium-browser", "chrome"):
        if name and shutil.which(name):
            return shutil.which(name)
    return None


class Checks:

    def __init__(self):
        self.failed = 0

    def check(self, name: str, ok: bool, detail: str = "") -> None:

        mark = "\033[32m✓\033[0m" if ok else "\033[31m✗\033[0m"
        print(f"  {mark} {name}" + ("" if ok or not detail else f" - {detail}"))
        if not ok:
            self.failed += 1


def get(url: str, headers: dict | None = None) -> tuple[int, str]:

    request = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8", "replace")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Answers with the redirect itself, so its target is what gets checked."""

    def redirect_request(self, *args, **kwargs):
        return None


def redirect(url: str) -> tuple[int, str | None]:
    """A URL's status and the Location it answers with, without going there."""

    try:
        with urllib.request.build_opener(_NoRedirect).open(url, timeout=30) as response:
            return response.status, response.headers.get("Location")
    except urllib.error.HTTPError as error:
        return error.code, error.headers.get("Location")


def dom(chrome: str, url: str, lang: str = "en", extra: list[str] | None = None) -> str:
    """The page after its scripts ran, as headless Chrome renders it."""

    # On Linux Chrome ignores --lang and takes its language from the locale,
    # so "the browser's language" was the machine's: the Spanish feed check
    # passed on a laptop in es_ES and failed on every CI run (English) from
    # the job's first, 2026-11-03, to 2026-11-23. --accept-lang sets the
    # header and navigator.languages; LANGUAGE is what Linux Chrome reads.
    result = subprocess.run(
        [chrome, "--headless=new", "--disable-gpu", "--no-sandbox", f"--lang={lang}",
         f"--accept-lang={lang}", "--virtual-time-budget=8000", *(extra or []), "--dump-dom", url],
        env={**os.environ, "LANGUAGE": lang},
        # The DOM is UTF-8 whatever the platform: on Windows text=True alone
        # decoded it as cp1252 and failed on the first accented byte.
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90,
    )
    return result.stdout


# Each check's Chrome profile is a TemporaryDirectory, removed with
# ignore_cleanup_errors: Chrome's helper processes can still be writing
# into it for a moment after the browser exits, and the removal then
# failed with "Directory not empty: 'Default'" - crashing the whole run
# after every check had passed (2026-11-03, one run in three).


class Connections:
    """
    A port that accepts and counts connections and says nothing: what
    "tiktok.com" resolves to in the trend checks (tiktok_rules). An https
    request never gets past its handshake here, so it is the connection
    that is counted, not a request.
    """

    def __init__(self):

        self.count = 0
        self._socket = socket.socket()
        self._socket.bind(("127.0.0.1", 0))
        self._socket.listen(16)
        self.port = self._socket.getsockname()[1]
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):

        while True:
            try:
                connection, _ = self._socket.accept()
            except OSError:
                return
            self.count += 1
            connection.close()

    def reset(self) -> None:

        self.count = 0


def tiktok_rules(port: int) -> list[str]:
    """Chrome flags that send every tiktok.com connection to `port` (a Connections)."""

    return [f"--host-resolver-rules=MAP *.tiktok.com 127.0.0.1:{port},MAP tiktok.com 127.0.0.1:{port}"]


class Browser:
    """
    Headless Chrome driven over the DevTools protocol on a pipe (fd 3 in,
    fd 4 out, messages ended by a NUL), so no websocket library is needed.
    One page, attached in flat mode; events are read and dropped.
    """

    def __init__(self, chrome: str, profile: str, extra: list[str] | None = None, gpu: bool = False):

        to_chrome_r, self._to_chrome = os.pipe()
        self._from_chrome, from_chrome_w = os.pipe()

        def wire():
            # Copied above 10 first, then onto 3 and 4. os.pipe() gives
            # close-on-exec descriptors, and in a fresh process the first
            # one is fd 3 itself: dup2(3, 3) is a no-op that leaves the
            # flag set, so Chrome started without its pipe ("Remote
            # debugging pipe file descriptors are not open") - every
            # Browser failed on the dev laptop on 29 Oct. dup2 from a
            # different descriptor always makes an inheritable one.
            reader = fcntl.fcntl(to_chrome_r, fcntl.F_DUPFD, 10)
            writer = fcntl.fcntl(from_chrome_w, fcntl.F_DUPFD, 10)
            os.dup2(reader, 3)
            os.dup2(writer, 4)

        self.process = subprocess.Popen(
            # The GPU stays off for the checks, whose answers do not depend
            # on it; the map renderer benchmark turns it on
            # (scripts/bench_map_renderers.py).
            [chrome, "--headless=new", *([] if gpu else ["--disable-gpu"]), "--no-sandbox",
             "--remote-debugging-pipe", f"--user-data-dir={profile}", *(extra or []), "about:blank"],
            preexec_fn=wire, close_fds=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        os.close(to_chrome_r)
        os.close(from_chrome_w)

        self._next = 0
        self._answers: dict[int, dict] = {}
        self._ready = threading.Condition()
        threading.Thread(target=self._read, daemon=True).start()

        target = self.send("Target.createTarget", {"url": "about:blank"})["targetId"]
        self.session = self.send("Target.attachToTarget", {"targetId": target, "flatten": True})["sessionId"]

    def _read(self):

        buffer = b""
        while chunk := os.read(self._from_chrome, 65536):
            buffer += chunk
            *messages, buffer = buffer.split(b"\0")
            for raw in messages:
                message = json.loads(raw)
                if "id" in message:
                    with self._ready:
                        self._answers[message["id"]] = message
                        self._ready.notify_all()

    def send(self, method: str, params: dict | None = None, session: str | None = None, timeout: float = 30) -> dict:

        self._next += 1
        ident = self._next
        message = {"id": ident, "method": method, "params": params or {}}
        if session:
            message["sessionId"] = session
        os.write(self._to_chrome, json.dumps(message).encode("utf-8") + b"\0")

        with self._ready:
            if not self._ready.wait_for(lambda: ident in self._answers, timeout=timeout):
                raise TimeoutError(f"no answer to {method}")
            answer = self._answers.pop(ident)

        if "error" in answer:
            raise RuntimeError(f"{method}: {answer['error']}")
        return answer.get("result", {})

    def evaluate(self, expression: str):

        result = self.send("Runtime.evaluate", {"expression": expression, "returnByValue": True}, self.session)
        return result.get("result", {}).get("value")

    def until(self, expression: str, timeout: float = 30) -> bool:

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.evaluate(expression):
                return True
            time.sleep(0.1)
        return False

    def close(self):
        # Chrome's helper processes can still be writing the profile as it
        # exits, so every profile here is a TemporaryDirectory that ignores
        # cleanup errors: under load (29 Oct, load average ~16) the
        # deletion raced them and failed a check that had passed.

        self.process.terminate()
        try:
            self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.kill()
        os.close(self._to_chrome)


# React keeps a controlled textarea's value in its own state: set through
# the native setter and announced with an input event, or React restores
# the old value on the next render.
START_JOB = """
((bulk) => {
  if (bulk) {
    const box = [...document.querySelectorAll('label.checkbox-label')]
      .find((label) => label.textContent.includes('Bulk mode')).querySelector('input');
    if (!box.checked) box.click();
  }
  const area = document.querySelector('#urls-input');
  const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set;
  setter.call(area, 'https://example.org/a');
  area.dispatchEvent(new Event('input', { bubbles: true }));
  setTimeout(() => document.querySelector('form button[type=submit]').click(), 50);
  return true;
})(%s)
"""


def page_width(chrome: str, url: str, width: int = 375) -> tuple[int, str]:
    """How wide a page lays out on a phone-sized screen, and its text: wider than the screen is a sideways scroll."""

    import tempfile

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        browser = Browser(chrome, profile)
        try:
            browser.send("Emulation.setDeviceMetricsOverride",
                         {"width": width, "height": 812, "deviceScaleFactor": 2, "mobile": True}, browser.session)
            browser.send("Page.navigate", {"url": url}, browser.session)
            browser.until("document.readyState === 'complete' && document.body.innerText.includes('of 2 articles')", timeout=30)
            return browser.evaluate("document.documentElement.scrollWidth"), browser.evaluate("document.body.innerText")
        finally:
            browser.close()


def for_you_with_interests(chrome: str, base: str) -> tuple[bool, str]:
    """A signed-out reader who chose before: their interests in localStorage, their stories ranked."""

    import tempfile

    chosen = json.dumps([{"kind": "topic", "key": "energy", "label": "Energy"},
                         {"kind": "group", "key": "science", "label": "Science"},
                         {"kind": "group", "key": "health", "label": "Health"}])

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        browser = Browser(chrome, profile)
        try:
            browser.send("Page.navigate", {"url": f"{base}/for-you"}, browser.session)
            browser.until("document.readyState === 'complete'")
            browser.evaluate(f"localStorage.setItem('inspiring-news:interests', {json.dumps(chosen)})")
            browser.send("Page.reload", {}, browser.session)
            shown = browser.until("document.body.innerText.includes('Because you follow Energy')", timeout=30)
            return shown, "" if shown else browser.evaluate("document.body.innerText.slice(0, 300)")
        finally:
            browser.close()


def operator_reads_the_other_edition(chrome: str, base: str) -> tuple[bool, str]:
    """The header's switch moved to Devastating on /reader: that edition's feed, and an article of it opened."""

    import tempfile

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        browser = Browser(chrome, profile)
        try:
            browser.send("Page.navigate", {"url": f"{base}/reader?lang=en"}, browser.session)
            if not browser.until(f"document.body.innerText.includes({json.dumps(CARD['headline'])})"):
                return False, "the Positive feed never loaded"
            if browser.evaluate(f"document.body.innerText.includes({json.dumps(BAD_CARD['headline'])})"):
                return False, "the Positive feed shows a Devastating article"

            browser.evaluate("[...document.querySelectorAll('.edition-option')].find((b) => b.innerText.includes('Devastating')).click()")
            if not browser.until(f"document.body.innerText.includes({json.dumps(BAD_CARD['headline'])})", timeout=15):
                return False, "the switch did not bring its articles"
            if browser.evaluate(f"document.body.innerText.includes({json.dumps(CARD['headline'])})"):
                return False, "the Positive articles stayed"

            browser.evaluate(f"document.querySelector('a[href^=\"/reader/{BAD_ID}\"]').click()")
            opened = browser.until(
                f"location.pathname === '/reader/{BAD_ID}' && location.search.includes('edition=devastating')"
                f" && document.querySelector('h1')?.innerText === {json.dumps(BAD_CARD['headline'])}", timeout=20)
            return opened, "" if opened else browser.evaluate("location.href + ' ' + document.body.innerText.slice(0, 300)")
        finally:
            browser.close()


def leave_while_polling(chrome: str, base: str, bulk: bool = False) -> tuple[bool, str]:
    """Start a job, leave the page while its first poll is held, count the polls after."""

    import tempfile

    Stub.slow_polls.clear()

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:

        browser = Browser(chrome, profile)

        try:
            browser.send("Page.navigate", {"url": f"{base}/"}, browser.session)
            if not browser.until("!!document.querySelector('#urls-input') && document.readyState === 'complete'"):
                return False, "the Analyze page never loaded"

            browser.evaluate(START_JOB % ("true" if bulk else "false"))

            deadline = time.monotonic() + 15
            while not Stub.slow_polls and time.monotonic() < deadline:
                time.sleep(0.05)
            if not Stub.slow_polls:
                return False, "the job was never polled"

            # Client-side navigation: Next's Link unmounts the job card
            # while the first poll is still held by the stub.
            browser.evaluate("document.querySelector('a[href=\"/reader\"]').click()")
            if not browser.until("location.pathname === '/reader'", timeout=10):
                return False, "the page never left /"
            left = time.monotonic()

            time.sleep(HELD_SECONDS + 4)

        finally:
            browser.close()

    after = [moment for moment in Stub.slow_polls if moment > left]

    return not after, f"{len(after)} poll(s) after leaving the page, {len(Stub.slow_polls)} in all"


def dock_follows(chrome: str, base: str) -> tuple[bool, str]:
    """Start a job on Analyze: it appears in the corner dock, linked to its run, and stays there on another page."""

    import tempfile

    Stub.slow_polls.clear()

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:

        browser = Browser(chrome, profile)

        try:
            browser.send("Page.navigate", {"url": f"{base}/"}, browser.session)
            if not browser.until("!!document.querySelector('#urls-input') && document.readyState === 'complete'"):
                return False, "the Analyze page never loaded"

            browser.evaluate(START_JOB % "false")

            if not browser.until("!!document.querySelector('.following-dock a[href=\"/live?job=slow1\"]')", timeout=15):
                return False, "the job never appeared in the dock with its Live link"

            browser.evaluate("document.querySelector('a[href=\"/claim\"]').click()")
            if not browser.until("location.pathname === '/claim'", timeout=10):
                return False, "the page never left /"

            if not browser.until("!!document.querySelector('.following-dock')", timeout=5):
                return False, "the dock was gone on the next page"

            return True, ""

        finally:
            browser.close()


# React keeps a controlled input's value in its own state: set through
# the native setter and announced, as START_JOB does for the textarea.
TYPE_NOTE = """
(() => {
  const input = document.querySelector('.candidate-note');
  if (!input) return false;
  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
  setter.call(input, 'a cure that reaches people');
  input.dispatchEvent(new Event('input', { bubbles: true }));
  return true;
})()
"""


def click_button(text: str) -> str:
    return (
        "(() => { const b = [...document.querySelectorAll('.discover-toolbar button')]"
        f".find((b) => b.textContent.trim().startsWith({json.dumps(text)}) && !b.disabled);"
        " if (b) b.click(); return !!b; })()"
    )


LOADED = "(img) => !!img && img.complete && img.naturalWidth > 0"


def you_against_the_ai(chrome: str, base: str) -> tuple[bool, str]:
    """Record two picks blind, ask the AI, see Analyse held while it reads, then the comparison with photos."""

    import tempfile

    with Stub.lock:
        Stub.round_stage, Stub.ai_polls = "open", 0
        Stub.round_posts.clear()
        Stub.round_rejected.clear()

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:

        browser = Browser(chrome, profile)

        try:
            browser.send("Page.navigate", {"url": f"{base}/discover?round={ROUND_ID}"}, browser.session)
            if not browser.until("document.querySelectorAll('.candidate-check input').length === 6", timeout=20):
                return False, "the round never opened on /discover"

            if not browser.until(f"({LOADED})(document.querySelector('.candidate-photo'))", timeout=10):
                return False, "the feed's picture was not shown from its link"

            browser.evaluate("document.querySelectorAll('.candidate-check input')[0].click()")
            if not browser.until(TYPE_NOTE, timeout=5):
                return False, "ticking a story offered no note"

            # Why: two reasons on at once, pressed on the first pick's buttons.
            for label in ("Positive impact", "Adds variety"):
                pressed = browser.evaluate(
                    "(() => { const b = [...document.querySelectorAll('.reason-chips button')]"
                    f".find((b) => b.textContent.trim() === {json.dumps(label)}); if (b) b.click(); return !!b; }})()"
                )
                if not pressed:
                    return False, f"no '{label}' button under a ticked story"
            if not browser.until("document.querySelectorAll('.reason-chip[aria-pressed=\"true\"]').length === 2", timeout=5):
                return False, "the two reasons were not both on"

            browser.evaluate("document.querySelectorAll('.candidate-check input')[1].click()")

            if not browser.until(click_button("Record my picks (blind)"), timeout=5):
                return False, "no enabled 'Record my picks (blind)' with two ticked"
            if not browser.until("document.querySelectorAll('.pick-badge').length === 2", timeout=10):
                return False, "the recorded picks were not marked as yours"

            posted = [body for action, body in Stub.round_posts if action == "person-selection"]
            expected = {
                "urls": [story(1), story(2)],
                "notes": {story(1): "a cure that reaches people"},
                "reasons": {story(1): ["positive", "diversity"]},
            }
            if posted != [expected]:
                return False, f"the backend was sent {posted}, not {expected}"

            if not browser.until("document.querySelectorAll('.reason-chip.is-read').length === 2", timeout=5):
                return False, "the recorded reasons were not shown with the pick"

            # Not for us: story 5, then why. It stays in the list, can no longer be ticked,
            # and shows in what the ranking was taught.
            browser.evaluate("document.querySelectorAll('.candidate')[4].querySelector('button.not-for-us').click()")
            if not browser.until("!!document.querySelectorAll('.candidate')[4].querySelector('.rejected-badge')", timeout=5):
                return False, "marking story 5 not for us showed no mark"
            browser.evaluate(
                "[...document.querySelectorAll('.candidate')[4].querySelectorAll('.rejected-mark .reason-chips button')]"
                ".find((b) => b.textContent.trim() === 'No positive impact').click()"
            )
            if not browser.until(
                "document.querySelectorAll('.candidate')[4].querySelector('.rejected-mark .reason-chip[aria-pressed=\"true\"]')?.textContent.includes('No positive impact')",
                timeout=5,
            ):
                return False, "the reason for not for us was not kept"
            rejects = [body for action, body in Stub.round_posts if action == "reject"]
            if rejects != [
                {"url": story(5), "reasons": [], "site": False, "undo": False},
                {"url": story(5), "reasons": ["no_impact"], "site": False, "undo": False},
            ]:
                return False, f"not for us sent {rejects}"
            if browser.evaluate("document.querySelectorAll('.candidate-check input')[4].disabled") is not True:
                return False, "a story marked not for us could still be ticked"
            if not browser.until("document.querySelector('.teaching')?.textContent.includes('1 marked not for us')", timeout=5):
                return False, "what the ranking was taught was not listed"

            if not browser.until(click_button("Now let the AI choose its 5"), timeout=5):
                return False, "no 'Now let the AI choose its 5' once recorded"

            # Only once the request that started the AI has answered: while it
            # is in flight every button is disabled anyway, and a check looking
            # then passed with the fix taken out (2026-11-24).
            reading = (
                "[...document.querySelectorAll('.discover-toolbar button')]"
                ".some((b) => b.textContent.includes('The AI is reading the list'))"
            )
            if not browser.until(reading, timeout=5):
                return False, "the AI was never shown reading the round"

            if browser.evaluate("document.querySelector('.discover-analyse')?.disabled") is not True:
                return False, "Analyse was enabled while the AI read the round"

            if not browser.until("!!document.querySelector('.compare-panel')", timeout=20):
                return False, "the comparison never appeared"

            panel = browser.evaluate("document.querySelector('.compare-panel').textContent")
            if "1 in common" not in panel or "Blind" not in panel or "Positive impact 0 of 1" not in panel:
                return False, f"the comparison says: {panel[:300]}"

            kept = f"document.querySelector('.compare-panel img[src=\"/api/ingest/rounds/{ROUND_ID}/photos/{KEPT_PHOTO}\"]')"
            if not browser.until(f"({LOADED})({kept})", timeout=10):
                return False, "the kept photo was not relayed as an image"

            if not browser.until("document.querySelector('.discover-analyse')?.disabled === false", timeout=5):
                return False, "Analyse stayed disabled once the AI was done"

            ai_asked = [body for action, body in Stub.round_posts if action == "ai-selection"]
            return ai_asked == [{"limit": 5}], f"the AI was asked {ai_asked}"

        finally:
            browser.close()


HYDRATED = (
    "(() => { const b = document.querySelector('[data-testid=tiktok-load]');"
    " return !!b && Object.keys(b).some((k) => k.startsWith('__reactProps')); })()"
)


def click_tiktok(chrome: str, base: str, tiktok: Connections) -> tuple[bool, str]:
    """Open the trend's story, click the facade, and see the player's iframe appear and TikTok connected to."""

    import tempfile

    tiktok.reset()

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:

        browser = Browser(chrome, profile, tiktok_rules(tiktok.port))

        try:
            browser.send("Page.navigate", {"url": f"{base}/reader/stories/{STORY_ID}"}, browser.session)
            # The button is in the server's HTML before React hydrates it, and
            # a click before that does nothing: wait for React's own key.
            if not browser.until(HYDRATED):
                return False, "the facade never appeared, or never came alive"
            if browser.evaluate("!!document.querySelector('iframe')") or tiktok.count:
                return False, "TikTok was loaded before the click"

            browser.evaluate("document.querySelector('[data-testid=tiktok-load]').click()")
            src = f"https://www.tiktok.com/player/v1/{VIDEO_ID}"
            if not browser.until(f"document.querySelector('iframe')?.src === '{src}'", timeout=10):
                return False, "no player iframe after the click"

            deadline = time.monotonic() + 10
            while not tiktok.count and time.monotonic() < deadline:
                time.sleep(0.1)

        finally:
            browser.close()

    return bool(tiktok.count), f"{tiktok.count} connection(s) to TikTok after the click"


# Its own build folder (frontend/next.config.js, distDir): building into
# `.next` while `npm run dev` served from it broke the dev server until it
# was restarted, so running these checks used to take the editor's page
# down with them.
BUILD_ENV = {**os.environ, "NEXT_DIST_DIR": ".next-e2e"}


def main(argv=None) -> int:

    parser = argparse.ArgumentParser(description="End-to-end checks of the frontend.")
    parser.add_argument("--no-build", action="store_true", help="use the existing .next-e2e build")
    args = parser.parse_args(argv)

    # Chrome's DevTools pipe is handed over as file descriptors 3 and 4
    # (preexec_fn and dup2, in Browser), and the server is stopped by its
    # process group: neither exists on Windows. Run here, the script died
    # on `npm` (npm.cmd) with a bare FileNotFoundError (2026-10-28).
    if os.name == "nt":
        print("The e2e checks need Linux or macOS (Chrome's DevTools pipe on fds 3 and 4): "
              "run them in WSL or on a POSIX machine.", file=sys.stderr)
        return 2

    chrome = find_chrome()
    if chrome is None:
        print("No Chrome or Chromium found (set CHROME to its path): the e2e checks need one.", file=sys.stderr)
        return 2

    if not args.no_build:
        print("Building the frontend...")
        if subprocess.run(["npm", "run", "build"], cwd=FRONTEND, env=BUILD_ENV, stdout=subprocess.DEVNULL).returncode != 0:
            print("npm run build failed.", file=sys.stderr)
            return 1

    stub_port, web_port = free_port(), free_port()

    stub = ThreadingHTTPServer(("127.0.0.1", stub_port), Stub)
    threading.Thread(target=stub.serve_forever, daemon=True).start()

    env = {**BUILD_ENV, "BACKEND_URL": f"http://127.0.0.1:{stub_port}"}
    env.pop("STORAGE_API_KEY", None)
    env.pop("PUBLIC_SITE_URL", None)
    # A bare name, as Terraform writes a domain: /universe must make it HTTPS.
    env["UNIVERSE_ADDRESS"] = "universe.example"

    # Its own process group, killed whole at the end: `npx`/`next start`
    # leave a node child that outlives its parent, and a stale server on
    # the port answers the next run's requests from an old build.
    server = subprocess.Popen(
        [str(FRONTEND / "node_modules" / ".bin" / "next"), "start", "-p", str(web_port), "-H", "127.0.0.1"],
        cwd=FRONTEND, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True,
    )

    base = f"http://127.0.0.1:{web_port}"

    try:
        for _ in range(60):
            try:
                if get(f"{base}/reader")[0] == 200:
                    break
            except OSError:
                pass
            time.sleep(1)
        else:
            print("The frontend never answered.", file=sys.stderr)
            return 2

        checks = Checks()
        run(checks, chrome, base, Connections())

    finally:
        try:
            os.killpg(server.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        server.wait(timeout=30)
        stub.shutdown()

    print(f"\n{'All e2e checks passed.' if not checks.failed else f'{checks.failed} e2e check(s) failed.'}")

    return 1 if checks.failed else 0


def run(checks: Checks, chrome: str, base: str, tiktok: Connections) -> None:

    print("Job polling")
    first = json.loads(get(f"{base}/api/jobs/job1")[1])
    second = json.loads(get(f"{base}/api/jobs/job1")[1])
    checks.check(
        "every poll reaches the backend (no Data Cache on /api/jobs/<id>)",
        (first.get("status"), second.get("status"), Stub.job_polls) == ("running", "done", 2),
        f"got {first.get('status')} then {second.get('status')}, {Stub.job_polls} backend hit(s)",
    )

    ok, detail = leave_while_polling(chrome, base)
    checks.check("leaving the page mid-poll stops the polling (the cancelled guard)", ok, detail)

    ok, detail = leave_while_polling(chrome, base, bulk=True)
    checks.check("the same in bulk mode (useBatchAnalysisJobs' guard)", ok, detail)

    ok, detail = dock_follows(chrome, base)
    checks.check("a job sent from Analyze is followed in the corner dock, on every page", ok, detail)

    print("Discover: you against the AI")
    ok, detail = you_against_the_ai(chrome, base)
    checks.check("recorded blind, Analyse held while the AI reads, then the comparison with its photos", ok, detail)
    before = len(Stub.paths)
    status, _ = get(f"{base}/api/ingest/rounds/{ROUND_ID}/photos/drawing.svg")
    checks.check("the rounds proxy relays only a kept photo's name", status == 404 and len(Stub.paths) == before, f"got {status}")

    print("The reader")
    for lang, title in (("ca", "Articles verificats"), ("es", "Artículos verificados"), ("en", "Checked articles")):
        page = dom(chrome, f"{base}/reader?lang={lang}")
        checks.check(f"feed in {lang}", title in page and f'lang="{lang}"' in page, "title or <html lang> missing")

    page = dom(chrome, f"{base}/reader", lang="es")
    checks.check("feed in the browser's language without ?lang", "Artículos verificados" in page)

    page = dom(chrome, f"{base}/reader/{ARTICLE_ID}?lang=ca")
    checks.check("article: verdict panel in Catalan", "No verificat" in page and "1 certa" in page)
    checks.check("article: a failed search reads Sense comprovar, not a verdict", "Sense comprovar" in page)
    checks.check("article: badges link to the guide", f'href="/reader/guide?lang=ca#unverified"' in page)

    page = dom(chrome, f"{base}/reader/{ARTICLE_ID}")
    checks.check("article in its own language without ?lang", "No verificado" in page and 'lang="es"' in page)

    status, html = get(f"{base}/reader/guide", headers={"Accept-Language": "fr,ca;q=0.8"})
    checks.check("guide, server-rendered, from Accept-Language", status == 200 and "Com llegir els nostres veredictes" in html)

    status, html = get(f"{base}/reader/stories/{STORY_ID}")
    checks.check("story in its language, server-rendered", status == 200 and "La nostra redacció" in html)

    status, _ = get(f"{base}/reader/stories/ffffffffffffffff")
    checks.check("a withdrawn story answers a real 404", status == 404, f"got {status}")

    for path, root in (("/reader/feed.xml?lang=es", "rss"), ("/reader/sitemap.xml", "urlset")):
        status, text = get(f"{base}{path}")
        try:
            document = xml.dom.minidom.parseString(text.encode("utf-8"))
            ok = status == 200 and document.documentElement.tagName == root and f"{base}/reader" in text
        except Exception as exc:  # noqa: BLE001 - any parse failure is the finding
            ok, text = False, str(exc)
        checks.check(f"{path.split('?')[0]} is well-formed with absolute links", ok)

    print("The reader's editions")
    for path in ("articles?edition=devastating", f"articles/{BAD_ID}?edition=devastating", "stories?edition=devastating"):
        _, text = get(f"{base}/api/reader/{path}")
        checks.check(f"the public proxy never asks for the Devastating edition: {path.split('?')[0]}",
                     BAD_CARD["headline"] not in text and (BAD_ID not in path or "Not found" in text), text[:200])
    for path in ("/reader/feed.xml", "/reader/sitemap.xml", f"/reader/{BAD_ID}?edition=devastating"):
        _, text = get(f"{base}{path}")
        checks.check(f"nothing of it in what the server renders: {path.split('?')[0]}", BAD_CARD["headline"] not in text)
    status, text = get(f"{base}/api/newsroom/reader/articles?edition=devastating")
    checks.check("the operator's proxy does ask for it", status == 200 and BAD_CARD["headline"] in text, f"got {status}")
    before = len(Stub.paths)
    status, _ = get(f"{base}/api/newsroom/reader/stories/{STORY_ID}/../../storage/raw")
    other, _ = get(f"{base}/api/newsroom/reader/guide")
    checks.check("and forwards only the reader's own routes", status == 404 and other == 404 and len(Stub.paths) == before, f"got {status}, {other}")
    ok, detail = operator_reads_the_other_edition(chrome, base)
    checks.check("the header's switch on Devastating shows that edition, and its article opens", ok, detail)

    page = dom(chrome, f"{base}/claim", lang="ca")
    checks.check("an operator page stays English", 'lang="en"' in page and "Claim Check" in page)

    print("Trace: one article through every stage")
    page = dom(chrome, f"{base}/trace?q={TRACE_URL}")
    checks.check(
        "the five stages are drawn",
        all(label in page for label in ("Discovered", "Analysed", "Stored", "Published", "Written")),
    )
    checks.check(
        "each stage links to the page that shows it",
        all(href in page for href in (
            'href="/discover?round=round1"', f'href="/live?job={TRACE_JOB}"',
            f'href="/reader/{ARTICLE_ID}"', f'href="/drafts/{STORY_ID}"', f'href="/reader/stories/{STORY_ID}"',
        )),
    )
    checks.check("the latest run's lineage is open: raw, processed, exploitation", all(
        layer in page for layer in ("rawrecor", "procreco", "exprecor")))
    checks.check("who chose it is said", "the AI, edited by a person" in page)

    page = dom(chrome, f"{base}/claim")
    checks.check("an operator page carries the quick jump to Trace", 'class="quick-jump"' in page)
    page = dom(chrome, f"{base}/reader?lang=en")
    checks.check("the public reader does not (Trace is behind the password)", 'class="quick-jump"' not in page)

    page = dom(chrome, f"{base}/trace")
    checks.check("Trace offers the lake's integrity check, without running it on load", "Check the lake" in page and "Holds together" not in page)

    print("What a claim is checked as")
    page = dom(chrome, f"{base}/live")
    checks.check(
        "Live shows what the claim was restated as, above its search",
        "What is checked" in page and SAMUDA_CHECKED in page and "Reported speech" in page
        and page.index("What is checked") < page.index("Searched on SearXNG"),
    )


    print("The news map")
    page = dom(chrome, f"{base}/map")
    checks.check("the map draws its stories and says how many", "The news map" in page and "2 of 2 articles" in page and "<canvas" in page)

    page = dom(chrome, f"{base}/map?view=list")
    checks.check("the list view lists every story", "Las renovables superan al carbón" in page and "Volunteers plant 40,000 trees" in page)

    status, _ = get(f"{base}/api/map/articles", headers={"If-None-Match": MAP_ETAG})
    checks.check("an unchanged map is a 304 through the proxy", status == 304, f"got {status}")

    before = len(Stub.paths)
    status, _ = get(f"{base}/api/map/storage/raw")
    checks.check("the map proxy forwards only its own routes", status == 404 and len(Stub.paths) == before,
                 f"got {status}, {len(Stub.paths) - before} request(s) forwarded")

    page = dom(chrome, f"{base}/map?q=renovables")
    checks.check("a shared search opens with its results", "in the title" in page and "Las renovables superan al carbón" in page)

    print("The day's news")
    page = dom(chrome, f"{base}/today?day=2026-10-01")
    checks.check("a day shows its stories by section", "Las renovables superan al carbón" in page and "Environment" in page and "1 story on this day" in page)

    page = dom(chrome, f"{base}/today?day=2026-10-05")
    checks.check(
        "an empty day falls back to the latest day before it, and says so",
        # Whether en-GB puts a comma after the weekday varies by ICU version.
        "Nothing was published on" in page and "5 October 2026" in page and "Volunteers plant 40,000 trees" in page,
    )
    counts = [int(n) for n in re.findall(r"· (\d+)</span></h2>", page)]
    checks.check("the sections' counts add up to the day's total", sum(counts) == 1 and "1 story on this day" in page, f"sections {counts}")

    print("For you")
    page = dom(chrome, f"{base}/for-you")
    checks.check("on a first visit, For you asks what to follow", "Choose at least 3" in page and "Show my stories" in page)
    ok, detail = for_you_with_interests(chrome, base)
    checks.check("with interests kept in the browser, the stories come with their reasons", ok, detail)

    print("The universe and the crawlers")
    status, target = redirect(f"{base}/universe?to=https://elsewhere.example&next=//elsewhere.example")
    checks.check("the menu's Universe goes to this deployment's address, whatever the URL asks",
                 status == 307 and target == "https://universe.example/", f"got {status} to {target}")
    page = dom(chrome, f"{base}/reader")
    checks.check("the menu links to the universe", 'href="/universe"' in page)
    status, robots = get(f"{base}/robots.txt")
    checks.check(
        "robots.txt lets a crawler read the reader and nothing behind the password",
        status == 200 and "Allow: /reader\n" in robots and "Disallow: /\n" in robots
        and not any(f"Allow: {path}" in robots for path in ("/discover", "/drafts", "/graph", "/account", "/for-you"))
        and f"Sitemap: {base}/reader/sitemap.xml" in robots, robots,
    )

    print("Reader accounts")
    page = dom(chrome, f"{base}/account")
    checks.check("signed out, the account page offers both forms and says what it keeps",
                 "Create an account" in page and "What an account keeps" in page and "argon2id" in page)
    before = len(Stub.paths)
    status, _ = get(f"{base}/api/account/users")
    checks.check("the account proxy forwards only its own routes", status == 404 and len(Stub.paths) == before, f"got {status}")

    width, text = page_width(chrome, f"{base}/map")
    checks.check("the map fits a 375 px screen", width <= 375 and "2 of 2 articles" in text, f"laid out {width} px wide")

    print("A story from a trend")
    tiktok.reset()
    page = dom(chrome, f"{base}/reader/stories/{STORY_ID}", extra=tiktok_rules(tiktok.port))
    checks.check(
        "the trend is named and the video waits behind a click",
        "farmear aura" in page and 'data-testid="tiktok-load"' in page and "<iframe" not in page,
    )
    checks.check("nothing connects to TikTok before the click", not tiktok.count, f"{tiktok.count} connection(s)")

    ok, detail = click_tiktok(chrome, base, tiktok)
    checks.check("after the click, TikTok's player loads (and only then)", ok, detail)


if __name__ == "__main__":
    sys.exit(main())
