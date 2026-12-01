"""`experiments for-you` (src/evaluation/for_you_experiment.py): its rule, on made-up posts."""

import json
import math

import pytest

from src.evaluation import for_you_experiment as experiment
from src.services.news_map.index import Entity, MapArticle
from src.services.news_map.layout import anchors
from src.services.reader.views import reader_id


def article(i, topic="space", entities=(), confidence=0.5):
    a = anchors()[topic]
    return MapArticle(
        id=f"{i:016x}", record_id=f"r{i}", title=f"Story {i}", language="es", day="2026-09-01", source="inspiringnews.ai",
        verdict=None, group=a.group, topics=((topic, confidence),),
        entities=tuple(Entity(key=e, name=e, type="person") for e in entities), claims={}, evidence=frozenset(),
        x=a.x, y=a.y, approximate=None, sort_at=float(i), vector=None,
    )


def test_the_measures_by_hand():

    assert experiment.ndcg(["a", "x", "b"], {"a", "b"}) == pytest.approx((1 + 1 / math.log2(4)) / (1 + 1 / math.log2(3)))
    assert experiment.ndcg(["x"], {"a"}) == 0
    assert experiment.ndcg(["x"], set()) == 0
    assert experiment.precision(["a", "x", "b"], {"a", "b"}) == pytest.approx(0.2)


def test_a_bound_just_below_zero_is_not_rounded_up_to_it():

    # The rule asks whether the whole interval is below 0.
    assert experiment.interval([-0.00004] * 5)[2] < 0


def test_the_setting_is_the_best_and_the_simplest_within_the_tie():

    means = {setting: 0.2 for setting in experiment.SETTINGS}

    assert experiment.choose(means) == (0.15, False)
    assert experiment.choose({**means, (0.5, True): 0.3}) == (0.5, True)
    assert experiment.choose({**means, (0.5, False): 0.296, (0.15, True): 0.3}) == (0.5, False)


def test_a_tag_counts_when_2_to_15_posts_carry_it_and_it_is_not_housekeeping():

    posts = {str(i): {"tags": {"Every"} | ({"Few"} if i < 2 else set()) | ({"One"} if i == 0 else set()) | ({"Noticias"} if i < 3 else set())}
             for i in range(16)}

    assert experiment.telling_tags(posts) == {"Few"}


def test_the_topics_worked_out_from_the_tags_are_taken_out():

    kept, removed = experiment.without_wordpress_topics([article(1), article(2, confidence=0.0)])

    assert kept.topics == (("space", 0.5),) and removed.topics == ()


def test_only_published_posts_are_read(tmp_path):

    path = tmp_path / "snapshot.jsonl"
    rows = [
        {"url": "https://x.org/a", "title": "A", "status": "publish", "tags": ["Luna"], "categories": ["CIENCIA"]},
        {"url": "https://x.org/b", "title": "B", "status": "draft", "tags": ["Luna"], "categories": []},
    ]
    path.write_text("\n".join(json.dumps(row) for row in rows), encoding="utf-8")

    assert experiment.read_posts(path) == {reader_id("https://x.org/a"): {"title": "A", "tags": {"Luna"}, "sections": {"CIENCIA"}}}


def test_every_topics_group_has_a_section():

    assert set(experiment.GROUP_OF.values()) == set(experiment.SECTIONS)
    assert set(experiment.TOPICS) == set(experiment.GROUP_OF)


def test_the_whole_experiment_on_posts_whose_names_follow_their_tags():

    # Four tags of four posts, each tag's posts naming the same person, and
    # the newest posts are never the related ones' own.
    articles = [article(i, entities=[f"person {i % 4}"]) for i in range(16)]
    posts = {a.id: {"title": a.title, "tags": {f"tag {i % 4}"}, "sections": {"CIENCIA"}} for i, a in enumerate(articles)}

    result = experiment.for_you_experiment(articles, posts)
    odd = result["saved"]["odd"]

    assert result["saved"]["queries"] == {"even": 8, "odd": 8}
    assert odd["walk"][0] == pytest.approx(1.0) and odd["today"][0] < 1.0
    assert odd["walkMinusToday"][1] > 0
    assert result["followed"]["readers"] == len(experiment.TOPICS)
    assert result["decision"]["walked"] == ["topic", "entity", "nearness"]

    report = experiment.for_you_report(result)
    assert "Parts that walk: topic, entity, nearness." in report
