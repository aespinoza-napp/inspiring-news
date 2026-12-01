"""The site's labels (src/config/wordpress_labels.py) are the research notebook's."""

import json
from pathlib import Path

from src.config.topics import TOPICS
from src.config.wordpress_labels import CATEGORY_NAMES, CATEGORY_TOPICS, TAG_TOPICS, labels_of, section_of

NOTEBOOK = Path(__file__).resolve().parents[2] / "research" / "wordpress-import" / "data" / "wordpress-labels.json"


def test_they_are_what_the_notebook_gave_every_post():

    posts = json.loads(NOTEBOOK.read_text(encoding="utf-8"))["articles"]
    assert len(posts) == 187

    for url, expected in posts.items():

        found = labels_of(url, expected["categories"], expected["tags"])

        assert {key: found[key] for key in ("section", "categories", "tags", "topics_wordpress")} == \
            {key: expected[key] for key in ("section", "categories", "tags", "topics_wordpress")}, url

        # Where the classifier gave no topic, the story is placed by the site's.
        if expected["topic_from"] == "WordPress":
            assert found["closest_topic"] == expected["closest_topic"], url


def test_every_topic_it_names_is_one_of_ours():

    assert set(TAG_TOPICS.values()) | set(CATEGORY_TOPICS.values()) <= set(TOPICS)
    assert set(CATEGORY_TOPICS) <= set(CATEGORY_NAMES.values())


def test_the_sites_own_spelling_and_what_is_new_to_it():

    found = labels_of("https://inspiringnews.ai/medio-ambiente/a/", ["MEDIO AMBIENTE", "NUEVA"], ["Berlín"])

    assert found["categories"] == ["Medio ambiente", "NUEVA"] and found["topics_wordpress"] == ["nature"]
    assert section_of("https://inspiringnews.ai/nueva/a/") is None and section_of("https://inspiringnews.ai") is None
    assert labels_of("https://inspiringnews.ai/nueva/a/", [], [])["closest_topic"] is None
