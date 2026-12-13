"""
The newsroom's own story, enriched after it is published (2026-12-10).

Until now the pipeline enriched only what it read: the articles it checked,
an export's posts, the site's posts. The text the newsroom writes and puts
in front of readers - the reason the rest exists - never went through it:
no topics, names, claims, sentiment or embedding of its own, and no line in
the graph from it to the article it was written from. Enriching it earlier,
while it is a draft, would enrich text that a review, a rewrite or a person
then changes, and a draft that is never published. So it runs once the
story is public, on the published snapshot (story.py) - exactly what the
reader is shown - and again if it is published anew.

What it does, through AnalysisService.analyze_news(published_story=True):

- the lake's three layers, with the story's own address as its URL and its
  provenance (draft, analysed article, sources, models) in the raw
  record's metadata;
- enrichment as for any article, and the story's names (it checked out
  before it was written: the analysed article's check, then the draft's);
- no admission and no fact-check: chosen, checked twice and approved
  already. Its report says `fact_check_skipped: "published"` and carries
  `written_from`, the analysed article's URL;
- never in the Qdrant corpus: there it would be evidence for the articles it
  cites, and found by the duplicate detector as a copy of its own source;
- never publishable as an analysed article (DataLakeRepository): the reader
  serves it as a story, from its snapshot;
- in its edition's graph as an Article with `kind: "story"` and a
  WRITTEN_FROM edge to the article it rests on, which GraphSync rebuilds
  from the report.

Fail-soft and in the background: publishing never waits for it or fails by
it, as the graph write never fails an analysis. Taking a story down marks its
node `withdrawn_at`; the lake keeps its records, as it keeps every analysis.

A story's address is PUBLIC_SITE_URL plus its public path (web.py,
`public_path`). The backend cannot know where the site is served
(settings.py), and a made-up address would be a wrong record in the lake and
the graph, so without it nothing is enriched and the reason is said
(`GET /publishing/enrichment`); `POST /publishing/enrichment` brings in the
stories published meanwhile once it is set. Changing it later gives a story
a second address, so a second node: set it once, to the public address.
"""

from __future__ import annotations

import logging
import threading
from collections import deque
from datetime import datetime
from typing import Callable

from src.config.settings import settings
from src.config.thresholds import PipelineThresholds
from src.models.core.news import News
from src.services.corrector import grounding
from src.services.publishing.story import PublishedStory
from src.services.publishing.web import WebPublisher, edition_of_story, public_path
from src.services.writer.draft_store import now

logger = logging.getLogger(__name__)

# What each story says it came from (News.source_id; Article.source_id in
# the graph): the newsroom, not a configured source or an imported file.
SOURCE_ID = "newsroom"

# What the lake's raw record says extracted it (DataLakeRepository).
EXTRACTOR = "published_story"

# How many outcomes GET /publishing/enrichment shows: this process's, newest first.
RECENT = 50

NO_SITE_URL = (
    "PUBLIC_SITE_URL is not set in backend/.env: a story's address is the public site's, which the "
    "backend cannot know, so published stories are not enriched. Set it, then bring them in with "
    "POST /publishing/enrichment."
)


def story_text(story: PublishedStory) -> str:
    """
    What a reader reads below the title: the subtitle and the body, without
    Markdown or the [n] markers (corrector/grounding.py, as a package's
    cards). The title is News.title, as a page's is.
    """

    parts = [story.content.subtitle, story.content.body]

    return "\n\n".join(grounding.plain(part).strip() for part in parts if part and part.strip())


def written_from(story: PublishedStory) -> str | None:
    """
    The analysed article the story was written from: its source of origin
    `analysed`, [1] in every draft (services/writer/), whose URL is that
    article's node in the graph.
    """

    return next((source.url for source in story.sources if source.origin == "analysed" and source.url), None)


def _published_at(value: str | None) -> datetime | None:

    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")) if value else None
    except ValueError:
        return None


def to_news(story: PublishedStory, url: str) -> News:
    """The published snapshot as the pipeline takes an article, with where it came from."""

    return News(
        source_id=SOURCE_ID,
        url=url,
        title=story.content.title or None,
        published_at=_published_at(story.published_at),
        language=story.language,
        content=story_text(story),
        metadata={
            "published_story": story.id,
            "draft_id": story.id,
            "edition": edition_of_story(story),
            "source_article_id": story.source_article_id,
            "written_from": written_from(story),
            "published_at": story.published_at,
            "sources": [{"url": source.url, "origin": source.origin} for source in story.sources],
            "slug": story.metadata.slug,
            "topic": story.metadata.topic,
            "tags": list(story.metadata.tags),
            "models": list(story.disclosure.models),
            "human_edited": story.disclosure.human_edited,
        },
    )


def _in_thread(work: Callable[[], None]) -> None:

    threading.Thread(target=work, name="story-enrichment", daemon=True).start()


class StoryEnrichment:
    """
    Enriches published stories, one at a time, in the background. A
    singleton (container.get_story_enrichment): its lock is what keeps a
    publish and a backfill from enriching one story twice at once.

    `analysis` is the app's AnalysisService (its lake and graphs too);
    `web` the publisher whose snapshots are read. `site_url` overrides
    PUBLIC_SITE_URL, which is otherwise read on every call. `spawn` runs a
    piece of work in the background: a daemon thread, or at once in tests.
    """

    def __init__(
        self,
        analysis,
        web: WebPublisher,
        site_url: str | None = None,
        spawn: Callable[[Callable[[], None]], None] | None = None,
    ):

        self.analysis = analysis
        self.web = web
        self._site_url = site_url
        self.spawn = spawn or _in_thread

        self._lock = threading.Lock()
        self._state = threading.Lock()
        self._running = False
        self._recent: deque[dict] = deque(maxlen=RECENT)

    # ------------------------------------------------------------------

    def site_url(self) -> str | None:

        value = self._site_url if self._site_url is not None else settings.PUBLIC_SITE_URL

        return value.rstrip("/") if value else None

    def address(self, story_id: str) -> str | None:
        """Where the story is read: the lake's and the graph's URL for it. None without PUBLIC_SITE_URL."""

        site = self.site_url()

        return site + public_path(story_id) if site else None

    def enriched(self) -> set[str]:
        """
        The URLs the lake holds an enriched story for: a processed record,
        read from the manifest rather than by opening every record.
        """

        lake = getattr(self.analysis, "lake", None)

        if lake is None:
            return set()

        return {
            str(entry.get("source_url"))
            for entry in lake.manifest()
            if entry.get("layer") == "processed" and entry.get("source_url")
        }

    # ------------------------------------------------------------------
    # One story
    # ------------------------------------------------------------------

    def enrich(self, story: PublishedStory) -> dict:
        """
        One published story into the lake and the graph, now. Never raises:
        what happened is the returned outcome, also kept for GET
        /publishing/enrichment.
        """

        url = self.address(story.id)

        outcome: dict = {
            "storyId": story.id,
            "title": story.content.title,
            "url": url,
            "writtenFrom": written_from(story),
            "edition": edition_of_story(story),
            "at": now(),
        }

        if url is None:
            outcome["skipped"] = NO_SITE_URL
            return self._keep(outcome)

        if not story_text(story):
            outcome["skipped"] = "The story has no text to enrich."
            return self._keep(outcome)

        phases: dict[str, dict] = {}

        try:
            with self._lock:
                result = self.analysis.analyze_news(
                    to_news(story, url),
                    thresholds=PipelineThresholds(edition=outcome["edition"]),
                    on_phase=lambda phase, data: phases.__setitem__(phase, data),
                    extractor=EXTRACTOR,
                    published_story=True,
                    written_from=outcome["writtenFrom"],
                )
        except Exception as exc:  # noqa: BLE001 - reported, never in the way of publishing
            logger.warning("Could not enrich the published story %s", story.id, exc_info=True)
            outcome["error"] = str(exc) or type(exc).__name__
            return self._keep(outcome)

        storage = result.get("storage") or {}

        outcome.update({
            "runId": storage.get("runId"),
            "stored": bool(storage.get("persisted")),
            "graph": (
                "stored" if "graph_stored" in phases
                else f"failed: {phases['graph_failed'].get('error')}" if "graph_failed" in phases
                else "off"
            ),
            "topics": [topic.get("topic") for topic in (result.get("topics") or [])][:3],
            "entities": sum(len(names) for names in (result.get("entities") or {}).values()),
            "claims": (result.get("factCheck") or {}).get("claimsTotal", 0),
        })

        logger.info("Enriched the published story %s (%s)", story.id, outcome["graph"])

        return self._keep(outcome)

    def start(self, story_id: str) -> bool:
        """
        Enrich a story just published, in the background. False when there
        is nothing to do: no PUBLIC_SITE_URL, or no snapshot (not published
        on the web channel).
        """

        if self.site_url() is None:
            logger.info("Published story %s not enriched: PUBLIC_SITE_URL is not set", story_id)
            return False

        story = self.web.snapshot(story_id)

        if story is None:
            return False

        self.spawn(lambda: self.enrich(story))

        return True

    def withdraw(self, story_id: str, edition: str) -> bool:
        """
        Mark a story taken down in its edition's graph, in the background.
        False when there is no address or no graph to mark.
        """

        url = self.address(story_id)
        graph = getattr(self.analysis, "devastating_graph" if edition == "devastating" else "graph", None)

        if url is None or graph is None:
            return False

        at = now()

        def work() -> None:

            try:
                graph.withdraw_story(url, at)
            except Exception:  # noqa: BLE001 - the page is down; the graph is a view
                logger.warning("Could not mark the story %s withdrawn in the graph", story_id, exc_info=True)

        self.spawn(work)

        return True

    # ------------------------------------------------------------------
    # Every story: the backfill
    # ------------------------------------------------------------------

    def status(self) -> dict:
        """Every published story, whether the lake has it enriched, and this process's last outcomes."""

        site = self.site_url()
        enriched = self.enriched() if site else set()

        stories = [
            {
                "id": story.id,
                "title": story.content.title,
                "publishedAt": story.published_at,
                "edition": edition_of_story(story),
                "url": self.address(story.id),
                "writtenFrom": written_from(story),
                "enriched": self.address(story.id) in enriched,
            }
            for story in self.web.all()
        ]

        return {
            "siteUrl": site,
            "enabled": site is not None,
            "reason": None if site else NO_SITE_URL,
            "running": self._running,
            "stories": stories,
            "pending": sum(1 for story in stories if not story["enriched"]),
            "recent": list(self._recent),
        }

    def backfill(self, story_ids: list[str] | None = None, again: bool = False) -> list[str]:
        """
        Enrich, in the background and one by one, the published stories the
        lake does not have yet - or every one named, with `again`. Returns
        the ids it took on. Raises ValueError without PUBLIC_SITE_URL and
        RuntimeError while another backfill runs.
        """

        if self.site_url() is None:
            raise ValueError(NO_SITE_URL)

        with self._state:

            if self._running:
                raise RuntimeError("Published stories are being enriched already.")

            enriched = set() if again else self.enriched()
            wanted = set(story_ids) if story_ids else None

            todo = [
                story for story in reversed(self.web.all())
                if (wanted is None or story.id in wanted) and self.address(story.id) not in enriched
            ]

            if not todo:
                return []

            self._running = True

        def work() -> None:

            try:
                for story in todo:
                    self.enrich(story)
            finally:
                with self._state:
                    self._running = False

        try:
            self.spawn(work)
        except Exception:
            with self._state:
                self._running = False
            raise

        return [story.id for story in todo]

    def _keep(self, outcome: dict) -> dict:

        self._recent.appendleft(outcome)

        return outcome
