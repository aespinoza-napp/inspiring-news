"""
"For you" (docs/goals.md, N7): the published stories that fit what a
reader follows, each with the parts of its score and why it is there.

Stateless: the reader's interests, saved and hidden stories and their
"not interested" factors come in with the request (from their account,
or from their browser when signed out), and nothing is stored here.

Every story is scored in parts, each in [0, 1] (src/config/for_you.py).
Since 2026-12-01 three of them are walks over the news, a PageRank that
starts again from what the reader chose (walk.py): the topics and
sections they follow, the names they follow, and the stories they saved.
A story sharing nothing with those directly is reached through the ones
in between. The fourth is freshness. The score is the parts weighted by
the reader's weights, which sum to 1, so what is shown adds up to it.
Then two rules of variety, in this order: within the first ten, at most
7 from a topic the reader follows and 3 from any other; and of two
stories from one outlet within an hour, only the better one. A saved or
hidden story is never offered.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import numpy as np

from src.config import for_you as config
from src.config.topics import GROUP_OF, TOPIC_GROUP_NAMES
from src.services.news_map.days import today as madrid_today
from src.services.news_map.layout import anchors
from src.services.news_map.walk import Visits

PARTS = tuple(config.FOR_YOU_WEIGHTS)


@dataclass
class ReaderProfile:
    groups: set[str] = field(default_factory=set)
    topics: set[str] = field(default_factory=set)
    entities: set[str] = field(default_factory=set)
    saved: set[str] = field(default_factory=set)
    hidden: set[str] = field(default_factory=set)
    # Per part, in [NOT_INTERESTED_FLOOR, 1]: 1 unless "not interested" lowered it.
    factors: dict[str, float] = field(default_factory=dict)

    @classmethod
    def of(cls, interests: list[dict], saved=(), hidden=(), factors=None) -> "ReaderProfile":

        profile = cls(saved=set(saved), hidden=set(hidden), factors=dict(factors or {}))

        for item in interests:
            kind, key = item.get("kind"), item.get("key")
            if kind == "group":
                profile.groups.add(key)
            elif kind == "topic":
                profile.topics.add(key)
            elif kind == "entity":
                profile.entities.add(key)

        return profile

    @property
    def empty(self) -> bool:
        return not (self.groups or self.topics or self.entities or self.saved)


def reader_weights(factors: dict[str, float]) -> dict[str, float]:
    """The base weights scaled by the reader's factors, summing to 1 again."""

    scaled = {
        part: weight * min(1.0, max(config.NOT_INTERESTED_FLOOR, float(factors.get(part, 1.0))))
        for part, weight in config.FOR_YOU_WEIGHTS.items()
    }
    total = sum(scaled.values())

    return {part: value / total for part, value in scaled.items()}


def lowered(factors: dict[str, float], part: str) -> dict[str, float]:
    """The factors after one "not interested" because of `part`."""

    if part not in PARTS:
        return dict(factors)

    current = float(factors.get(part, 1.0))

    return {**factors, part: max(config.NOT_INTERESTED_FLOOR, current * config.NOT_INTERESTED_STEP)}


def _age_days(day: str | None, today: date) -> float | None:

    if not day:
        return None

    try:
        return max(0.0, (today - date.fromisoformat(day)).days)
    except ValueError:
        return None


def starts_of(context, profile: ReaderProfile) -> dict[str, dict[str, float]]:
    """
    Where each walk starts again: for each part, the stories the reader's
    own choices name, and how much of the starts each one is. A hidden
    story never starts a walk.
    """

    starts: dict[str, dict[str, float]] = {"topic": {}, "entity": {}, "nearness": {}}

    for article in context.articles:

        if article.id in profile.hidden:
            continue

        value = _topic_match(article, profile)
        if value > 0:
            starts["topic"][article.id] = value

        if article.id in profile.saved:
            starts["nearness"][article.id] = 1.0

    # Each followed name has the same share, split among its stories, so a
    # rare name counts more for each story than a common one.
    for entity, ids in context.entity_rows:
        if entity.key in profile.entities:
            for article_id in ids:
                if article_id not in profile.hidden:
                    starts["entity"][article_id] = starts["entity"].get(article_id, 0.0) + 1.0 / len(ids)

    return starts


def _topic_match(article, profile: ReaderProfile) -> float:

    value = max(
        (min(1.0, confidence / config.TOPIC_FULL_CONFIDENCE) for key, confidence in article.topics if key in profile.topics),
        default=0.0,
    )

    return config.GROUP_SHARE if value == 0.0 and article.group in profile.groups else value


def _as_part(context, visits: Visits | None, offered: set[str], restart: float, divided: bool) -> dict[str, float]:
    """A walk as a part: 1 for the story on offer it values most."""

    if visits is None:
        return {}

    values = {article_id: value for article_id, value in visits.values().items() if article_id in offered}

    if divided:
        anywhere = context.walk.everywhere(restart)
        values = {article_id: value / anywhere[article_id] for article_id, value in values.items()}

    most = max(values.values(), default=0.0)

    return {article_id: value / most for article_id, value in values.items()} if most > 0 else {}


def _meaning(context, saved: set[str]) -> dict[str, float] | None:
    """
    Each story's meaning against the saved ones' mean direction, in [0, 1].
    None when there is nothing to compare: the graph holds no embeddings.
    """

    if not saved or context.matrix is None:
        return None

    rows = [i for i, article_id in enumerate(context.matrix_ids) if article_id in saved]

    if not rows:
        return None

    mean = context.matrix[rows].mean(axis=0)
    norm = float(np.linalg.norm(mean))

    if not norm:
        return None

    span = config.NEARNESS_FULL - config.NEARNESS_FROM

    return {
        article_id: float(min(1.0, max(0.0, (cosine - config.NEARNESS_FROM) / span)))
        for article_id, cosine in zip(context.matrix_ids, context.matrix @ (mean / norm))
    }


def scored(
    context,
    profile: ReaderProfile,
    today: date | None = None,
    walked: tuple[str, ...] | None = None,
    restart: float | None = None,
    divided: bool | None = None,
) -> tuple[list[tuple], dict[str, Visits | None]]:
    """
    Every story on offer as (score, article, parts shown, direct reasons),
    best first, before the rules of variety; and each part's walk, to say
    why a story is there. `walked`, `restart` and `divided` are the
    configuration's unless given: `walked=()` is the direct scores alone,
    For you as it was until 2026-12-01, which the experiment compares with
    (src/evaluation/for_you_experiment.py).
    """

    today = today or madrid_today()
    walked = config.WALKED_PARTS if walked is None else walked
    restart = config.WALK_RESTART if restart is None else restart
    divided = config.WALK_DIVIDED if divided is None else divided

    weights = reader_weights(profile.factors)
    names = {entity.key: (entity.name, len(ids)) for entity, ids in context.entity_rows}
    topic_names = {key: a.name for key, a in anchors().items()}

    offered = {article.id for article in context.articles} - profile.saved - profile.hidden
    starts = starts_of(context, profile)
    runs = {part: context.walk.run(starts[part], restart) for part in walked}
    walks = {part: _as_part(context, run, offered, restart, divided) for part, run in runs.items()}
    meaning = _meaning(context, profile.saved)

    rows = []

    for article in context.articles:

        if article.id not in offered:
            continue

        reasons = []

        topic = _topic_match(article, profile)

        followed = [key for key, confidence in article.topics if key in profile.topics and confidence > 0]
        reasons.extend(f"you follow {topic_names.get(key, key)}" for key in followed)
        if topic > 0 and not followed:
            reasons.append(f"in {TOPIC_GROUP_NAMES.get(article.group, article.group)}, which you follow")

        entity = 0.0
        for e in article.entities:
            if e.key in profile.entities:
                entity += 2.0 / max(1, names.get(e.key, (e.name, 1))[1])
                reasons.append(f"you follow {e.name}")

        close = (meaning or {}).get(article.id, 0.0)
        if close > 0:
            reasons.append("close to stories you saved")

        parts = {"topic": topic, "entity": min(1.0, entity), "nearness": close}

        for part, walk in walks.items():
            value = walk.get(article.id, 0.0)
            # With embeddings, what a story means counts as much as what it shares.
            parts[part] = (value + close) / 2 if part == "nearness" and meaning is not None else value

        age = _age_days(article.day, today)
        parts["freshness"] = 0.5 ** (age / config.FRESHNESS_HALF_LIFE_DAYS) if age is not None else 0.0

        shown = {part: round(weights[part] * parts[part], 4) for part in PARTS}

        rows.append((round(sum(shown.values()), 4), article, shown, list(dict.fromkeys(reasons))))

    rows.sort(key=lambda row: (-row[0], -row[1].sort_at, row[1].id))

    return rows, runs


def rank(context, profile: ReaderProfile, limit: int = 20, today: date | None = None) -> dict:
    """
    `context` is a news_map.search.SearchContext: the published stories,
    the names with their stories, the unit vectors, and the walk.
    """

    rows, runs = scored(context, profile, today)

    return {
        "weights": {part: round(w, 4) for part, w in reader_weights(profile.factors).items()},
        "baseWeights": dict(config.FOR_YOU_WEIGHTS),
        "coldStart": profile.empty,
        "considered": len(rows),
        "items": [
            {
                "id": article.id,
                "title": article.title,
                "source": article.source,
                "day": article.day,
                "verdict": article.verdict,
                "x": round(article.x, 4),
                "y": round(article.y, 4),
                "score": score,
                "parts": shown,
                # The part that counts most: what "not interested" lowers.
                "mainPart": max(shown, key=lambda part: shown[part]),
                "reasons": _reasons(context, runs, article, shown, reasons),
            }
            for score, article, shown, reasons in _varied(rows, profile, limit)
        ],
    }


def _reasons(context, runs: dict[str, Visits | None], article, shown: dict[str, float], direct: list[str]) -> list[str]:
    """
    Why a story is there: what it matches directly, what it shares with a
    saved story, and, for a story the walk reached without either, the
    connection that brought it there. Asked only of the stories shown.
    """

    reasons = list(direct)
    saved = runs.get("nearness")
    found = saved.through(article.id) if saved else None

    if found and found[1]:
        reasons.append(_shared(context, found[0]))

    if not reasons:

        # The walk that counts most for it. Freshness is not one.
        part = max((name for name, run in runs.items() if run), key=lambda name: shown[name], default=None)
        found = runs[part].through(article.id) if part and shown[part] > 0 else None

        if found:
            to = "stories you saved" if part == "nearness" else "what you follow"
            reasons.append(f"linked to {to} through {_name(context, found[0])}")

    return list(dict.fromkeys(reasons)) or (["new"] if shown["freshness"] > 0 else [])


def _name(context, connection) -> str:

    if connection.kind == "entity":
        return next((entity.name for entity, _ in context.entity_rows if entity.key == connection.key), connection.key)

    if connection.kind == "topic":
        return anchors()[connection.key].name

    return "a claim they share" if connection.kind == "claim" else "a page both were checked against"


def _shared(context, connection) -> str:

    if connection.kind == "entity":
        return f"names {_name(context, connection)}, like a story you saved"

    if connection.kind == "topic":
        return f"about {_name(context, connection)}, like a story you saved"

    if connection.kind == "claim":
        return "makes the same claim as a story you saved"

    return "checked against the same page as a story you saved"


def _main_topic(article) -> str | None:
    return article.topics[0][0] if article.topics else None


def _varied(scored: list, profile: ReaderProfile, limit: int) -> list:
    """
    The rules of variety, greedily down the ranked list. What the topic
    caps hold back out of the first ten comes straight after them, best
    first; the outlet rule holds throughout.
    """

    chosen: list = []
    per_topic: dict[str, int] = {}
    by_outlet: dict[str, list[float]] = {}
    held: list = []

    def crowded(article) -> bool:
        return any(abs(article.sort_at - other) < config.SAME_OUTLET_SECONDS for other in by_outlet.get(article.source, []))

    def take(row) -> None:
        article = row[1]
        chosen.append(row)
        by_outlet.setdefault(article.source, []).append(article.sort_at)
        topic = _main_topic(article)
        if len(chosen) <= config.DIVERSITY_WINDOW and topic is not None:
            per_topic[topic] = per_topic.get(topic, 0) + 1

    def release() -> None:
        while held and len(chosen) < limit:
            row = held.pop(0)
            if not crowded(row[1]):
                take(row)

    for row in scored:

        if len(chosen) >= limit:
            break

        article = row[1]

        if crowded(article):
            continue

        topic = _main_topic(article)

        if len(chosen) < config.DIVERSITY_WINDOW and topic is not None:
            followed = topic in profile.topics or GROUP_OF.get(topic) in profile.groups
            cap = config.MAX_FROM_A_FOLLOWED_TOPIC if followed else config.MAX_FROM_ANOTHER_TOPIC
            if per_topic.get(topic, 0) >= cap:
                held.append(row)
                continue

        take(row)

        if len(chosen) == config.DIVERSITY_WINDOW:
            release()

    release()

    return chosen
