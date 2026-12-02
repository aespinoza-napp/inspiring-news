"""scripts/update_news.py: the news the pipeline proposes, into the database. No network, no Docker."""

import sys
from pathlib import Path

import pytest

from src.config.topics import TOPIC_GROUPS
from src.services.selection.ai_selector import AI_PICKS_PER_TOPIC

ROOT = Path(__file__).resolve().parents[2]

if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

import update_app  # noqa: E402
import update_news  # noqa: E402

from tests.test_update_app_script import news_state  # noqa: E402


def test_its_groups_and_its_most_a_group_are_the_backends():

    assert update_news.GROUPS == tuple(TOPIC_GROUPS)
    assert update_news.DEFAULT_PER_GROUP == AI_PICKS_PER_TOPIC


@pytest.fixture
def backend(monkeypatch):
    """The backend as update_app.call reaches it, every service up."""

    asked = []

    def call(base, method, path, body=None, timeout=0):
        asked.append((method, path, body))
        if path == "/imports/news":
            return (202, {"running": True}) if method == "POST" else (200, news_state())
        return 200, {"checks": {"neo4j": {"ok": True}, "inference": {"ok": True}}}

    monkeypatch.setattr(update_app, "call", call)
    monkeypatch.setattr(update_app, "pause", lambda seconds: None)

    return asked


def test_alone_it_starts_what_it_needs_and_brings_the_news_in(backend, capsys):

    assert update_news.main(["--groups", "health", "--per-group", "1"]) == 0

    assert backend == [
        ("GET", "/healthz", None), ("POST", "/imports/news", {"groups": ["health"], "perGroup": 1}), ("GET", "/imports/news", None),
    ]
    said = capsys.readouterr().out
    assert "1 brought in, 1 already in the database, 0 failed" in said and "culture: nothing new in its sources." in said
    assert "Done: the news are in the database." in said


def test_a_dry_run_asks_the_backend_nothing(backend, capsys):

    assert update_news.main(["--dry-run"]) == 0
    assert backend == [] and "Nothing was changed" in capsys.readouterr().out


def test_a_refusal_is_said(backend, monkeypatch, capsys):

    monkeypatch.setattr(update_app, "call", lambda *a, **k: (409, {"detail": "The news are already being brought in."}))
    monkeypatch.setattr(update_app, "start_services", lambda base: None)

    assert update_news.main([]) == 1
    assert "already being brought in" in capsys.readouterr().err


def test_a_backend_that_stops_answering_is_not_a_success(monkeypatch):

    answers = iter([(202, {"running": True})])
    monkeypatch.setattr(update_app, "pause", lambda seconds: None)

    with pytest.raises(update_app.Stop, match="Lost the backend"):
        update_news.bring_in("http://x", {"groups": ["health"], "perGroup": 1},
                             lambda *a, **k: next(answers, (0, None)), lambda s: None, update_app.Stop)
