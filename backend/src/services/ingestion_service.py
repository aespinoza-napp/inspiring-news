"""
The ingestion path: configured sources -> discovered article URLs ->
analysis jobs.

Until this existed, the only way an article entered the system was a
person posting its URL to /analyze; the twelve source YAMLs, the RSS
strategy and DiscoveryService were never called by anything.

Each new URL becomes an ordinary analysis job on the same bounded queue
as a posted one - extracted, enriched, fact-checked and stored - so it
shows on /live, lands in the lake and is counted in the scraper stats
(purpose "ingestion"). That is the expensive part, and everything before
it exists to spend it only on articles worth it:

1. discovery is cheapest-first (the feed, then trafilatura's lenient
   discovery - see src/services/scraper/discovery.py);
2. discovery keeps only links that look like articles and match a
   configured topic, so off-topic pieces are never fetched, and only items
   from the last MAX_CANDIDATE_AGE when the feed dates them. Since
   2026-12-10 nothing after this rejects an article for its topic (the
   author removed admission's topic gate: /discover's picks are chosen by
   a person or the AI), so this filter and the mission screen below are
   all that keep POST /ingest on topic;
3. articles already in the lake are skipped - compared by host and path,
   so a tracking parameter does not make an old article new;
4. the mission screen leaves out what is not an article (podcasts,
   roundups, galleries...) and what the publication never covers -
   elections, crime, accidents, celebrity (src/services/selection/
   mission_screen.py) - before the per-source cap, so a source's slots go
   to what is left, those that fit the groups asked for first;
5. at most `per_source` new articles per source per run.

Triggered by hand, never on a timer: every queued article costs a scrape,
an enrichment and an LLM call per claim. Two ways in:

- POST /ingest queues every new article found, up to `per_source`;
- a candidate round (`discover_candidates`, owned by
  src/services/selection/) only lists them, with the feed's title and
  summary, best first (src/services/selection/ranking.py), so a person or
  the AI selection can choose up to twenty before anything is fetched.

Both can be narrowed to up to three topic groups (src/config/topics.py
TOPIC_GROUPS): only the sources whose YAML names one of them are read, and
discovery is asked for those groups' topics alone - fewer feeds, fewer
section pages, and fewer off-topic articles scraped only to be rejected.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from logging import getLogger
from typing import Callable
from urllib.parse import urlsplit

from src.config.editions import groups_of, known_edition, topics_of
from src.config.topics import TOPICS
from src.models.core.source import NewsSource
from src.models.storage.lineage import DataLayer
from src.services.concurrency import bounded_map
from src.services.scraper.article_stats import comparable_url
from src.services.scraper.discovery import DiscoveryResult, DiscoveryService
from src.services.scraper.sightings import Sightings, sightings as default_sightings
from src.services.selection import ranking
from src.services.selection.mission_screen import MARGIN, MARGINS, Candidate, MissionScreen, Reading

logger = getLogger(__name__)

# Feeds are other people's servers and several are slow (two timed out in
# the 2026-09-23 check). A few at once keeps a run to seconds rather than
# the sum of every feed's latency, without hammering anyone.
DISCOVERY_CONCURRENCY = 4

# StartJob(url) -> (job_id, reused). The route's _start_job, with the
# purpose and thresholds already bound.
StartJob = Callable[[str], tuple[str, bool]]

# At most this many topic groups per run: more is close to "everything",
# which is what the narrowing exists to avoid.
MAX_GROUPS = 3

# Older items are not offered: this is news. On 2026-10-06 the feeds of a
# Culture, Society and Health round carried 38 items older than this -
# WHO's back to 2025, RTVE's from June 2022 - and 54 older than 14 days,
# 9 of them MIT News research stories still worth reading.
MAX_CANDIDATE_AGE = timedelta(days=30)

# The mission screen reads this many of a source's new articles per one
# wanted from it, in feed order, and the source's slots are filled from
# what passes. Screening all of El País's 159 to keep two would embed the
# whole feed for nothing.
SCREEN_DEPTH = 5


def _fits(reading: Reading | None, topics: list[str]) -> bool:
    """Whether a candidate fits `topics` (ranking.GROUP_FIT); one with nothing read does."""

    fit = ranking.group_fit(reading, topics)

    return fit is None or fit >= ranking.GROUP_FIT


def topics_for(groups: list[str] | None, edition: str = "positive") -> list[str]:
    """
    The topic keys of `groups`, in the edition's topic order; every topic
    of the edition when no group is given (src/config/editions.py).
    """

    topics = topics_of(edition)

    if not groups:
        return list(topics)

    wanted = {topic for group in groups for topic in groups_of(edition)[group]}

    return [topic for topic in topics if topic in wanted]


def title_from_url(url: str) -> str | None:
    """
    A readable stand-in title from the URL's slug, for a link whose feed
    gave none (section pages give only links): ".../rewilding-the-ebro-
    delta.html" -> "Rewilding the ebro delta". None for a slug too short
    to say anything. The segment before the last when the last is only an
    id: RTVE's ".../asi-se-hace-autentico-bacalao/17174859.shtml" came
    back untitled - and so unjudged by the mission screen - on 2026-10-06.
    """

    segments = [segment for segment in urlsplit(url).path.split("/") if segment]

    for segment in reversed(segments[-2:]):

        slug = re.sub(r"\.s?html?$", "", segment)
        words = [word for word in re.split(r"[-_]+", slug) if word and not word.isdigit()]

        if len(words) >= 3:
            text = " ".join(words)
            return text[0].upper() + text[1:]

    return None


def _title(url: str, result: DiscoveryResult) -> str | None:
    """A candidate's title: its feed's, or one made from its slug."""

    return (result.details.get(url) or {}).get("title") or title_from_url(url)


@dataclass
class SourceRun:

    source: str

    name: str

    method: str | None = None

    discovered: int = 0

    already_stored: int = 0

    queued: list[dict] = field(default_factory=list)

    # New articles found beyond per_source, left for a later run.
    deferred: int = 0

    # Left out by the mission screen, and dropped as older than
    # MAX_CANDIDATE_AGE.
    screened: int = 0

    stale: int = 0

    error: str | None = None

    def to_dict(self) -> dict:

        return {
            "source": self.source,
            "name": self.name,
            "method": self.method,
            "discovered": self.discovered,
            "alreadyStored": self.already_stored,
            "queued": self.queued,
            "deferred": self.deferred,
            "screened": self.screened,
            "stale": self.stale,
            "error": self.error,
        }


@dataclass
class _Picked:
    """One source's share of a run, after the screen and the cap."""

    # At most per_source, in feed order.
    urls: list[str]

    # Left out by the mission screen, with why.
    screened: list[dict]

    # New, and neither picked nor left out: for a later run.
    deferred: int

    # How many of its new articles the screen ruled on (0 for a positive
    # outlet, which it only reads): the source's record for the ranking.
    judged: int = 0

    # What the embeddings said about each picked one.
    readings: dict[str, Reading] = field(default_factory=dict)


class IngestionService:

    def __init__(
        self,
        sources: list[NewsSource],
        lake,
        discovery: DiscoveryService | None = None,
        sightings: Sightings | None = None,
        screen: MissionScreen | None = None,
    ):
        self.sources = sources
        self.lake = lake
        self.discovery = discovery or DiscoveryService(max_age=MAX_CANDIDATE_AGE)
        self.sightings = sightings if sightings is not None else default_sightings

        # None: nothing is screened (the tests' default); the app passes one.
        # The positive edition's; screen_for makes the other's from it.
        self.screen = screen
        self._screens: dict[str, MissionScreen] = {}

        self.last_run: dict | None = None

    def enabled_sources(self) -> list[NewsSource]:

        return sorted(
            (source for source in self.sources if source.enabled),
            key=lambda source: source.id,
        )

    def screen_for(self, edition: str = "positive") -> MissionScreen | None:
        """
        The mission screen of `edition`: the positive one as configured,
        the Devastating one made from it on first use (same embedding
        service) - None when nothing is screened at all.
        """

        if self.screen is None or known_edition(edition) == "positive":
            return self.screen

        if edition not in self._screens:
            self._screens[edition] = self.screen.sibling(edition)

        return self._screens[edition]

    def sources_for(
        self,
        groups: list[str] | None = None,
        source_ids: list[str] | None = None,
        edition: str = "positive",
    ) -> list[NewsSource]:
        """
        The enabled sources of `edition` covering any of `groups` - every
        one of the edition's when none is given - further limited to
        `source_ids` when given. A source is an edition's when it names
        some of that edition's groups (NewsSource.groups_in): a source
        read only for the Devastating edition is never offered to the
        positive one, nor NASA to the Devastating one.
        """

        edition = known_edition(edition)

        return [
            source
            for source in self.enabled_sources()
            if source.in_edition(edition)
            and (not groups or set(source.groups_in(edition)) & set(groups))
            and (source_ids is None or source.id in source_ids)
        ]

    def run(
        self,
        start_job: StartJob,
        source_ids: list[str] | None = None,
        per_source: int = 3,
        groups: list[str] | None = None,
    ) -> dict:

        started = datetime.now(timezone.utc)

        sources = self.sources_for(groups, source_ids)
        topics = topics_for(groups)

        known = self._stored_urls()

        # Discovery in parallel (network-bound, other people's servers);
        # queueing in order afterwards, on this thread, so the jobs are
        # submitted in a stable order and the known-set is not shared.
        discovered = bounded_map(
            lambda source: self._discover(source, topics),
            sources,
            max_workers=DISCOVERY_CONCURRENCY,
            thread_name_prefix="discovery",
        )

        runs = []
        fresh_by_source = []

        for source, result in zip(sources, discovered):

            run = SourceRun(source=source.id, name=source.name)
            runs.append(run)

            run.method = result.method
            run.discovered = len(result.urls)
            run.stale = result.stale
            run.error = result.error if not result.urls else None

            fresh = []
            fresh_by_source.append(fresh)

            for url in result.urls:

                key = comparable_url(url)

                if key in known:
                    run.already_stored += 1
                    continue

                # Also marks it for the rest of this run: two sources
                # syndicating one article queue it once.
                known.add(key)
                fresh.append(url)

            # When we first knew of each new article, and when its feed
            # says it was published - deferred ones included: the wait
            # until a later run queues them is part of their delay.
            # src/services/freshness.py.
            self.sightings.record(
                fresh,
                source_id=source.id,
                method=result.method,
                published=result.published,
                seen_at=started,
            )

        picked, screen = self._pick(sources, discovered, fresh_by_source, per_source, topics if groups else None)

        for run, choice in zip(runs, picked):

            for url in choice.urls:

                try:
                    job_id, reused = start_job(url)
                    run.queued.append({"url": url, "jobId": job_id, "reused": reused})
                except Exception as exc:
                    logger.warning("Could not queue %s: %s", url, exc)
                    run.error = f"could not queue {url}: {exc}"

            run.deferred = choice.deferred
            run.screened = len(choice.screened)

        report = {
            "startedAt": started.isoformat(timespec="seconds"),
            "perSource": per_source,
            "groups": list(groups or []),
            "screen": screen,
            "screened": [entry for choice in picked for entry in choice.screened],
            "totals": {
                "sources": len(runs),
                "discovered": sum(run.discovered for run in runs),
                "alreadyStored": sum(run.already_stored for run in runs),
                "queued": sum(len(run.queued) for run in runs),
                "deferred": sum(run.deferred for run in runs),
                "screened": sum(run.screened for run in runs),
                "stale": sum(run.stale for run in runs),
                "failed": sum(1 for run in runs if run.error and not run.discovered),
            },
            "sources": [run.to_dict() for run in runs],
        }

        self.last_run = report

        return report

    def discover_candidates(
        self,
        groups: list[str] | None = None,
        source_ids: list[str] | None = None,
        per_source: int = 3,
        topic_emphasis: float | None = None,
        edition: str = "positive",
        feedback=None,
    ) -> dict:
        """
        Discovery without queueing: up to `per_source` new articles from
        each source covering `groups`, each with what its feed says about
        it (title, summary, time), best first - its score and the parts
        of it as `rank` (src/services/selection/ranking.py) - for someone
        to choose from. Nothing is fetched beyond the feeds and section
        pages, and nothing is analysed - src/services/selection/ owns what
        happens next, how many of them are shown included.

        `topic_emphasis` is how much the fit with `groups` weighs against
        positive impact in that order, 0 to 1 (None: the default), for
        this call only - this service is one instance shared by every
        request. With no topic signal it does not apply, and the round
        says so (`ranking.topicEmphasis.applied: None`).

        `edition` (src/config/editions.py) chooses the groups' topics, the
        sources read and the mission screen, for this call only.

        `feedback` (selection/feedback.Feedback, None: none), for this call
        only: the person's rejected and chosen stories, which lower what is
        like the rejected ones in the order (ranking.rank).
        """

        started = datetime.now(timezone.utc)

        # A value outside [0, 1] is refused before any feed is read, not
        # after a round's worth of other people's servers.
        ranking.weights(topic_emphasis)

        edition = known_edition(edition)
        devastating = edition == "devastating"

        sources = self.sources_for(groups, source_ids, edition)
        topics = topics_for(groups, edition)

        known = self._stored_urls()

        discovered = bounded_map(
            lambda source: self._discover(source, topics),
            sources,
            max_workers=DISCOVERY_CONCURRENCY,
            thread_name_prefix="discovery",
        )

        rows = []
        candidates = []
        fresh_by_source = []
        already_by_source = []

        for source, result in zip(sources, discovered):

            fresh = []
            already = 0

            for url in result.urls:

                key = comparable_url(url)

                if key in known:
                    already += 1
                    continue

                known.add(key)
                fresh.append(url)

            fresh_by_source.append(fresh)
            already_by_source.append(already)

            # The record ingestion keeps of when an article was first
            # seen, for the freshness report: a candidate nobody picks
            # was still seen.
            self.sightings.record(
                fresh,
                source_id=source.id,
                method=result.method,
                published=result.published,
                seen_at=started,
            )

        picked, screen = self._pick(sources, discovered, fresh_by_source, per_source, topics if groups else None, edition)

        fits: dict[str, float] = {}
        nearest: dict[str, str] = {}

        # Scored once every candidate is read: whether the round has a
        # topic signal at all decides the emphasis each score is under.
        to_rank: list[tuple[dict, Reading | None, ranking.Standing, float | None]] = []

        for source, result, already, choice in zip(sources, discovered, already_by_source, picked):

            standing = ranking.Standing(
                reliability=source.reliability_index,
                positive_editorial=source.positive_editorial and not devastating,
                reposts=source.reposts,
                judged=choice.judged,
                kept=choice.judged - len(choice.screened),
            )

            for url in choice.urls:

                details = result.details.get(url) or {}
                published = result.published.get(url)
                feed_title = details.get("title")
                reading = choice.readings.get(url)

                # How well it fits the groups asked for (none asked: every
                # topic was, and nothing is judged).
                fit = ranking.group_fit(reading, topics) if groups else None
                if fit is not None:
                    fits[url] = fit
                    nearest[url] = reading.nearest_topic

                candidate = {
                    "url": url,
                    "source": source.id,
                    "sourceName": source.name,
                    "language": source.language,
                    "groups": [group for group in source.groups_in(edition) if not groups or group in groups],
                    "title": feed_title or title_from_url(url),
                    "titleFrom": "feed" if feed_title else "url",
                    "summary": details.get("summary"),
                    # The feed's picture, a link (rss.entry_image); None
                    # from a section page, which fetches no article.
                    "image": details.get("image"),
                    "publishedAt": published.isoformat(timespec="seconds") if published else None,
                    "method": result.method,
                    # Kept whole, so the weights can be refitted from the
                    # recorded rounds without embedding anything again.
                    "reading": (
                        {**reading.to_dict(), "groupFit": None if fit is None else round(fit, 4)}
                        if reading else None
                    ),
                }

                # Its outlet mostly republishes others' reporting: ranked
                # lower (ranking.REPOST_FACTOR), and the page says why.
                if source.reposts:
                    candidate["repost"] = True

                candidates.append(candidate)
                to_rank.append((candidate, reading, standing, fit))

            rows.append({
                "source": source.id,
                "name": source.name,
                "language": source.language,
                "method": result.method,
                "discovered": len(result.urls),
                "alreadyStored": already,
                "candidates": len(choice.urls),
                "deferred": choice.deferred,
                "judged": choice.judged,
                "screened": len(choice.screened),
                "stale": result.stale,
                "error": result.error if not result.urls else None,
            })

        # The person's emphasis applies only where there is a topic to
        # weigh: groups asked for, and some candidate's fit read.
        applied = ranking.applied_emphasis(topic_emphasis, signal=bool(fits))

        for candidate, reading, standing, fit in to_rank:
            candidate["rank"] = ranking.rank(
                reading, standing, fit,
                emphasis=ranking.WITHOUT_TOPIC if applied is None else applied,
                feedback=feedback,
            )

        vectors = {
            url: reading.vector
            for choice in picked
            for url, reading in choice.readings.items()
            if reading.vector is not None
        }

        candidates = ranking.ordered(candidates, fits, nearest, vectors)

        return {
            "startedAt": started.isoformat(timespec="seconds"),
            "edition": edition,
            "groups": list(groups or []),
            "topics": topics,
            "perSource": per_source,
            "sources": rows,
            "candidates": candidates,
            # How this order came about, so it can be explained later:
            # the weights, the emphasis asked for and the one applied.
            "ranking": ranking.described(topic_emphasis, applied),
            "screen": screen,
            "screened": [entry for choice in picked for entry in choice.screened],
            "totals": {
                "sources": len(rows),
                "discovered": sum(row["discovered"] for row in rows),
                "alreadyStored": sum(row["alreadyStored"] for row in rows),
                "candidates": len(candidates),
                "deferred": sum(row["deferred"] for row in rows),
                "screened": sum(row["screened"] for row in rows),
                "stale": sum(row["stale"] for row in rows),
                "failed": sum(1 for row in rows if row["error"] and not row["discovered"]),
                # Ranked after every distinct story: the same story again.
                "sameStory": sum(1 for candidate in candidates if candidate.get("sameStoryAs")),
                # Ranked after those that fit: nearer another group's topic.
                "otherGroup": sum(1 for candidate in candidates if candidate.get("otherGroup")),
            },
        }

    def _pick(
        self,
        sources: list[NewsSource],
        results: list[DiscoveryResult],
        fresh_by_source: list[list[str]],
        per_source: int,
        topics: list[str] | None = None,
        edition: str = "positive",
    ) -> tuple[list[_Picked], dict]:
        """
        Each source's share: the mission screen over the first
        per_source x SCREEN_DEPTH of its new articles, then the first
        per_source of those it kept. A positive outlet's are held only to
        the format rules (not an article), never to the subject: its
        editors chose. Its record still counts 1.
        One batched pass over every source's share, not one per source.
        The screen's state comes back with it - "ok", "off" (none
        configured) or "unavailable" (inference/ could not be reached:
        nothing was left out or read, and the round says so).
        """

        screener = self.screen_for(edition)

        # A positive outlet's too: the screen leaves out its roundups and
        # promotions (mission_screen.FORMATS), and its slots go to what
        # follows them.
        pools = [
            fresh[: per_source * SCREEN_DEPTH] if screener is not None else []
            for fresh in fresh_by_source
        ]

        titled = [
            (url, source.positive_editorial, Candidate(
                title=_title(url, result),
                summary=(result.details.get(url) or {}).get("summary"),
                language=source.language,
            ))
            for source, pool, result in zip(sources, pools, results)
            for url in pool
        ]

        state = {
            "status": "off" if screener is None else "ok",
            "margin": MARGIN,
            "margins": getattr(screener, "margins", MARGINS),
            "error": None,
        }
        verdicts, readings = {}, {}

        if titled:
            try:
                assessments = screener.assess(
                    [candidate for _, _, candidate in titled],
                    exempt=[exempt for _, exempt, _ in titled],
                )
                for (url, _, _), assessment in zip(titled, assessments):
                    if assessment.verdict is not None:
                        verdicts[url] = assessment.verdict
                    if assessment.reading is not None:
                        readings[url] = assessment.reading
            except Exception as exc:
                # Every candidate is kept and the round says why: a screen
                # that fails must not look like one that passed everything.
                logger.warning("Mission screen unavailable; nothing left out", exc_info=True)
                state.update(status="unavailable", error=str(exc))
                pools = [[] for _ in pools]
                verdicts, readings = {}, {}

        picked = []

        for source, result, fresh, pool in zip(sources, results, fresh_by_source, pools):

            if not pool:
                urls = fresh[:per_source]
                out = []
            else:
                kept = [url for url in pool if url not in verdicts]
                # A source's slots go first to what fits the groups asked
                # for (ranking.GROUP_FIT), each part in feed order: on
                # 2026-10-09 Positive News's breakfast advice took one of
                # its three in Environment and in Culture.
                if topics:
                    kept = sorted(kept, key=lambda url: not _fits(readings.get(url), topics))
                urls = kept[:per_source]
                out = [url for url in pool if url in verdicts]

            picked.append(_Picked(
                urls=urls,
                screened=[
                    {
                        "url": url,
                        "source": source.id,
                        "sourceName": source.name,
                        "title": _title(url, result),
                        "offMission": verdicts[url].off_mission,
                        "margin": verdicts[url].margin,
                        "nearestTopic": verdicts[url].nearest_topic,
                    }
                    for url in out
                ],
                deferred=len(fresh) - len(urls) - len(out),
                judged=0 if source.positive_editorial else len(pool),
                readings={url: readings[url] for url in urls if url in readings},
            ))

        return picked, state

    def _discover(self, source: NewsSource, topics: list[str] | None = None) -> DiscoveryResult:

        try:
            return self.discovery.run(source, topics=topics if topics is not None else list(TOPICS))
        except Exception as exc:
            logger.warning("Discovery failed for %s", source.id, exc_info=True)
            return DiscoveryResult(error=str(exc))

    def stored_urls(self) -> set[str]:
        """Every article already in the lake, by host and path: what no round offers again."""

        return self._stored_urls()

    def _stored_urls(self) -> set[str]:
        """Every article URL already in the lake's raw layer."""

        try:
            records = self.lake.list(DataLayer.RAW)
        except Exception:
            logger.warning("Could not read the lake; nothing counts as stored", exc_info=True)
            return set()

        urls = set()

        for record in records:

            url = (record.get("lineage") or {}).get("source_url") or (
                record.get("article") or {}
            ).get("url")

            if url:
                urls.add(comparable_url(url))

        return urls
