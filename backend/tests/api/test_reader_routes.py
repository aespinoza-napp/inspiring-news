import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

import src.api.routes as routes
from src.config.settings import settings
from src.main import app
from src.services.reader.index import ReaderIndex
from src.services.reader.views import reader_id

from tests.services.reader.reader_lake import make_lake, publish

client = TestClient(app)


def use_index(monkeypatch, tmp_path) -> ReaderIndex:
    """A reader over a throwaway lake, so nothing reads the real one."""

    index = ReaderIndex(make_lake(tmp_path))
    monkeypatch.setattr(routes, "get_reader_index", lambda: index)
    return index


def test_the_feed_lists_published_articles_with_the_lake_counts(monkeypatch, tmp_path):

    index = use_index(monkeypatch, tmp_path)
    publish(index.lake, "https://a.example/one-published-story-here", topic="Climate")

    response = client.get("/reader/articles", params={"topic": "climate", "limit": 5})

    assert response.status_code == 200

    body = response.json()
    assert body["total"] == 1
    assert body["limit"] == 5
    assert body["lake"] == {"analysed": 1, "publishable": 1}


def test_an_article_is_found_by_the_id_its_card_carries(monkeypatch, tmp_path):

    index = use_index(monkeypatch, tmp_path)
    publish(index.lake)

    article_id = client.get("/reader/articles").json()["items"][0]["id"]

    response = client.get(f"/reader/articles/{article_id}")

    assert response.status_code == 200
    assert response.json()["claims"][0]["outcome"] == "judged"


def test_an_unknown_article_is_404_and_a_malformed_id_never_reaches_the_lake(monkeypatch, tmp_path):

    use_index(monkeypatch, tmp_path)

    assert client.get(f"/reader/articles/{'0' * 16}").status_code == 404
    assert client.get("/reader/articles/..%2F..%2Fsecrets").status_code in (404, 422)
    assert client.get("/reader/articles/NOT-A-HEX-ID-123").status_code == 422


def test_a_page_is_capped(monkeypatch, tmp_path):

    use_index(monkeypatch, tmp_path)

    assert client.get("/reader/articles", params={"limit": 51}).status_code == 422
    assert client.get("/reader/articles", params={"offset": -1}).status_code == 422


def test_the_reader_is_open_even_when_the_storage_key_is_set(monkeypatch, tmp_path):
    """
    On purpose: it shows what the public reader page shows anyone. A key
    the frontend attaches for every visitor would protect nothing.
    """

    use_index(monkeypatch, tmp_path)
    monkeypatch.setattr(settings, "STORAGE_API_KEY", SecretStr("secret"))

    assert client.get("/reader/articles").status_code == 200


# ----------------------------------------------------------------------
# The editions (docs/decisions/editions.md, "The public reader"): decided
# on 2026-12-02. Until the day after, a Devastating article - which nobody
# fact-checks - was on the feed of whoever did not name an edition, and so
# in the RSS feed and the sitemap.
# ----------------------------------------------------------------------

KEY = "s3cret"

GOOD = "https://a.example/a-wetland-comes-back-to-life"
BAD = "https://b.example/an-attack-on-a-train-station"


@pytest.fixture
def both_editions(monkeypatch, tmp_path):
    """One published article of each edition, behind a key. Returns their reader ids."""

    index = use_index(monkeypatch, tmp_path)
    publish(index.lake, GOOD, topic="Environment")
    publish(index.lake, BAD, topic="War & Armed Conflict")

    monkeypatch.setattr(settings, "STORAGE_API_KEY", SecretStr(KEY))

    return {"positive": reader_id(GOOD), "devastating": reader_id(BAD)}


def test_the_public_feed_is_the_positive_editions_unless_an_operator_asks(both_editions):

    def ids(**kwargs):
        return [item["id"] for item in client.get("/reader/articles", **kwargs).json()["items"]]

    assert ids() == [both_editions["positive"]]
    assert ids(params={"edition": "positive"}) == [both_editions["positive"]]

    # The key alone is not the question: the frontend sends it for every
    # visitor of the public page.
    assert ids(headers={"X-API-Key": KEY}) == [both_editions["positive"]]

    body = client.get("/reader/articles").json()
    assert body["topics"] == [{"topic": "Environment", "count": 1}]
    assert body["lake"]["publishable"] == 1

    assert ids(params={"edition": "devastating"}, headers={"X-API-Key": KEY}) == [both_editions["devastating"]]


@pytest.mark.parametrize("headers", [{}, {"X-API-Key": ""}, {"X-API-Key": "guess"}])
def test_the_devastating_edition_takes_the_key(both_editions, headers):

    asked = {"params": {"edition": "devastating"}, "headers": headers}

    assert client.get("/reader/articles", **asked).status_code == 401
    assert client.get(f"/reader/articles/{both_editions['devastating']}", **asked).status_code == 401
    assert client.get("/reader/stories", **asked).status_code == 401
    assert client.get("/reader/stories/0123456789abcdef", **asked).status_code == 401


def test_an_article_of_the_other_edition_is_not_there_by_its_id(both_editions):

    good, bad = both_editions["positive"], both_editions["devastating"]
    operator = {"params": {"edition": "devastating"}, "headers": {"X-API-Key": KEY}}

    assert client.get(f"/reader/articles/{good}").status_code == 200
    assert client.get(f"/reader/articles/{bad}").status_code == 404
    assert client.get(f"/reader/articles/{bad}", headers={"X-API-Key": KEY}).status_code == 404

    assert client.get(f"/reader/articles/{bad}", **operator).json()["id"] == bad
    assert client.get(f"/reader/articles/{good}", **operator).status_code == 404


def test_an_edition_that_does_not_exist_is_refused(both_editions):

    assert client.get("/reader/articles", params={"edition": "cheerful"}).status_code == 422
