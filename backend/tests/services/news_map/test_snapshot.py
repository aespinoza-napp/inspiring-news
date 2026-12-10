"""
The universe's graph as one file (MAP_SOURCE=snapshot,
src/services/news_map/snapshot.py): the deployed universe's search and For
you read it with no Neo4j. What matters is that it is the same map: every
payload, link, search and For you answer is compared with the graph map's
own over the same rows. Against RecordingGraphClient: no database.
"""

import json
from datetime import date

import pytest
from fastapi.testclient import TestClient

import src.api.map_routes as map_routes
from src.config.settings import settings
from src.database.neo4j_client import GraphUnavailable
from src.services.news_map import graph_source, snapshot
from src.services.news_map.for_you import ReaderProfile, rank
from src.services.news_map.graph_source import ARTICLES, GraphMapIndex
from src.services.news_map.search import MapSearch
from src.services.news_map.snapshot import SnapshotGraph, build_snapshot, write_snapshot
from src.services.reader.views import reader_id

from tests.services.graph.fake_graph_client import RecordingGraphClient
from tests.services.news_map.test_graph_source import SOURCE
from tests.services.news_map.site_stories import SITE, files, graph_rows, reads, site_posts  # noqa: F401 - files is a fixture


def the_two(tmp_path, files, site_only=True):
    """The graph map and the snapshot's, over the same rows."""

    site, labels = files
    live = GraphMapIndex(reads(), labels_path=labels, site_path=site, site_only=site_only)

    path = write_snapshot(build_snapshot(reads(), site, labels, site_only=site_only), tmp_path / "out" / "snapshot.json")
    graph = SnapshotGraph(path, tmp_path / "unpacked")
    copy = GraphMapIndex(graph, labels_path=str(graph.labels_path), site_path=graph.site_path, site_only=site_only)

    return live, copy, path


@pytest.mark.parametrize("site_only", [True, False])
def test_the_snapshot_gives_the_same_map_as_the_graph(tmp_path, files, site_only):

    live, copy, _ = the_two(tmp_path, files, site_only)

    document = live.articles_document()
    # Unfiltered: every node, the two of one host and path as one story.
    assert document["count"] == (5 if site_only else 8)
    assert copy.articles_document() == document
    assert copy.entities_document() == live.entities_document()

    for article_id in document["articles"]["id"]:
        assert copy.links(article_id, 30) == live.links(article_id, 30)


def test_the_snapshot_searches_and_ranks_for_you_as_the_graph_does(tmp_path, files):

    live, copy, _ = the_two(tmp_path, files)

    for query in ("UNICEF", "asturias", "lobos", "fundacion", "teatro", "nada que encontrar"):
        assert MapSearch(copy).search(query, "client") == MapSearch(live).search(query, "client")
        assert MapSearch(copy).search(query, "client", semantic=False) == MapSearch(live).search(query, "client", semantic=False)

    some = live.articles()[0]
    profile = ReaderProfile.of(
        [{"kind": "entity", "key": next(iter(some.entities)).key}, {"kind": "group", "key": some.group}],
        [some.id], [], {},
    )
    today = date(2026, 12, 10)

    assert rank(copy.search_context(), profile, 20, today) == rank(live.search_context(), profile, 20, today)


def test_it_keeps_only_what_the_map_shows_and_none_of_the_posts_words(tmp_path, files):

    _, _, path = the_two(tmp_path, files)
    document = json.loads(path.read_text(encoding="utf-8"))

    kept = {item["url"] for item in document["rows"]}

    # Both nodes of the story with a tracking query: the map picks the later.
    assert kept == {
        f"{SITE}/medio-ambiente/lobos/", f"{SITE}/medio-ambiente/lobos/?utm_source=x", f"{SITE}/medio-ambiente/osos/",
        f"{SITE}/medio-ambiente/vacunas/", f"{SITE}/medio-ambiente/escuelas/", f"{SITE}/cultura/teatro/",
    }
    assert document["siteOnly"] is True and document["snapshot"] == snapshot.SNAPSHOT_VERSION

    for post in document["site"]["posts"].values():
        assert "text" not in post and "sources" not in post and post["categories"]


def test_with_the_site_only_and_no_list_there_is_no_snapshot(tmp_path):

    with pytest.raises(graph_source.SiteNotRead):
        build_snapshot(reads(), tmp_path / "none.json", None, site_only=True)


def test_it_reads_the_source_it_is_asked_for_as_the_query_does(tmp_path, files):

    site, labels = files
    path = write_snapshot(build_snapshot(reads(), site, labels), tmp_path / "s.json")
    graph = SnapshotGraph(path, tmp_path / "unpacked")

    assert len(graph.read(ARTICLES, {"source": None}).rows) == len(graph_rows())
    assert {item["source_id"] for item in graph.read(ARTICLES, {"source": "un_news"}).rows} == {"un_news"}
    assert len(graph.read(ARTICLES, {"source": SOURCE}).rows) == 7

    with pytest.raises(ValueError):
        graph.read("MATCH (n) RETURN n")


def test_a_new_snapshot_is_read_with_the_next_refresh_and_a_broken_one_keeps_the_last(tmp_path, files):

    site, labels = files
    path = write_snapshot(build_snapshot(reads(), site, labels, site_only=True), tmp_path / "s.json")
    graph = SnapshotGraph(path, tmp_path / "unpacked")

    clock = Clock()
    index = GraphMapIndex(graph, labels_path=str(graph.labels_path), site_path=graph.site_path, site_only=True, clock=clock)
    assert len(index.articles()) == 5
    before = index.etag("articles")

    smaller = site_posts()
    del smaller["posts"]["2"]
    site.write_text(json.dumps(smaller), encoding="utf-8")
    write_snapshot(build_snapshot(reads(), site, labels, site_only=True), path)

    clock.now += graph_source.REFRESH_SECONDS + 1
    assert len(index.articles()) == 4 and index.etag("articles") != before

    path.write_text("{", encoding="utf-8")
    clock.now += graph_source.REFRESH_SECONDS + 1
    assert len(index.articles()) == 4


def test_no_snapshot_before_the_first_read_is_a_503_that_names_it(tmp_path, monkeypatch):

    from src.main import app

    graph = SnapshotGraph(tmp_path / "missing.json", tmp_path / "unpacked")
    index = GraphMapIndex(graph, site_path=graph.site_path, site_only=True)

    with pytest.raises(GraphUnavailable):
        index.articles()

    monkeypatch.setattr(settings, "MAP_SOURCE", "snapshot")
    monkeypatch.setattr(map_routes, "get_map_index", lambda: index)
    response = TestClient(app).get("/map/articles")

    assert response.status_code == 503 and "MAP_SOURCE=snapshot" in response.json()["detail"]


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


# --- The Cloud Run app (src/map_app.py) ------------------------------------


def test_the_cloud_run_app_serves_the_map_at_both_paths_and_nothing_else(tmp_path, files, monkeypatch):

    import src.map_app as map_app

    _, copy, _ = the_two(tmp_path, files)
    monkeypatch.setattr(map_routes, "get_map_index", lambda: copy)
    monkeypatch.setattr(map_routes, "get_map_search", lambda: MapSearch(copy))
    monkeypatch.setattr(map_app, "get_map_index", lambda: copy)
    client = TestClient(map_app.app)

    found = client.get("/api/map/search", params={"q": "UNICEF"})
    assert found.status_code == 200 and found.json() == client.get("/map/search", params={"q": "UNICEF"}).json()
    assert any(item.get("name") == "UNICEF" for item in found.json()["results"])

    some = copy.articles()[0]
    ranked = client.post("/api/map/for-you", json={"interests": [{"kind": "group", "key": some.group}]})
    assert ranked.status_code == 200 and ranked.json()["items"]

    assert client.get("/healthz").json() == {"status": "ok", "source": settings.MAP_SOURCE, "stories": 5}

    assert client.get("/api/map/articles").json() == client.get("/map/articles").json()

    for closed in ("/account/me", "/api/account/me", "/storage/raw", "/docs", "/openapi.json", "/analyze/jobs",
                   "/graph/schema", "/reader/articles", "/imports/site", "/metrics"):
        assert client.get(closed).status_code == 404, closed
    assert client.post("/account/register", json={"username": "abc", "password": "x" * 12}).status_code == 404


def test_the_command_writes_the_configured_graph_and_refuses_an_empty_map(tmp_path, files, monkeypatch, capsys):

    import src.container as container

    site, labels = files
    monkeypatch.setattr(settings, "SITE_PATH", site)
    monkeypatch.setattr(settings, "MAP_GRAPH_LABELS", labels)
    monkeypatch.setattr(settings, "MAP_SITE_ONLY", True)
    monkeypatch.setattr(container, "get_graph_client", lambda edition="positive": reads())

    out = tmp_path / "snapshot.json"
    assert snapshot.main([str(out)]) == 0
    assert len(json.loads(out.read_text(encoding="utf-8"))["rows"]) == 6
    assert "for the site's 5 posts" in capsys.readouterr().out

    monkeypatch.setattr(container, "get_graph_client", lambda edition="positive": RecordingGraphClient([]))
    assert snapshot.main([str(tmp_path / "empty.json")]) == 1
    assert not (tmp_path / "empty.json").exists()


def test_the_ids_are_the_readers():
    """The rows are matched to the site's posts by host and path, as the map matches them."""

    assert reader_id(f"{SITE}/medio-ambiente/lobos/?utm_source=x") == reader_id(f"{SITE}/medio-ambiente/lobos/")
