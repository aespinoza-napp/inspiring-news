"""
The walk behind "For you": PageRank, started again and again from one
reader's own stories (2026-12-01; docs/decisions/news-map.md, "For you
walks the news").

A reader moves at random over the stories: from one, they pick one of
its connections (a name, a topic, a claim, an evidence page) by its
strength, then one of the stories that share it. With probability
`restart` they go back to one of their own stories instead. A story's
value is how often the walk is on it, so one that shares nothing with a
saved story directly is still reached through the stories in between.

Dividing a connection among the stories that share it is what keeps the
walk on subject: 125 of the 214 stories of 1 Dec carry Sustainability,
so sharing it says little; a name two stories share says a lot.

It needs no embeddings, which the graph does not hold.
"""

from __future__ import annotations

import threading
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from src.config import for_you as config

# The walk has settled when a step moves less than this in all. With a
# restart of r each step shrinks the change by (1 - r), so 0.15 needs
# about 100 steps; the cap is only a guard.
SETTLED = 1e-8
MAX_STEPS = 200


@dataclass(frozen=True)
class Connection:
    """What two stories or more share."""

    kind: str  # "claim" | "evidence" | "entity" | "topic"
    key: str


@dataclass(frozen=True)
class _Built:
    ids: list[str]
    at: dict[str, int]
    connections: list[Connection]
    # One entry per story and connection, in story order.
    story: np.ndarray
    connection: np.ndarray
    leave: np.ndarray  # from the story, the chance of picking the connection
    enter: np.ndarray  # from the connection, the chance of picking the story
    # story i's entries are first[i] up to first[i + 1]
    first: np.ndarray
    unconnected: np.ndarray


class StoryWalk:
    """
    The walk over one set of stories (MapArticle). Cheap to make: what it
    needs is built on the first walk and kept, so a map nobody asks For you
    of never pays for it.
    """

    def __init__(self, articles: list, strengths: dict[str, float]):

        self._articles = articles
        self._strengths = strengths
        self._lock = threading.Lock()
        self._built: _Built | None = None
        self._everywhere: dict[float, np.ndarray] = {}

    def _build(self) -> _Built:

        with self._lock:

            if self._built is not None:
                return self._built

            sharing: dict[Connection, list[tuple[int, int, float]]] = defaultdict(list)

            for i, article in enumerate(self._articles):
                for place, (connection, share) in enumerate(_connections(article)):
                    sharing[connection].append((i, place, share))

            rows: list[tuple[int, int, int, float, float]] = []
            connections: list[Connection] = []

            for connection, members in sharing.items():

                if len(members) < 2:
                    continue

                total = sum(share for _, _, share in members)

                for i, place, share in members:
                    rows.append((i, place, len(connections), self._strengths[connection.kind] * share, share / total))

                connections.append(connection)

            # Each story's connections in its own order, its most mentioned
            # name first: `through` gives a tie to the first.
            rows.sort(key=lambda row: (row[0], row[1]))

            count = len(self._articles)
            story = np.array([row[0] for row in rows], dtype=np.int64)
            strength = np.array([row[3] for row in rows], dtype=np.float64)
            out = np.bincount(story, weights=strength, minlength=count)

            self._built = _Built(
                ids=[article.id for article in self._articles],
                at={article.id: i for i, article in enumerate(self._articles)},
                connections=connections,
                story=story,
                connection=np.array([row[2] for row in rows], dtype=np.int64),
                leave=strength / out[story],
                enter=np.array([row[4] for row in rows], dtype=np.float64),
                first=np.searchsorted(story, np.arange(count + 1)),
                unconnected=out == 0.0,
            )

            return self._built

    def run(self, starts: dict[str, float], restart: float) -> "Visits | None":
        """
        One walk, starting again at `starts` (story id -> how much of the
        starts it is). Ids the map does not hold are left out. None when
        none is left to start from.
        """

        built = self._build()
        origin = np.zeros(len(built.ids), dtype=np.float64)

        for article_id, share in starts.items():
            i = built.at.get(article_id)
            if i is not None and share > 0:
                origin[i] += share

        total = origin.sum()

        return Visits(built, origin / total, _settle(built, origin / total, restart)) if total else None

    def everywhere(self, restart: float) -> dict[str, float]:
        """The walk started anywhere: how well connected each story is. Kept, since it is nobody's own."""

        built = self._build()

        if restart not in self._everywhere:
            origin = np.full(len(built.ids), 1.0 / max(1, len(built.ids)))
            self._everywhere[restart] = _settle(built, origin, restart)

        return dict(zip(built.ids, self._everywhere[restart].tolist()))


def _into(built: _Built, now: np.ndarray) -> np.ndarray:
    """How often the walk picks each connection, from where it is now."""

    return _sums(built.connection, now[built.story] * built.leave, len(built.connections))


def _sums(of: np.ndarray, values: np.ndarray, count: int) -> np.ndarray:
    """
    The values added up by what they are of. np.bincount answers integers
    when there is nothing to add, weights or not, and a map whose stories
    share nothing then broke on the next line.
    """

    return np.bincount(of, weights=values, minlength=count).astype(np.float64)


def _settle(built: _Built, origin: np.ndarray, restart: float) -> np.ndarray:

    now = origin.copy()

    for _ in range(MAX_STEPS):

        moved = _sums(built.story, _into(built, now)[built.connection] * built.enter, len(built.ids))
        # From a story that shares nothing, the walk starts again.
        moved += now[built.unconnected].sum() * origin

        following = restart * origin + (1.0 - restart) * moved
        change = float(np.abs(following - now).sum())
        now = following

        if change < SETTLED:
            break

    return now


class Visits:
    """How often one walk is on each story (they sum to 1), and what brought it there."""

    def __init__(self, built: _Built, origin: np.ndarray, now: np.ndarray):

        self._built = built
        self._origin = origin
        self._now = now
        self._into = _into(built, now)

    def values(self) -> dict[str, float]:
        return dict(zip(self._built.ids, self._now.tolist()))

    def through(self, article_id: str) -> tuple[Connection, bool] | None:
        """
        The connection that brings the walk to a story most often, and
        whether a story it starts from shares it too. Steps from the story
        back to itself are not counted. A tie goes to the story's own order,
        its most mentioned name first. None when nothing brings it there.
        """

        built = self._built
        i = built.at.get(article_id)

        if i is None:
            return None

        best, best_value = None, 0.0

        for entry in range(built.first[i], built.first[i + 1]):

            c = built.connection[entry]
            value = (self._into[c] - self._now[i] * built.leave[entry]) * built.enter[entry]

            if value > best_value + 1e-15:
                best, best_value = int(c), float(value)

        if best is None:
            return None

        sharing = built.story[built.connection == best]

        return built.connections[best], bool(np.any(self._origin[sharing[sharing != i]] > 0))


def _connections(article):
    """
    Each of a story's connections, with how much of it the story carries,
    always in the same order. A set's order changes with every process:
    the same story gave a different reason after a restart (2026-12-01).
    """

    for claim in article.claims:
        yield Connection("claim", claim), 1.0

    for url in sorted(article.evidence):
        yield Connection("evidence", url), 1.0

    for key in dict.fromkeys(entity.key for entity in article.entities):
        yield Connection("entity", key), 1.0

    for key, confidence in article.topics:
        # A topic at confidence 0 was worked out from the site's own labels,
        # not read by the classifier: it places a story, it connects nothing.
        share = min(1.0, confidence / config.TOPIC_FULL_CONFIDENCE)
        if share > 0:
            yield Connection("topic", key), share
