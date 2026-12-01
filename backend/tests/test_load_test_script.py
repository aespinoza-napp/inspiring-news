"""
scripts/load_test_analyze.py: what it counts as a success, and the key it
sends. The network is replaced by the reply it would have got.

Until 2026-12-01 it sent no key, so a production stack refused every
request; it counted an article that failed inside a 200 as a success, and
claims never selected as checked.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from unittest.mock import Mock

import httpx
import pytest

from src.models.fact_checker.fact_check_report import FactCheckReport
from src.services.analysis_service import AnalysisService

from tests.factories import create_article
from tests.services.test_analysis_service import FakeCache, make_news

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "load_test_analyze.py"

_spec = importlib.util.spec_from_file_location("load_test_analyze", SCRIPT)
load_test = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = load_test
_spec.loader.exec_module(load_test)

URL = "https://example.org/a"


def analysed(**validity) -> dict:
    """An article's result, by the names the script reads."""

    return {
        "claims": [
            {"llmUnreachable": False}, {"llmUnreachable": True},
            # Extracted and never selected: in the list, not checked.
            {"llmUnreachable": False}, {"llmUnreachable": False},
        ],
        "factCheck": {"claimsChecked": 2},
        "validity": {"isValid": True, **validity},
    }


@pytest.fixture
def ask(monkeypatch):
    """`ask(status, body)` -> (the script's result, the request it made)."""

    def run(status: int, body, api_key: str | None = None):

        made = {}

        def post(url, **kwargs):
            made.update(kwargs, url=url)
            return httpx.Response(status, json=body)

        monkeypatch.setattr(load_test.httpx, "post", post)

        return load_test._one_request("http://backend", URL, True, 5.0, api_key), made

    return run


def test_the_key_is_sent_when_there_is_one(ask):

    _, made = ask(200, {"results": [analysed()]}, api_key="s3cret")
    assert made["headers"] == {"X-API-Key": "s3cret"}

    _, made = ask(200, {"results": [analysed()]})
    assert made["headers"] == {}


def test_a_refused_request_is_a_failure(ask):

    result, _ = ask(401, {"detail": "Missing or invalid API key."})

    assert not result.ok and result.status == 401


def test_only_selected_claims_count_as_checked(ask):

    result, _ = ask(200, {"results": [analysed()]})

    assert result.ok and result.admitted
    assert (result.claims_checked, result.llm_unreachable_claims) == (2, 1)


def test_an_article_that_failed_inside_a_200_is_a_failure(ask):

    result, _ = ask(200, {"results": [{"url": URL, "error": "Failed to fetch article: 403"}]})

    assert not result.ok
    assert result.error == "Failed to fetch article: 403"


def test_an_article_turned_away_is_counted_apart(ask):

    result, _ = ask(200, {"results": [analysed(isValid=False)]})

    assert result.ok and not result.admitted
    assert result.claims_checked == 0

    summary = load_test.Summary()
    summary.add(result)

    assert "turned away:         1" in summary.report()


@pytest.mark.parametrize("body", [{}, {"results": []}, {"results": [{"title": "no verdict here"}]}, {"results": None}])
def test_a_reply_of_another_shape_is_a_failure_not_a_crash(ask, body):

    result, _ = ask(200, body)

    assert not result.ok and result.error.startswith("unexpected body")


def test_the_service_still_answers_by_the_names_the_script_reads(ask):
    """The real AnalysisService's result, so a renamed field fails here."""

    article = create_article()

    extractor = Mock()
    extractor.extract.return_value = make_news(id=article.id)

    enrichment = Mock()
    enrichment.process.return_value = article
    enrichment.entities_of.return_value = article.entities

    fact_checker = Mock()
    fact_checker.run.return_value = FactCheckReport(
        article_id=article.id, validation_passed=True, claims_selected=3,
    )

    service = AnalysisService(
        fact_checker=fact_checker, extractor=extractor, enrichment_pipeline=enrichment,
        cache=FakeCache(), lake=None,
    )

    result, _ = ask(200, {"results": [service.analyze(URL)]})

    assert result.ok and result.admitted, result.error
    assert result.claims_checked == 3
