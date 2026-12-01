"""
`experiments for-you`: is a walk over the news a better For you than
direct matches? (src/services/news_map/walk.py, 2026-12-01)

The rule was written before any run:
data/evaluation/experiments/for_you/rule.md. Test A saves one post and
asks whether the posts the editors tagged alike come back; test B follows
one topic and asks whether its section of the site still leads.

Reads the map's stories as the app does (Neo4j, MAP_SOURCE=graph) and the
editors' tags from the WordPress import's snapshot, which neither ranking
reads. Both are on one machine only, so the result keeps every query.
"""

from __future__ import annotations

import json
import math
from collections import Counter
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np

from src.config.topics import GROUP_OF, TOPICS
from src.evaluation.experiments import table
from src.services.news_map.for_you import ReaderProfile, scored
from src.services.news_map.index import MapIndex
from src.services.reader.views import reader_id

SNAPSHOT = Path("data/imports/inspiringnews-buenasnoticias.WordPress.2026-11-03/snapshot.jsonl")

HOUSEKEEPING = {"Lo más leído", "Noticias destacadas", "Noticias", "Buenas noticias"}
MIN_POSTS, MAX_POSTS = 2, 15

TOP = 10
RESTARTS = (0.15, 0.3, 0.5)
# Without the division first: it wins a tie.
SETTINGS = tuple((restart, divided) for divided in (False, True) for restart in RESTARTS)
TIE = 0.005

SEED = 20261201
RESAMPLES = 10_000
TODAY = date(2026, 12, 1)

# The site's sections of each topic group (test B).
SECTIONS = {
    "society": {"SOCIEDAD"},
    "culture": {"CULTURA"},
    "environment": {"MEDIO AMBIENTE"},
    "science": {"CIENCIA", "TECNOLOGÍA"},
    "health": {"SALUD"},
}

ALL = ("topic", "entity", "nearness")


def read_posts(path: Path = SNAPSHOT) -> dict[str, dict]:
    """Each published post of the import: its tags and its site sections, by reader id."""

    posts = {}

    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row.get("status") == "publish":
            posts[reader_id(row["url"])] = {
                "title": row["title"],
                "tags": set(row.get("tags") or []),
                "sections": set(row.get("categories") or []),
            }

    return posts


def telling_tags(posts: dict[str, dict]) -> set[str]:

    carried = Counter(tag for post in posts.values() for tag in post["tags"])

    return {tag for tag, n in carried.items() if MIN_POSTS <= n <= MAX_POSTS and tag not in HOUSEKEEPING}


def without_wordpress_topics(articles: list) -> list:
    """The topic the map takes from the site's own labels would give the tags away."""

    return [replace(a, topics=tuple(t for t in a.topics if t[1] > 0)) for a in articles]


def index_of(articles: list) -> MapIndex:

    index = MapIndex(None, None, None)
    index.refresh = lambda: None
    index._rebuild(articles)

    return index


def ndcg(order: list[str], relevant: set[str], top: int = TOP) -> float:

    gained = sum(1.0 / math.log2(place + 2) for place, item in enumerate(order[:top]) if item in relevant)
    best = sum(1.0 / math.log2(place + 2) for place in range(min(top, len(relevant))))

    return gained / best if best else 0.0


def precision(order: list[str], relevant: set[str], top: int = TOP) -> float:
    return sum(1 for item in order[:top] if item in relevant) / top


def interval(values: list[float]) -> list[float]:
    """The mean, and its 95% bootstrap interval."""

    data = np.asarray(values, dtype=np.float64)
    rng = np.random.default_rng(SEED)
    means = data[rng.integers(0, len(data), size=(RESAMPLES, len(data)))].mean(axis=1)

    # Not rounded: the rule compares a bound with 0, and -0.00004 rounds to 0.
    return [float(v) for v in (data.mean(), np.percentile(means, 2.5), np.percentile(means, 97.5))]


def choose(means: dict[tuple[float, bool], float]) -> tuple[float, bool]:
    """The first of SETTINGS within TIE of the best (rule.md, step 1)."""

    best = max(means.values())

    return next(setting for setting in SETTINGS if means[setting] >= best - TIE)


def for_you_experiment(articles: list, posts: dict[str, dict]) -> dict:

    articles = without_wordpress_topics(articles)
    index = index_of(articles)
    context = index.search_context()
    on_map = {article.id for article in articles}

    def order(profile: ReaderProfile, candidates: set[str], **settings) -> list[str]:
        return [row[1].id for row in scored(context, profile, TODAY, **settings)[0] if row[1].id in candidates]

    # --- Test A ---------------------------------------------------------

    tags = telling_tags(posts)
    tagged = {post_id: posts[post_id]["tags"] & tags for post_id in posts if post_id in on_map and posts[post_id]["tags"] & tags}
    queries = []

    for query in sorted(tagged):

        candidates = set(tagged) - {query}
        relevant = {other for other in candidates if tagged[other] & tagged[query]}

        if not relevant:
            # Its tag is on another published post that is not on the map.
            continue

        profile = ReaderProfile.of([], saved=[query])
        linked = {row["id"]: row["score"] for row in index.links(query, limit=len(articles))["related"]}
        newest = {article.id: (-article.sort_at, article.id) for article in articles}
        connected = sorted(candidates, key=lambda item: (-linked.get(item, 0.0), newest[item]))

        queries.append({
            "id": query,
            "title": posts[query]["title"],
            "half": "even" if int(query[-1], 16) % 2 == 0 else "odd",
            "relevant": len(relevant),
            "candidates": len(candidates),
            "today": ndcg(order(profile, candidates, walked=()), relevant),
            "connections": ndcg(connected, relevant),
            "walk": {
                f"{restart}{'/divided' if divided else ''}":
                    ndcg(order(profile, candidates, walked=ALL, restart=restart, divided=divided), relevant)
                for restart, divided in SETTINGS
            },
        })

    def key(setting: tuple[float, bool]) -> str:
        return f"{setting[0]}{'/divided' if setting[1] else ''}"

    even = [q for q in queries if q["half"] == "even"]
    odd = [q for q in queries if q["half"] == "odd"]

    means = {setting: float(np.mean([q["walk"][key(setting)] for q in even])) for setting in SETTINGS}
    chosen = choose(means)

    against_today = interval([q["walk"][key(chosen)] - q["today"] for q in odd])
    against_connections = interval([q["walk"][key(chosen)] - q["connections"] for q in odd])

    saved = {
        "tags": len(tags),
        "queries": {"even": len(even), "odd": len(odd)},
        "relevantPerQuery": round(float(np.mean([q["relevant"] for q in queries])), 2),
        "candidatesPerQuery": round(float(np.mean([q["candidates"] for q in queries])), 2),
        "evenMeans": {key(setting): round(value, 4) for setting, value in means.items()},
        "chosen": {"restart": chosen[0], "divided": chosen[1]},
        "odd": {
            "today": interval([q["today"] for q in odd]),
            "connections": interval([q["connections"] for q in odd]),
            "walk": interval([q["walk"][key(chosen)] for q in odd]),
            "walkMinusToday": against_today,
            "walkMinusConnections": against_connections,
        },
    }

    # --- Test B ---------------------------------------------------------

    sections = set().union(*SECTIONS.values())
    placed = {post_id: posts[post_id]["sections"] & sections for post_id in posts if post_id in on_map and posts[post_id]["sections"] & sections}
    readers = []

    for topic in TOPICS:

        relevant = {post_id for post_id, own in placed.items() if own & SECTIONS[GROUP_OF[topic]]}
        profile = ReaderProfile.of([{"kind": "topic", "key": topic}])

        readers.append({
            "topic": topic,
            "group": GROUP_OF[topic],
            "today": precision(order(profile, set(placed), walked=()), relevant),
            "walk": precision(order(profile, set(placed), walked=ALL, restart=chosen[0], divided=chosen[1]), relevant),
        })

    followed_difference = interval([r["walk"] - r["today"] for r in readers])

    followed = {
        "readers": len(readers),
        "posts": len(placed),
        "today": interval([r["today"] for r in readers]),
        "walk": interval([r["walk"] for r in readers]),
        "walkMinusToday": followed_difference,
    }

    # --- What the rule says -----------------------------------------------

    walked = []

    if followed_difference[2] >= 0:
        walked += ["topic", "entity"]
    if against_today[2] >= 0:
        walked.append("nearness")

    return {
        "stories": len(articles),
        "saved": saved,
        "followed": followed,
        "decision": {"walked": walked, **saved["chosen"]},
        "queries": queries,
        "readers": readers,
    }


def for_you_report(result: dict) -> str:

    def shown(values: list[float]) -> str:
        return f"{values[0]:.3f} [{values[1]:.3f}, {values[2]:.3f}]"

    saved, followed, decision = result["saved"], result["followed"], result["decision"]
    odd = saved["odd"]

    return "\n".join([
        "# For you as a walk over the news",
        "",
        "The rule, written first: `../rule.md`.",
        "",
        f"{result['stories']} stories on the map. {saved['tags']} of the editors' tags count.",
        "",
        "## Test A: one saved post, the posts tagged alike (nDCG@10)",
        "",
        f"{saved['queries']['even']} queries to choose the setting, {saved['queries']['odd']} to report it. "
        f"On average {saved['relevantPerQuery']} relevant posts among {saved['candidatesPerQuery']} candidates.",
        "",
        "Choosing (even half):",
        "",
        table(["Restart", "Mean nDCG@10"], [[name, value] for name, value in saved["evenMeans"].items()]),
        "",
        f"Chosen: restart {decision['restart']}, {'divided' if decision['divided'] else 'not divided'}.",
        "",
        "Reporting (odd half):",
        "",
        table(["Ranking", "nDCG@10 [95%]"], [
            ["For you until 1 Dec", shown(odd["today"])],
            ["Direct connections, one step", shown(odd["connections"])],
            ["The walk", shown(odd["walk"])],
            ["**The walk minus For you until 1 Dec**", shown(odd["walkMinusToday"])],
            ["The walk minus direct connections", shown(odd["walkMinusConnections"])],
        ]),
        "",
        "## Test B: one followed topic, its section of the site (precision@10)",
        "",
        f"{followed['readers']} readers, {followed['posts']} posts.",
        "",
        table(["Ranking", "Precision@10 [95%]"], [
            ["For you until 1 Dec", shown(followed["today"])],
            ["The walk", shown(followed["walk"])],
            ["**The walk minus For you until 1 Dec**", shown(followed["walkMinusToday"])],
        ]),
        "",
        table(["Topic", "Group", "Until 1 Dec", "The walk"], [[r["topic"], r["group"], r["today"], r["walk"]] for r in result["readers"]]),
        "",
        "## By the rule",
        "",
        f"Parts that walk: {', '.join(decision['walked']) or 'none'}. The rest keep their direct score.",
        "",
    ])


def run_for_you() -> tuple[dict, str]:

    from src.container import get_map_index

    result = for_you_experiment(get_map_index().articles(), read_posts())

    return result, for_you_report(result)
