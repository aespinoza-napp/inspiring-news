"""The app in step with what the site publishes (services/imports/site_sync.py)."""

import json
import threading
import time
from dataclasses import replace
from unittest.mock import Mock

import pytest

from src.database.neo4j_client import GraphUnavailable, ReadResult
from src.services.imports.site_sync import (
    MAX_REMOVALS, SiteRefused, SiteSync, TooManyRemovals, fingerprint, read_site_file,
)
from src.services.imports.wordpress import Export, Post

SITE = "https://inspiringnews.ai"
SOURCE = "wordpress:inspiringnews.ai"


def post(wp_id, title=None, section="sociedad", **extra):

    return Post(
        wp_id=wp_id, url=f"{SITE}/{section}/historia-{wp_id}/", title=title or f"Historia {wp_id}",
        text=f"El texto de la historia {wp_id}.", status="publish", published_at="2026-12-01T14:54:54+00:00",
        modified_at="2026-12-01T15:07:47+00:00", language=None, author=None, **extra,
    )


def listing(*posts, items=None):
    return Export(site="inspiringnews.ai", base_url=SITE, language=None, items=items or len(posts), posts=list(posts))


class Graph:
    """The stories the graph holds of the site: url -> whether it is fact-checked."""

    def __init__(self, **checked):
        self.nodes: dict[str, bool] = {}
        self.down = False

    def read(self, query, params=None, timeout=None, max_rows=None):
        if self.down:
            raise GraphUnavailable("Neo4j is down (fake)")
        assert params == {"host": "inspiringnews.ai"}
        return ReadResult(["url"], [{"url": url, "checked": checked, "verdict": "FALSE" if checked else None}
                                    for url, checked in self.nodes.items()], False, [])


def stored(one, when="2026-11-20T10:00:00", **article):
    """The lake's raw record of a post brought in earlier."""

    return {"fetched_at": when, "article": {
        "url": one.url, "title": one.title, "content": one.text, "published_at": "2026-12-01T14:54:54Z",
        "metadata": {"imported_from": SOURCE, "wp_id": one.wp_id}, **article,
    }}


class Made:

    def __init__(self, tmp_path, lake=(), reaches_the_graph=True):

        self.graph = Graph()
        self.lake = Mock()
        self.lake.list.return_value = list(lake)
        self.reaches_the_graph = reaches_the_graph
        self.asked: list = []
        self.failing: set[str] = set()
        self.during = lambda news: None
        self.path = tmp_path / "site" / "site.json"
        self.sync = SiteSync(self, self.graph, self.lake, self.path)

    # The analysis service
    def analyze_news(self, news, on_phase=None, **options):

        self.asked.append((news, options))
        self.during(news)

        if news.url in self.failing:
            raise RuntimeError("inference is down")

        if self.reaches_the_graph:
            self.graph.nodes[news.url] = False
            on_phase("graph_stored", {})
        else:
            on_phase("graph_failed", {"error": "no route to Neo4j"})

        return {"validity": {"isValid": True}, "storage": {"persisted": True}, "factCheck": {}}

    def update(self, *posts, **options):

        answer = self.sync.start(listing(*posts), **options)

        for _ in range(500):
            if not self.sync.state()["running"]:
                break
            time.sleep(0.01)

        return answer

    def brought_in(self):
        return [news.metadata["wp_id"] for news, _ in self.asked]

    def shown(self):
        return {int(wp_id): entry["url"] for wp_id, entry in read_site_file(self.path)["posts"].items()}


def test_a_new_post_is_brought_in_as_an_exports_are_and_then_shown(tmp_path):

    made = Made(tmp_path)
    answer = made.update(post(1, categories=["SOCIEDAD"], tags=["Berlín"]))

    ((news, options),) = made.asked
    assert news.source_id == SOURCE and news.title == "Historia 1"
    # Checked by nobody, never evidence for a later check, and with its names.
    assert options["verify"] is False and options["remember"] is False and options["unchecked_entities"] is True
    assert answer["counts"]["new"] == 1

    entry = read_site_file(made.path)["posts"]["1"]
    assert entry["url"] == post(1).url and entry["categories"] == ["SOCIEDAD"] and entry["tags"] == ["Berlín"]
    assert made.sync.state()["summary"] == {"broughtIn": 1, "failed": 0, "byKind": {"new": 1}, "shown": 1}


def test_run_again_there_is_nothing_to_do_and_only_the_labels_move(tmp_path):

    made = Made(tmp_path)
    made.update(post(1, tags=["Arte"]), post(2))
    first = read_site_file(made.path)["posts"]["1"]["importedAt"]

    answer = made.update(post(1, tags=["Arte", "Cine"]), post(2))

    assert answer["counts"] == {"new": 0, "moved": 0, "changed": 0, "missing": 0, "kept": 0, "same": 2}
    assert made.brought_in() == [1, 2] and answer["total"] == 0
    entry = read_site_file(made.path)["posts"]["1"]
    assert entry["tags"] == ["Arte", "Cine"] and entry["importedAt"] == first


@pytest.mark.parametrize("change, kind", [
    ({"title": "Otro titular"}, "changed"),
    ({"text": "Otro texto."}, "changed"),
    ({"published_at": "2026-12-02T00:00:00+00:00"}, "changed"),
    # What WordPress does to a text, and what it calls a modification.
    ({"title": "“Historia”  1"}, "same"),
    ({"modified_at": "2026-12-31T00:00:00+00:00"}, "same"),
])
def test_what_it_says_decides_not_wordpresss_date(tmp_path, change, kind):

    made = Made(tmp_path)
    made.update(post(1, title='"Historia" 1'))
    after = replace(post(1, title='"Historia" 1'), **change)

    assert made.update(after)["counts"][kind] == 1
    assert made.brought_in() == ([1, 1] if kind == "changed" else [1])


def test_a_post_that_changed_is_shown_as_it_was_until_it_is_in(tmp_path):

    made = Made(tmp_path)
    made.update(post(1))
    made.failing = {post(1).url}

    made.update(replace(post(1), title="Otro titular"))

    assert read_site_file(made.path)["posts"]["1"]["title"] == "Historia 1"

    # It failed, so it is tried again.
    made.failing = set()
    assert made.update(replace(post(1), title="Otro titular"))["counts"]["changed"] == 1
    assert read_site_file(made.path)["posts"]["1"]["title"] == "Otro titular"


def test_a_post_that_moved_is_never_shown_twice(tmp_path):

    made = Made(tmp_path)
    before, after = post(1, section="cultura"), post(1, section="sociedad")
    made.update(before)

    seen = []
    made.during = lambda news: seen.append(made.shown())
    answer = made.update(after)

    # At its old address while the new one is brought in, then only the new.
    assert answer["counts"]["moved"] == 1 and seen == [{1: before.url}]
    assert made.shown() == {1: after.url}
    # Both stories are still in the graph: nothing is deleted.
    assert set(made.graph.nodes) == {before.url, after.url}


def test_a_post_taken_down_leaves_before_anything_is_brought_in_and_is_not_deleted(tmp_path):

    made = Made(tmp_path)
    made.update(post(1), post(2))

    seen = []
    made.during = lambda news: seen.append(made.shown())
    answer = made.update(post(2), post(3))

    assert [gone["url"] for gone in answer["removed"]] == [post(1).url]
    assert seen == [{2: post(2).url}]
    assert set(made.shown()) == {2, 3} and post(1).url in made.graph.nodes


def test_a_post_published_again_comes_back_without_being_brought_in_again(tmp_path):

    made = Made(tmp_path, lake=[stored(post(1))])
    made.update(post(1), post(2))
    made.update(post(2))
    asked = len(made.asked)

    assert made.update(post(1), post(2))["counts"]["same"] == 2
    assert set(made.shown()) == {1, 2} and len(made.asked) == asked


def test_too_many_gone_at_once_changes_nothing_until_it_is_allowed(tmp_path):

    made = Made(tmp_path)
    posts = [post(i) for i in range(1, MAX_REMOVALS + 3)]
    made.update(*posts)
    before = made.path.read_bytes()

    with pytest.raises(TooManyRemovals, match="Nothing was changed"):
        made.sync.start(listing(posts[0], post(99)))

    assert made.path.read_bytes() == before and not made.sync.state()["running"]
    assert 99 not in made.brought_in()

    made.update(posts[0], allow_removals=True)
    assert set(made.shown()) == {1}


def test_what_the_export_brought_in_is_read_from_the_lake(tmp_path):

    same, retitled, moved = post(1), post(2), post(3, section="cultura")
    made = Made(tmp_path, lake=[
        # The newest of a post's records counts, whatever order they come in.
        stored(same), stored(same, when="2026-11-03T10:00:00", title="Un titular viejo"),
        stored(retitled, title="Un titular viejo"), stored(moved),
        # Another site's, and a page that was fetched, are not the import's.
        {"fetched_at": "2026-12-01", "article": {"url": post(4).url, "metadata": {}}},
        {"fetched_at": "2026-12-01", "article": {"url": post(4).url, "metadata": {"imported_from": "wordpress:x.org", "wp_id": 4}}},
    ])
    made.graph.nodes = {one.url: False for one in (same, retitled, moved)}

    answer = made.update(same, retitled, post(3, section="sociedad"), post(4))

    assert {found["wpId"]: found["kind"] for found in answer["posts"]} == {2: "changed", 3: "moved", 4: "new"}
    # What is new first.
    assert made.brought_in() == [4, 3, 2]


def test_a_story_the_graph_lost_is_brought_in_again_and_not_shown_meanwhile(tmp_path):

    made = Made(tmp_path)
    made.update(post(1))
    made.graph.nodes.clear()

    seen = []
    made.during = lambda news: seen.append(made.shown())

    assert made.update(post(1))["counts"]["missing"] == 1
    assert seen == [{}] and set(made.shown()) == {1}


def test_a_post_the_graph_did_not_take_is_a_failure_and_is_tried_again(tmp_path):

    # The graph's write never fails an analysis: without this it would be
    # "brought in" and never in the app.
    made = Made(tmp_path, reaches_the_graph=False)
    made.update(post(1))

    state = made.sync.state()
    assert state["summary"]["failed"] == 1 and "no route to Neo4j" in state["results"][0]["error"]
    assert made.shown() == {}

    made.reaches_the_graph = True
    assert made.update(post(1))["counts"]["new"] == 1
    assert set(made.shown()) == {1}


def test_one_failure_does_not_stop_the_rest(tmp_path):

    made = Made(tmp_path)
    made.failing = {post(1).url}
    made.update(post(1), post(2))

    assert set(made.shown()) == {2}
    assert made.sync.state()["summary"]["failed"] == 1


def test_a_fact_checked_story_keeps_its_verdict_unless_asked(tmp_path):

    made = Made(tmp_path)
    made.graph.nodes = {post(1).url: True}

    answer = made.update(post(1))
    assert answer["counts"]["kept"] == 1 and made.asked == []
    # Shown, as it is.
    assert set(made.shown()) == {1}

    # Even edited since: its verdict is not replaced with none by itself.
    assert made.update(replace(post(1), title="Otro"))["counts"]["kept"] == 1
    assert made.asked == []

    # Asked for, although its words are the same as the last time.
    assert made.update(replace(post(1), title="Otro"), replace_checked=True)["counts"]["changed"] == 1
    assert made.brought_in() == [1] and made.graph.nodes[post(1).url] is False


def test_a_dry_run_changes_nothing(tmp_path):

    made = Made(tmp_path)

    answer = made.sync.start(listing(post(1), items=2), dry=True)

    assert answer["dry"] and answer["counts"]["new"] == 1 and answer["withoutText"] == 1
    assert made.asked == [] and not made.path.exists() and not made.sync.state()["running"]


def test_one_at_a_time(tmp_path):

    made = Made(tmp_path)
    release = threading.Event()
    made.during = lambda news: release.wait(5)

    made.sync.start(listing(post(1)))

    with pytest.raises(RuntimeError, match="already being updated"):
        made.sync.start(listing(post(1)))

    release.set()


def test_with_neo4j_down_nothing_starts_and_it_can_be_run_again(tmp_path):

    made = Made(tmp_path)
    made.graph.down = True

    with pytest.raises(GraphUnavailable):
        made.sync.start(listing(post(1)))

    assert not made.sync.state()["running"] and not made.path.exists()

    made.graph.down = False
    assert made.update(post(1))["counts"]["new"] == 1


@pytest.mark.parametrize("posts", [
    [],
    [post(1), post(1)],
    [replace(post(1), status="private")],
    [replace(post(1), url="https://elsewhere.org/a/")],
    [replace(post(1), url="javascript://inspiringnews.ai/a")],
])
def test_a_list_it_cannot_use_is_refused(tmp_path, posts):

    with pytest.raises(SiteRefused):
        Made(tmp_path).sync.start(listing(*posts, items=1))


def test_another_sites_list_does_not_replace_this_ones(tmp_path):

    made = Made(tmp_path)
    made.update(post(1))
    other = Export(site="x.org", base_url="https://x.org", language=None, items=1, posts=[replace(post(1), url="https://x.org/a/")])

    with pytest.raises(SiteRefused, match="inspiringnews.ai"):
        made.sync.start(other, allow_removals=True)


def test_a_list_file_that_is_not_one_is_never_read_as_empty(tmp_path):

    path = tmp_path / "site.json"
    assert read_site_file(path) is None

    for broken in ("", "[]", "{}", '{"posts": []}', '{"posts": {"1": {"title": "no url"}}}'):
        path.write_text(broken, encoding="utf-8")
        with pytest.raises(ValueError):
            read_site_file(path)

    path.write_text(json.dumps({"posts": {}}), encoding="utf-8")
    assert read_site_file(path) == {"posts": {}}


def test_a_post_says_the_same_whatever_the_dates_precision():

    assert fingerprint("A", "b", "2026-12-01T14:54:54+00:00") == fingerprint("A", "b", "2026-12-01T14:54:54Z")
    assert fingerprint("A", "b", None) != fingerprint("A b", "", None)


def test_the_list_keeps_each_posts_text_and_sources_for_the_app(tmp_path):

    made = Made(tmp_path)
    made.update(post(1, source_list=[{"text": "Euronews ES", "url": "https://es.euronews.com/x"}]))

    entry = read_site_file(made.path)["posts"]["1"]
    assert entry["text"] == "El texto de la historia 1." and entry["sources"] == [{"text": "Euronews ES", "url": "https://es.euronews.com/x"}]


def test_a_changed_post_keeps_its_old_text_until_the_new_one_is_in(tmp_path):

    made = Made(tmp_path)
    made.update(post(1))
    made.reaches_the_graph = False

    made.update(replace(post(1), text="Otro texto."))

    # Not in the graph, so the app still shows the old story, with its old words.
    assert read_site_file(made.path)["posts"]["1"]["text"] == "El texto de la historia 1."
