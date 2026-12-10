"""
The universe answers search and For you in the reader's browser when it is
served as plain files (universe/src/scripts/offline.ts, from the document
news_map/offline.py writes, 2026-12-10). It is a port, so it is held to the
Python it was ported from: the same stories, the same queries and readers,
the same answers, field for field - order, scores and reasons included.

The TypeScript runs under Node (universe/tests/offline-cli.ts). Without a
Node that strips types itself (22.6+), the comparison skips; the document's
own tests do not need it.
"""

from __future__ import annotations

import json
import random
import shutil
import subprocess
from datetime import date
from pathlib import Path

import pytest

from src.config.topics import GROUP_OF, TOPICS
from src.services.news_map.for_you import ReaderProfile, rank
from src.services.news_map.index import WALK_STRENGTHS, Entity, MapArticle
from src.services.news_map.offline import OFFLINE_VERSION, offline_document
from src.services.news_map.search import MapSearch, SearchContext, fold
from src.services.news_map.walk import StoryWalk

ROOT = Path(__file__).resolve().parents[4]
CLI = ROOT / "universe" / "tests" / "offline-cli.ts"

TODAY = date(2026, 12, 10)

NAMES = [
    ("UNICEF", "organization"), ("Ada Lovelace", "person"), ("Barça", "organization"), ("Asturias", "location"),
    ("Fundación Oso", "organization"), ("Brasil", "country"), ("Bogotá", "city"), ("Nobel", "event"),
    ("Greta Thunberg", "person"), ("ONU", "organization"), ("España", "country"), ("Artemis II", "event"),
    ("Médicos Sin Fronteras", "organization"), ("Ñandú", "product"), ("São Paulo", "city"),
]

WORDS = ["lobos", "vacunas", "escuelas", "océano", "teatro", "ciencia", "agua", "mujeres", "energía solar",
         "reciclaje", "música", "salud mental", "bosques", "Luna", "café"]


class Fixed:
    """A map index with nothing but its search context, as MapSearch asks it."""

    def __init__(self, context):
        self.context = context

    def search_context(self):
        return self.context


def stories(count: int = 48, seed: int = 11) -> list[MapArticle]:
    """Varied on purpose: topics at every confidence (0 included), shared names, claims and pages, days, outlets."""

    rng = random.Random(seed)
    keys = list(TOPICS)
    made = []

    for n in range(count):
        topics = tuple(sorted(
            ((key, rng.choice([0.0, 0.12, 0.31, 0.47, 0.5, 0.73])) for key in rng.sample(keys, rng.randint(0, 3))),
            key=lambda pair: -pair[1],
        ))
        names = [Entity(f"{kind}:{name.lower()}", name, kind) for name, kind in rng.sample(NAMES, rng.randint(0, 4))]
        day = rng.choice([None, "2026-12-10", "2026-12-09", "2026-12-04", "2026-11-28", "2026-10-01", "2025-06-30"])
        title = f"{rng.choice(WORDS).capitalize()} y {rng.choice(WORDS)}: historia {n}"

        made.append(MapArticle(
            id=f"{n:016x}",
            record_id=f"r{n}",
            title=title,
            language="es",
            day=day,
            source=rng.choice(["inspiringnews.ai", "elpais.com", "bbc.com"]),
            verdict=rng.choice([None, None, "TRUE", "FALSE"]),
            group=GROUP_OF[topics[0][0]] if topics else rng.choice([None, "nature"]),
            topics=topics,
            entities=tuple(names),
            claims={f"c{rng.randint(0, 30)}": "una afirmación" for _ in range(rng.randint(0, 2))},
            evidence=frozenset(f"https://example.org/{rng.randint(0, 20)}" for _ in range(rng.randint(0, 2))),
            x=rng.uniform(-1, 1),
            y=rng.uniform(-1, 1),
            approximate=None,
            # Some in one outlet within the hour of each other, for the outlet rule.
            sort_at=1_765_000_000 + rng.choice([0, 600, 1800, 7200, 86_400 * rng.randint(1, 40)]) + n,
            vector=None,
        ))

    return made


def context_of(articles: list[MapArticle]) -> SearchContext:

    mentions: dict[str, set[str]] = {}
    entities: dict[str, Entity] = {}

    for article in articles:
        for entity in article.entities:
            entities[entity.key] = entity
            mentions.setdefault(entity.key, set()).add(article.id)

    return SearchContext(
        version="test",
        articles=articles,
        entity_rows=[(entities[key], sorted(ids)) for key, ids in mentions.items()],
        matrix=None,
        matrix_ids=[],
        walk=StoryWalk(articles, WALK_STRENGTHS),
    )


QUERIES = ["UNICEF", "unicef", "lovelace", "barca", "BARÇA", "asturias", "fundacion", "lobos", "vacunas escuelas",
           "salud", "health", "energy", "océano", "Nandu", "sao", "a", "", "   ", "!!", "zzzz nada", "historia 7",
           "luna", "climate", "educación", "mujer"]


def profiles(articles: list[MapArticle]) -> list[dict]:

    some = articles[3]
    other = articles[17]
    names = [entity.key for article in articles for entity in article.entities]

    return [
        {"interests": [], "limit": 20},
        {"interests": [{"kind": "group", "key": "nature"}, {"kind": "group", "key": "health"}], "limit": 40},
        {"interests": [{"kind": "topic", "key": key} for key in list(TOPICS)[:5]], "limit": 40},
        {"interests": [{"kind": "entity", "key": names[0]}, {"kind": "entity", "key": names[5]},
                       {"kind": "group", "key": "society"}], "limit": 40},
        {"interests": [{"kind": "topic", "key": some.topics[0][0]}] if some.topics else [],
         "saved": [some.id, other.id], "hidden": [articles[0].id], "limit": 20},
        {"interests": [{"kind": "group", "key": "culture"}], "saved": [other.id],
         "factors": {"topic": 0.64, "freshness": 0.25}, "limit": 50},
    ]


def python_answers(context, queries, bodies) -> dict:

    search = MapSearch(Fixed(context))

    return {
        "search": [search.search(query, f"client-{i}", semantic=False) for i, query in enumerate(queries)],
        "forYou": [
            rank(context, ReaderProfile.of(body.get("interests", []), body.get("saved", []), body.get("hidden", []),
                                           body.get("factors", {})), body.get("limit", 20), TODAY)
            for body in bodies
        ],
    }


def node_answers(document, queries, bodies) -> dict:

    node = shutil.which("node")

    if node is None:
        pytest.skip("no node on this machine: the browser's search is not compared")

    major = int(subprocess.run([node, "--version"], capture_output=True, text=True).stdout.strip().lstrip("v").split(".")[0])

    if major < 22:
        pytest.skip(f"node {major} cannot run TypeScript as it is (22.6+)")

    flags = [] if major >= 23 else ["--experimental-strip-types", "--no-warnings"]
    answer = subprocess.run(
        [node, *flags, str(CLI)],
        input=json.dumps({"doc": document, "queries": queries, "profiles": bodies, "today": TODAY.isoformat()}),
        capture_output=True, text=True, timeout=120,
    )

    assert answer.returncode == 0, answer.stderr

    return json.loads(answer.stdout)


def test_the_browser_answers_search_and_for_you_as_the_backend_does():

    articles = stories()
    context = context_of(articles)
    document = json.loads(json.dumps(offline_document(context)))
    bodies = profiles(articles)

    expected = json.loads(json.dumps(python_answers(context, QUERIES, bodies)))
    answered = node_answers(document, QUERIES, bodies)

    for query, mine, theirs in zip(QUERIES, answered["search"], expected["search"]):
        assert mine == theirs, query

    for body, mine, theirs in zip(bodies, answered["forYou"], expected["forYou"]):
        assert mine == theirs, body

    # Not trivially equal: the searches find things, For you ranks and explains.
    assert sum(len(found["results"]) for found in expected["search"]) > 40
    assert all(answer["items"] for answer in expected["forYou"][1:])
    assert any("linked to" in reason for answer in expected["forYou"] for item in answer["items"] for reason in item["reasons"])


def test_the_document_carries_what_both_read_and_no_claim_or_page_in_words():

    articles = stories()
    document = offline_document(context_of(articles))
    text = json.dumps(document, ensure_ascii=False)

    assert document["offline"] == OFFLINE_VERSION
    assert [story["id"] for story in document["articles"]] == [article.id for article in articles]
    assert "una afirmación" not in text and "example.org" not in text
    # A claim two stories share is one number in both.
    shared = [story["claims"] for story in document["articles"] if story["claims"]]
    assert len({n for claims in shared for n in claims}) < sum(len(claims) for claims in shared)
    # Folded as search.py folds, so the browser folds only what is typed.
    assert ["organization:barça", "Barça", "organization", "barca"] in document["entities"]
    assert all(story["words"] == fold(article.title).split() for story, article in zip(document["articles"], articles))


def test_the_document_moves_only_with_what_it_holds():

    # The index's version moves with files' timestamps; a document carrying it
    # was a new search.json, and a new release, after every update (10 Dec).
    import dataclasses

    context = context_of(stories())

    assert offline_document(context) == offline_document(dataclasses.replace(context, version="another"))
    assert "version" not in offline_document(context)


def test_the_route_serves_it_open_beside_the_map(monkeypatch):

    from fastapi.testclient import TestClient

    import src.api.map_routes as map_routes
    from src.main import app

    articles = stories(12)
    context = context_of(articles)

    class Index(Fixed):
        def payload(self, kind, build, *parts):
            import gzip
            return '"t"', gzip.compress(json.dumps(build()).encode("utf-8"))

    monkeypatch.setattr(map_routes, "get_map_index", lambda: Index(context))

    answer = TestClient(app).get("/map/offline")

    assert answer.status_code == 200
    assert [story["id"] for story in answer.json()["articles"]] == [article.id for article in articles]
