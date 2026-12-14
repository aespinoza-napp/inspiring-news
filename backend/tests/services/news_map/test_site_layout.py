"""
The universe laid out by the site's own sections (2026-12-14,
src/services/news_map/site_layout.py): what the app shows with MAP_SITE_ONLY.
"""

import json
import math

from src.config.topics import TOPICS
from src.config.wordpress_labels import CATEGORY_TOPICS, SECTION_NAMES
from src.database.neo4j_client import ReadResult
from src.services.news_map import site_layout
from src.services.news_map.graph_source import GraphMapIndex
from src.services.news_map.layout import CLUSTER_RADIUS, frame
from src.services.news_map.site_layout import HUB, HUB_RADIUS, SECTIONS, place_post, section_of_post, site_anchors, site_frame
from tests.services.graph.fake_graph_client import RecordingGraphClient


def topics(*pairs):
    return [{"topic": TOPICS[key].name, "confidence": confidence} for key, confidence in pairs]


def test_every_topic_of_ours_is_in_one_section_and_each_section_opens_with_its_category_s_own():

    listed = [topic for _, keys in SECTIONS for topic in keys]

    assert sorted(listed) == sorted(TOPICS) and len(listed) == len(set(listed))
    for section, keys in SECTIONS:
        assert section in SECTION_NAMES
        name = SECTION_NAMES[section]
        assert CATEGORY_TOPICS.get(name, keys[0]) == keys[0], f"{name} opens with {keys[0]}"


def test_the_frame_is_the_site_s_six_sections_and_the_week_s_good_news_last_in_the_centre():

    found = site_frame()

    assert found["site"] is True
    assert [group["key"] for group in found["groups"]] == [key for key, _ in SECTIONS] + [HUB]
    assert [group["name"] for group in found["groups"]] == [
        "Sociedad", "Ciencia", "Tecnología", "Salud", "Medio ambiente", "Cultura", "Buenas de la semana"]
    assert found["groups"][-1]["hub"] is True and found["groups"][-1]["span"] == 0
    assert not any(group.get("hub") for group in found["groups"][:-1])
    # Equal sectors, the first at the top.
    assert found["groups"][0]["angle"] == round(math.pi / 2, 6)
    assert len({group["span"] for group in found["groups"][:-1]}) == 1
    # One anchor per topic, keyed by it, in its section.
    assert {topic["key"]: topic["group"] for topic in found["topics"]} == {
        topic: section for section, keys in SECTIONS for topic in keys}


def test_a_post_is_in_its_section_at_its_best_topic_the_section_lists():

    # A post of Cultura about community first: community is Sociedad's, so arts places it.
    placed = place_post("a" * 16, "cultura", topics(("community", 0.5), ("arts", 0.4)))
    anchor = site_anchors()["arts"]

    assert placed.anchor == "arts" and placed.placement.group == "cultura"
    assert math.dist((placed.placement.x, placed.placement.y), (anchor.x, anchor.y)) <= CLUSTER_RADIUS
    assert placed.placement.topics == ("community", "arts")

    # None of its topics in its section, or none at all: the section's own.
    for given in (topics(("biology", 0.6)), []):
        other = place_post("b" * 16, "salud", given)
        assert other.anchor == "medicine" and other.placement.group == "salud"

    # The same post, the same place.
    assert place_post("a" * 16, "cultura", topics(("community", 0.5), ("arts", 0.4))) == placed


def test_the_week_s_good_news_sit_in_the_centre_and_a_post_with_no_section_on_the_rim():

    for i in range(40):
        hub = place_post(f"{i:016x}", HUB, topics(("nature", 0.5))).placement
        assert hub.group == HUB and math.hypot(hub.x, hub.y) <= HUB_RADIUS

    lost = place_post("c" * 16, None, topics(("nature", 0.5)))
    assert lost.anchor is None and lost.placement.group is None and lost.placement.approximate == "no_topic"
    assert math.isclose(math.hypot(lost.placement.x, lost.placement.y), site_layout.RIM_RADIUS)


def test_a_post_s_section_is_its_address_s_else_its_first_category_s():

    assert section_of_post("https://inspiringnews.ai/salud/una/", ["CULTURA"]) == "salud"
    assert section_of_post("https://inspiringnews.ai/buenas-de-la-semana/cinco/") == HUB
    # "Sin categoría" in the address: its categories, as the site or labels_of names them.
    assert section_of_post("https://inspiringnews.ai/sin-categoria/x/", ["Sin categoría", "MEDIO AMBIENTE"]) == "medio-ambiente"
    assert section_of_post("https://inspiringnews.ai/sin-categoria/x/", ["Tecnología"]) == "tecnologia"
    assert section_of_post("https://inspiringnews.ai/x/", []) is None


def site_post(slug, section, topic_pairs):
    return {
        "graph_id": f"g-{slug}", "url": f"https://inspiringnews.ai/{section}/{slug}/", "title": f"Una historia sobre {slug}",
        "language": "es", "published_at": "2026-12-01T10:00:00+00:00", "analyzed_at": "2026-12-01T11:00:00",
        "run_id": f"run-{slug}", "source_id": "inspiringnews", "source": "inspiringnews.ai",
        "topics": topics(*topic_pairs), "entities": [], "claims": [],
    }


def test_the_app_showing_only_the_site_lays_it_out_by_the_site_s_sections(tmp_path):

    posts = [site_post("cine", "cultura", [("community", 0.5), ("arts", 0.4)]), site_post("viernes", HUB, [("nature", 0.4)])]
    path = tmp_path / "site.json"
    path.write_text(json.dumps({"site": "inspiringnews.ai", "posts": {
        str(i): {"url": post["url"], "categories": ["BUENAS DE LA SEMANA" if HUB in post["url"] else "CULTURA"]}
        for i, post in enumerate(posts)}}), encoding="utf-8")
    read = ReadResult(["url"], posts, False, [])

    index = GraphMapIndex(RecordingGraphClient([read]), site_path=path, site_only=True)
    document = index.articles_document()
    columns = document["articles"]
    keys = [topic["key"] for topic in document["topics"]]
    by_title = dict(zip(columns["title"], range(len(columns["title"]))))

    assert document["site"] is True and [group["key"] for group in document["groups"]] == [key for key, _ in SECTIONS] + [HUB]
    cine = by_title["Una historia sobre cine"]
    assert document["groups"][columns["g"][cine]]["key"] == "cultura"
    # Its topics, the one whose anchor placed it first.
    assert [keys[t] for t in columns["t"][cine]] == ["arts", "community"]
    assert document["groups"][columns["g"][by_title["Una historia sobre viernes"]]]["key"] == HUB

    # Showing every story, the map is ours, as before.
    every = GraphMapIndex(RecordingGraphClient([read]), site_path=path).articles_document()
    assert "site" not in every and every["groups"] == frame()["groups"]
