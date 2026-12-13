"""
The newsroom's own story, enriched after it is published
(services/publishing/enrichment.py, AnalysisService.analyze_news with
published_story=True, the graph's WRITTEN_FROM).
"""

import re
from unittest.mock import Mock

import pytest

from src.models.fact_checker.fact_check_report import FactCheckReport
from src.models.writer.draft import DraftContent
from src.repositories.datalake_repository import DataLakeRepository
from src.repositories.lake_backend import JsonFileLakeBackend
from src.services.analysis_service import AnalysisService
from src.services.graph.graph_writer import GraphWriter, LINK_WRITTEN_FROM, WITHDRAW_STORY
from src.services.graph.schema import RELATIONSHIPS
from src.services.publishing.enrichment import (
    EXTRACTOR, NO_SITE_URL, SOURCE_ID, StoryEnrichment, story_text, to_news, written_from,
)
from src.services.publishing.story import PublishedStory
from src.services.publishing.web import WebPublisher

from tests.factories import create_article, create_claim, create_draft
from tests.services.graph.fake_graph_client import RecordingGraphClient
from tests.services.test_analysis_service import FakeAdmission, admitted

SITE = "https://news.example.org"

PUBLISHED_AT = "2026-12-10T09:00:00+00:00"


def story(**kwargs) -> PublishedStory:

    return PublishedStory.of(create_draft(**kwargs), PUBLISHED_AT)


def service(admission=None, graph=None, lake=None):

    enrichment = Mock()
    enrichment.process.side_effect = lambda news, thresholds=None, article_entities=True: create_article(
        url=news.url, source_id=news.source_id, title=news.title or "", body=news.content,
        claims=[create_claim(), create_claim()], entities={},
    )
    enrichment.entities_of.return_value = {"person": ["Ana Pérez"], "location": ["Bahía de Cádiz"]}

    return AnalysisService(
        fact_checker=Mock(),
        extractor=Mock(),
        enrichment_pipeline=enrichment,
        admission=admission or FakeAdmission(admitted()),
        graph=graph,
        lake=lake,
    )


def now(work):
    """`spawn` for tests: the background work, at once."""

    work()


# ----------------------------------------------------------------------
# The story as the pipeline takes it
# ----------------------------------------------------------------------


def test_the_text_is_what_the_reader_reads_without_markers_or_markdown():

    published = story(content=DraftContent(
        title="Seagrass meadows return",
        subtitle="Ten years of **replanting**",
        body="## What happened\n\nThe meadow has doubled since 2015 [1], and fish rose with it [2].",
    ))

    text = story_text(published)

    assert "[1]" not in text and "[2]" not in text
    assert "##" not in text and "**" not in text
    assert text.startswith("Ten years of replanting")
    assert "The meadow has doubled since 2015, and fish rose with it." in text


def test_the_news_carries_its_address_and_where_it_came_from():

    published = story()
    news = to_news(published, f"{SITE}/reader/stories/{published.id}")

    assert news.source_id == SOURCE_ID
    assert news.url == f"{SITE}/reader/stories/{published.id}"
    assert news.title == published.content.title
    assert news.language == "en"
    assert news.published_at is not None

    assert news.metadata["published_story"] == published.id
    assert news.metadata["source_article_id"] == published.source_article_id
    # [1], the analysed article: its URL is its node in the graph.
    assert news.metadata["written_from"] == "https://example.org/seagrass" == written_from(published)
    assert [source["url"] for source in news.metadata["sources"]] == [source.url for source in published.sources]


# ----------------------------------------------------------------------
# Through the pipeline
# ----------------------------------------------------------------------


def test_a_published_story_is_enriched_with_its_names_but_never_admitted_checked_or_remembered():

    admission = FakeAdmission(admitted())
    graph = Mock()
    made = service(admission, graph)
    published = story()
    phases = []

    result = made.analyze_news(
        to_news(published, f"{SITE}/reader/stories/{published.id}"),
        on_phase=lambda phase, data: phases.append((phase, data)),
        extractor=EXTRACTOR,
        published_story=True,
        written_from="https://example.org/seagrass",
    )

    # Chosen, checked twice and approved already: nothing to admit or check.
    assert admission.log == []
    made.fact_checker.run.assert_not_called()
    made.extractor.extract.assert_not_called()

    # Never in the corpus: it would be evidence for the articles it cites.
    assert admission.remembered == []

    # Its names, as a checked article's.
    assert ("article_entities", {"reason": "published"}) in phases
    assert result["entities"] == {"person": ["Ana Pérez"], "location": ["Bahía de Cádiz"]}

    report = graph.write_analysis.call_args.args[1]
    assert report.fact_check_skipped == "published"
    assert report.written_from == "https://example.org/seagrass"

    # Never on the reader as an analysed article: it is served as a story.
    assert not DataLakeRepository._is_publishable(report)
    assert DataLakeRepository._rejection_reasons(report) == ["published_story"]


def test_the_story_goes_into_the_lake_and_says_so_in_the_manifest(tmp_path):

    lake = DataLakeRepository(backend=JsonFileLakeBackend(tmp_path / "lake"))
    enrichment = StoryEnrichment(service(lake=lake), WebPublisher(tmp_path / "published"), site_url=SITE, spawn=now)
    published = story()

    outcome = enrichment.enrich(published)

    assert outcome["stored"] is True and outcome["runId"]
    assert outcome["url"] == f"{SITE}/reader/stories/{published.id}"
    assert outcome["entities"] == 2 and outcome["claims"] == 2
    assert outcome["graph"] == "off"
    assert enrichment.enriched() == {outcome["url"]}


def test_without_the_sites_address_nothing_is_recorded_and_the_reason_is_said(tmp_path, monkeypatch):

    from src.config.settings import settings

    monkeypatch.setattr(settings, "PUBLIC_SITE_URL", None)

    made = service()
    web = WebPublisher(tmp_path / "published")
    draft = create_draft(status="approved")
    web.publish(draft)
    enrichment = StoryEnrichment(made, web, spawn=now)

    assert enrichment.start(draft.id) is False
    assert enrichment.enrich(web.snapshot(draft.id))["skipped"] == NO_SITE_URL
    made.enrichment_pipeline.process.assert_not_called()

    status = enrichment.status()
    assert status["enabled"] is False and status["reason"] == NO_SITE_URL

    with pytest.raises(ValueError):
        enrichment.backfill()


def test_a_failure_is_an_outcome_never_an_exception(tmp_path):

    made = service()
    made.enrichment_pipeline.process.side_effect = RuntimeError("inference is down")
    enrichment = StoryEnrichment(made, WebPublisher(tmp_path / "published"), site_url=SITE, spawn=now)

    outcome = enrichment.enrich(story())

    assert outcome["error"] == "inference is down"
    assert enrichment.status()["recent"][0] is outcome


def test_the_backfill_takes_only_the_stories_the_lake_does_not_have(tmp_path):

    lake = DataLakeRepository(backend=JsonFileLakeBackend(tmp_path / "lake"))
    web = WebPublisher(tmp_path / "published")
    first, second = create_draft(status="approved"), create_draft(status="approved")
    web.publish(first)
    web.publish(second)
    enrichment = StoryEnrichment(service(lake=lake), web, site_url=SITE, spawn=now)

    enrichment.enrich(web.snapshot(first.id))

    assert enrichment.backfill() == [second.id]
    assert enrichment.backfill() == []
    assert sorted(enrichment.backfill(again=True)) == sorted([first.id, second.id])

    status = enrichment.status()
    assert status["pending"] == 0 and status["running"] is False
    assert all(item["enriched"] for item in status["stories"])


# ----------------------------------------------------------------------
# The graph
# ----------------------------------------------------------------------


def test_the_graph_tells_the_story_apart_and_links_it_to_its_source():

    writer = GraphWriter(RecordingGraphClient())
    report = AnalysisService._unchecked(create_article(source_id=SOURCE_ID), "published")
    report.written_from = "https://example.org/seagrass"

    statements = writer.analysis_statements(create_article(url=f"{SITE}/reader/stories/0123456789abcdef"), report)

    props = statements[0][1]["props"]
    assert props["kind"] == "story" and props["withdrawn_at"] is None
    assert props["fact_checked"] is False and props["overall_verdict"] is None

    (link,) = [params for query, params in statements if query == LINK_WRITTEN_FROM]
    assert link == {"url": f"{SITE}/reader/stories/0123456789abcdef", "source": "https://example.org/seagrass"}


def test_any_other_article_has_no_kind_and_no_link():

    writer = GraphWriter(RecordingGraphClient())
    report = FactCheckReport(article_id="a", validation_passed=True, written_from="https://example.org/x")

    statements = writer.analysis_statements(create_article(), report)

    assert "kind" not in statements[0][1]["props"]
    assert LINK_WRITTEN_FROM not in [query for query, _ in statements]


def test_written_from_is_declared_in_the_schema():

    (declared,) = [rel for rel in RELATIONSHIPS if rel["type"] == "WRITTEN_FROM"]

    assert declared["from"] == "Article" and declared["to"] == "Article"
    assert set(re.findall(r"\[\w*:(\w+)", LINK_WRITTEN_FROM)) == {"WRITTEN_FROM"}


def test_taking_a_story_down_marks_its_node_in_its_editions_graph(tmp_path):

    client = RecordingGraphClient()
    made = service(graph=GraphWriter(client))
    made.devastating_graph = None
    enrichment = StoryEnrichment(made, WebPublisher(tmp_path / "published"), site_url=SITE, spawn=now)

    assert enrichment.withdraw("0123456789abcdef", "positive") is True
    # The Devastating edition here has no graph: nothing to mark.
    assert enrichment.withdraw("0123456789abcdef", "devastating") is False

    (withdrawal,) = [statement for batch in client.writes for statement in batch if statement[0] == WITHDRAW_STORY]
    assert withdrawal[1]["url"] == f"{SITE}/reader/stories/0123456789abcdef"
    assert withdrawal[1]["at"]
