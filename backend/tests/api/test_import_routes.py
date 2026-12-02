"""POST/GET /imports/wordpress: thin over the container's WordPressImport."""

import time
from unittest.mock import Mock

from fastapi.testclient import TestClient
from pydantic import SecretStr

from src.api import routes
from src.config.settings import settings
from src.main import app
from src.services.imports.wordpress_import import WordPressImport

from tests.services.imports.test_wordpress import BODY, export, item

client = TestClient(app)


def runner(monkeypatch, tmp_path):

    analysis = Mock()
    analysis.analyze_news.return_value = {"validity": {"isValid": True}, "storage": {}, "factCheck": {}}
    made = WordPressImport(analysis, tmp_path)
    monkeypatch.setattr(routes, "get_wordpress_import", lambda: made)

    return made, analysis


def test_an_export_is_taken_as_the_body_and_followed(monkeypatch, tmp_path):

    made, analysis = runner(monkeypatch, tmp_path)

    response = client.post(
        "/imports/wordpress?statuses=publish,private&limit=1",
        content=export(item(1, "Uno", BODY), item(2, "Dos", BODY + " dos", status="private")),
        headers={"Content-Type": "application/xml"},
    )

    assert response.status_code == 202
    assert response.json()["total"] == 1 and response.json()["statuses"] == ["publish", "private"]

    for _ in range(200):
        if not client.get("/imports/wordpress").json()["running"]:
            break
        time.sleep(0.01)

    state = client.get("/imports/wordpress").json()
    assert state["done"] == 1 and len(state["results"]) == 1
    assert "results" not in client.get("/imports/wordpress?results=false").json()

    snapshot = client.get("/imports/wordpress/snapshot")
    assert snapshot.status_code == 200 and '"wp_id": 1' in snapshot.text


def test_what_is_not_an_export_is_a_422(monkeypatch, tmp_path):

    runner(monkeypatch, tmp_path)

    assert client.post("/imports/wordpress", content=b"").status_code == 422
    assert client.post("/imports/wordpress", content=b"<html/>").status_code == 422
    assert client.post("/imports/wordpress?statuses=published", content=export()).status_code == 422


def test_no_snapshot_before_an_import(monkeypatch, tmp_path):

    runner(monkeypatch, tmp_path)

    assert client.get("/imports/wordpress/snapshot").status_code == 404


def test_imports_are_behind_the_storage_key(monkeypatch, tmp_path):

    runner(monkeypatch, tmp_path)
    monkeypatch.setattr(settings, "STORAGE_API_KEY", SecretStr("secret"))

    assert client.post("/imports/wordpress", content=export()).status_code == 401
    assert client.get("/imports/wordpress").status_code == 401
    assert client.get("/imports/wordpress/snapshot").status_code == 401


# --- /imports/site ----------------------------------------------------------


def site_body(**changes):

    post = {
        "wp_id": 1, "url": "https://inspiringnews.ai/ciencia/uno/", "title": "Uno", "text": "Un texto.", "status": "publish",
        "published_at": "2026-12-01T14:54:54+00:00", "modified_at": None, "language": None, "author": None,
    }

    return {"baseUrl": "https://inspiringnews.ai", "items": 1, "posts": [{**post, **changes}]}


def test_the_sites_posts_are_taken_as_they_are_and_the_options_passed_on(monkeypatch):

    sync = Mock()
    sync.start.return_value = {"running": True, "total": 1}
    sync.state.return_value = {"running": False, "results": []}
    monkeypatch.setattr(routes, "get_site_sync", lambda: sync)

    response = client.post("/imports/site?dry=true&replaceChecked=true", json=site_body())

    assert response.status_code == 202 and response.json()["total"] == 1
    (export,), options = sync.start.call_args
    assert export.base_url == "https://inspiringnews.ai" and export.items == 1
    assert export.posts[0].wp_id == 1 and export.posts[0].images == []
    assert options == {"dry": True, "allow_removals": False, "replace_checked": True}
    assert client.get("/imports/site").json() == {"running": False, "results": []}


def test_why_the_app_was_not_updated_is_its_own_status(monkeypatch):

    from src.database.neo4j_client import GraphUnavailable
    from src.services.imports.site_sync import SiteRefused, TooManyRemovals

    for error, status in ((GraphUnavailable("down"), 503), (SiteRefused("no"), 422), (TooManyRemovals("many"), 409),
                          (RuntimeError("running"), 409)):
        sync = Mock()
        sync.start.side_effect = error
        monkeypatch.setattr(routes, "get_site_sync", lambda: sync)

        response = client.post("/imports/site", json=site_body())

        assert response.status_code == status and str(error) in response.json()["detail"]

    for body in (site_body(text=None), site_body(wp_id="x"), {**site_body(), "posts": []}, {**site_body(), "items": 0}):
        assert client.post("/imports/site", json=body).status_code == 422


def test_updating_the_app_needs_the_key(monkeypatch):

    monkeypatch.setattr(settings, "STORAGE_API_KEY", SecretStr("secret"))

    assert client.post("/imports/site", json=site_body()).status_code == 401
    assert client.get("/imports/site").status_code == 401


# --- /imports/news ----------------------------------------------------------


def test_the_news_step_takes_its_options_and_is_followed(monkeypatch):

    sync = Mock()
    sync.start.return_value = {"running": True, "groups": ["health"]}
    sync.state.return_value = {"running": False, "results": [], "rounds": []}
    monkeypatch.setattr(routes, "get_news_sync", lambda: sync)

    response = client.post("/imports/news", json={"groups": ["health"], "perGroup": 1, "minScore": 7})

    assert response.status_code == 202 and response.json()["groups"] == ["health"]
    (groups,), options = sync.start.call_args
    assert groups == ["health"] and options == {"per_group": 1, "per_source": 3, "min_score": 7.0, "scorer": "llm"}
    assert client.get("/imports/news").json() == {"running": False, "results": [], "rounds": []}

    # No body: every group, the defaults.
    assert client.post("/imports/news").status_code == 202
    (groups,), options = sync.start.call_args
    assert groups is None and options["per_group"] == 2 and options["min_score"] is None


def test_why_the_news_were_not_started_is_its_own_status(monkeypatch):

    from src.database.neo4j_client import GraphUnavailable
    from src.services.imports.news_sync import NewsRefused

    for error, status in ((GraphUnavailable("down"), 503), (NewsRefused("Unknown topic groups: x"), 422), (RuntimeError("running"), 409)):
        sync = Mock()
        sync.start.side_effect = error
        monkeypatch.setattr(routes, "get_news_sync", lambda: sync)

        response = client.post("/imports/news", json={})

        assert response.status_code == status and str(error) in response.json()["detail"]

    for body in ({"perGroup": 0}, {"perGroup": 3}, {"scorer": "claude"}, {"minScore": 11}):
        assert client.post("/imports/news", json=body).status_code == 422


def test_the_news_step_needs_the_key(monkeypatch):

    monkeypatch.setattr(settings, "STORAGE_API_KEY", SecretStr("secret"))

    assert client.post("/imports/news", json={}).status_code == 401
    assert client.get("/imports/news").status_code == 401
