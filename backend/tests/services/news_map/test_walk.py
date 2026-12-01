"""For you's walk (src/services/news_map/walk.py), against values worked out by hand."""

import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from src.services.news_map.index import WALK_STRENGTHS, Entity, MapArticle
from src.services.news_map.walk import Connection, StoryWalk


def story(name, entities=(), topics=(), claims=(), evidence=()):
    return MapArticle(
        id=name, record_id=name, title=name, language="en", day=None, source="Outlet", verdict=None, group=None,
        topics=tuple(topics), entities=tuple(Entity(key=e, name=e.title(), type="person") for e in entities),
        claims={c: c for c in claims}, evidence=frozenset(evidence), x=0.0, y=0.0, approximate=None,
        sort_at=0.0, vector=None,
    )


def walk_of(*articles):
    return StoryWalk(list(articles), WALK_STRENGTHS)


def test_two_stories_sharing_a_name_by_hand():

    # From either story the walk picks the only name, then either story: half and
    # half. From a: now_a = r + (1 - r)/2, now_b = (1 - r)/2.
    values = walk_of(story("a", ["ada"]), story("b", ["ada"])).run({"a": 1.0}, 0.2).values()

    assert values == pytest.approx({"a": 0.2 + 0.8 / 2, "b": 0.8 / 2}, abs=1e-6)


def test_a_walk_is_everywhere_once_in_all():

    walk = walk_of(
        story("a", ["ada"], [("space", 0.4)]), story("b", ["ada", "bob"]), story("c", ["bob"], [("space", 0.6)]), story("alone"),
    )

    assert sum(walk.run({"a": 2.0, "alone": 1.0}, 0.15).values().values()) == pytest.approx(1.0)
    assert sum(walk.everywhere(0.15).values()) == pytest.approx(1.0)


def test_a_story_two_steps_away_is_reached_and_one_that_shares_nothing_is_not():

    walk = walk_of(story("saved", ["ada"]), story("between", ["ada", "bob"]), story("beyond", ["bob"]), story("apart", ["eve"]))
    values = walk.run({"saved": 1.0}, 0.15).values()

    assert values["between"] > values["beyond"] > 0
    assert values["apart"] == 0


def test_a_name_few_stories_share_says_more_than_one_many_share():

    rare = [story("saved", ["rare", "common"]), story("near", ["rare"])]
    common = [story(f"far{i}", ["common"]) for i in range(10)]
    walk = walk_of(*rare, *common)

    # Almost always back at the start, so one step decides. Both names are
    # picked as often; 2 stories share one and 11 the other.
    one_step = walk.run({"saved": 1.0}, 0.999).values()
    assert one_step["near"] / one_step["far0"] == pytest.approx(11 / 2, rel=0.01)

    # It still says more with the restart For you uses.
    values = walk.run({"saved": 1.0}, 0.15).values()
    assert values["near"] > values["far0"]


def test_the_strengths_and_the_confidence_decide_what_the_walk_picks():

    # One name (2) and one topic at half its full confidence (0.3 x 0.5 = 0.15).
    walk = walk_of(story("a", ["ada"], [("space", 0.25)]), story("name", ["ada"]), story("topic", [], [("space", 0.25)]))
    built = walk._build()
    leave = {built.connections[c].kind: p for s, c, p in zip(built.story, built.connection, built.leave) if s == 0}

    assert leave == pytest.approx({"entity": 2 / 2.15, "topic": 0.15 / 2.15})


def test_a_topic_taken_from_the_sites_labels_connects_nothing():

    values = walk_of(story("a", [], [("space", 0.0)]), story("b", [], [("space", 0.0)])).run({"a": 1.0}, 0.15).values()

    assert values == pytest.approx({"a": 1.0, "b": 0.0})


def test_a_story_that_shares_nothing_sends_the_walk_back_to_the_start():

    values = walk_of(story("alone"), story("a", ["ada"]), story("b", ["ada"])).run({"alone": 1.0, "a": 1.0}, 0.15).values()

    # Without that, what reaches "alone" would be lost and these would not sum to 1.
    assert sum(values.values()) == pytest.approx(1.0)
    assert values["alone"] > 0.15 / 2


def test_no_start_on_the_map_is_no_walk():

    walk = walk_of(story("a", ["ada"]), story("b", ["ada"]))

    assert walk.run({}, 0.15) is None
    assert walk.run({"gone": 1.0}, 0.15) is None
    assert walk.run({"a": 0.0}, 0.15) is None
    assert walk.run({"a": 1.0, "gone": 5.0}, 0.15).values() == pytest.approx(walk.run({"a": 1.0}, 0.15).values())


def test_an_empty_map_and_one_with_no_connections_do_not_break():

    assert StoryWalk([], WALK_STRENGTHS).run({"a": 1.0}, 0.15) is None
    assert StoryWalk([], WALK_STRENGTHS).everywhere(0.15) == {}
    assert walk_of(story("a"), story("b")).run({"a": 1.0}, 0.15).values() == {"a": 1.0, "b": 0.0}


def test_walks_add_up_as_their_starts_do():

    # Why each part can be its own walk, and the score still be one PageRank.
    walk = walk_of(*[story(f"s{i}", [f"n{i % 3}", f"m{i % 4}"], [("space", 0.1 * (i % 5))]) for i in range(12)])
    one, other = walk.run({"s0": 1.0}, 0.3).values(), walk.run({"s7": 1.0}, 0.3).values()
    both = walk.run({"s0": 0.25, "s7": 0.75}, 0.3).values()

    for name in both:
        assert both[name] == pytest.approx(0.25 * one[name] + 0.75 * other[name], abs=1e-6)


def test_it_agrees_with_the_equation_solved_directly():

    rng = np.random.default_rng(1)
    articles = [story(f"s{i}", [f"n{n}" for n in rng.integers(0, 8, 3)], [("space", 0.5)] if i % 2 else []) for i in range(15)]
    walk = walk_of(*articles)
    built = walk._build()

    step = np.zeros((15, 15))
    for s, c, out in zip(built.story, built.connection, built.leave):
        for t, d, back in zip(built.story, built.connection, built.enter):
            if c == d:
                step[t, s] += out * back

    origin = np.zeros(15)
    origin[4] = 1.0
    step[:, built.unconnected] = origin[:, None]
    expected = np.linalg.solve(np.eye(15) - 0.85 * step, 0.15 * origin)

    assert np.allclose(list(walk.run({"s4": 1.0}, 0.15).values().values()), expected, atol=1e-6)


def test_what_brought_the_walk_to_a_story():

    walk = walk_of(
        story("saved", ["ada"], [("space", 0.5)]), story("direct", ["ada"], [("space", 0.5)]),
        story("beyond", ["bob"]), story("between", ["ada", "bob"]), story("apart", ["eve"]),
    )
    visits = walk.run({"saved": 1.0}, 0.15)

    assert visits.through("direct") == (Connection("entity", "ada"), True)
    # "between" shares Bob with it, and nothing it starts from does.
    assert visits.through("beyond") == (Connection("entity", "bob"), False)
    assert visits.through("apart") is None
    assert visits.through("gone") is None


def test_a_tie_goes_to_the_storys_most_mentioned_name():

    # Both names are shared by the same two stories, so neither brings more.
    visits = walk_of(story("saved", ["alpha", "zeta"]), story("pick", ["zeta", "alpha"])).run({"saved": 1.0}, 0.15)

    assert visits.through("pick") == (Connection("entity", "zeta"), True)


TIED = """
import sys
sys.path.insert(0, sys.argv[1])
from tests.services.news_map.test_walk import story, walk_of
names = [f"name {i}" for i in range(12)]
pages = [f"https://example.org/{i}" for i in range(12)]
for shared in ({"entities": names}, {"evidence": pages}):
    print(walk_of(story("saved", **shared), story("pick", **shared)).run({"saved": 1.0}, 0.15).through("pick")[0].key)
"""


def test_why_a_story_is_there_does_not_change_with_the_process():

    # A set of strings is in another order in every process, unless its seed
    # is fixed: the reason for a story changed when the backend restarted.
    backend = Path(__file__).resolve().parents[3]

    answers = {
        subprocess.run(
            [sys.executable, "-c", TIED, str(backend)], cwd=backend, capture_output=True, text=True, check=True,
            env={**os.environ, "PYTHONHASHSEED": seed},
        ).stdout
        for seed in ("1", "2", "3", "4")
    }

    assert answers == {"name 0\nhttps://example.org/0\n"}
