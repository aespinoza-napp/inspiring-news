import pytest
from datetime import datetime
from unittest.mock import Mock

from src.models.core.news import News
from src.models.fact_checker.fact_check import FactCheck, Verdict
from src.models.fact_checker.fact_check_report import FactCheckReport
from src.models.fact_checker.pipeline_stage import PipelineStage
from src.services.admission.admission_filter import AdmissionFilter, AdmissionResult
from src.services.analysis_service import AnalysisService

from tests.factories import create_article, create_claim


def make_news(**kwargs) -> News:

    defaults = dict(
        source_id="web",
        url="https://example.com/a",
        title="A title",
        published_at=datetime(2024, 1, 1),
        content="Some article content.",
    )

    defaults.update(kwargs)

    return News(**defaults)


class FakeCache:
    """
    Keys on URL plus any non-default thresholds, mirroring the real
    AnalysisCache - a fake that ignored thresholds would hide a run
    being served another run's answer.
    """

    def __init__(self):
        self.store = {}

    @staticmethod
    def _key(url, thresholds):
        overridden = thresholds.overridden_from_defaults() if thresholds else {}
        return (url, tuple(sorted(overridden.items())))

    def get(self, url, thresholds=None):
        return self.store.get(self._key(url, thresholds))

    def set(self, url, result, thresholds=None):
        self.store[self._key(url, thresholds)] = result


class FakeAdmission:
    """
    Stands in for AdmissionFilter: returns a fixed decision and records
    what it was asked to remember, and in what order relative to the
    fact-check (`log`).
    """

    def __init__(self, result: AdmissionResult, log: list | None = None):
        self.result = result
        self.remembered = []
        self.log = log if log is not None else []

    def admit(self, article, thresholds=None, on_phase=None):
        self.log.append("admit")
        return self.result

    def remember(self, article):
        self.log.append("remember")
        self.remembered.append(article)


def admitted(**kwargs) -> AdmissionResult:

    values = dict(passed=True, duplicate=False)
    values.update(kwargs)
    return AdmissionResult(**values)


def rejected(**kwargs) -> AdmissionResult:
    """A duplicate: since 2026-12-10 the only thing admission turns away."""

    return admitted(**{"passed": False, "duplicate": True, "similarity": 0.97, **kwargs})


def make_service(extract_return, article, report, cache=None, admission=None) -> AnalysisService:

    extractor = Mock()
    extractor.extract.return_value = extract_return

    enrichment_pipeline = Mock()
    enrichment_pipeline.process.return_value = article
    # Since 2026-11-17 the article's entities come after its check.
    enrichment_pipeline.entities_of.return_value = article.entities if article is not None else {}

    fact_checker = Mock()
    fact_checker.run.return_value = report

    return AnalysisService(
        fact_checker=fact_checker,
        extractor=extractor,
        enrichment_pipeline=enrichment_pipeline,
        cache=cache if cache is not None else FakeCache(),
        admission=admission,
    )


def test_analyze_returns_error_when_extraction_fails():

    service = make_service(extract_return=None, article=None, report=None)

    result = service.analyze("https://example.com/a")

    assert result["url"] == "https://example.com/a"
    assert "error" in result


def test_analyze_returns_error_on_extractor_exception():

    extractor = Mock()
    extractor.extract.side_effect = RuntimeError("boom")

    service = AnalysisService(
        fact_checker=Mock(),
        extractor=extractor,
        enrichment_pipeline=Mock(),
        cache=FakeCache(),
    )

    result = service.analyze("https://example.com/a")

    assert "error" in result


def test_analyze_shapes_successful_result_with_sorted_claims():

    article = create_article(
        title="Test article",
        keywords=["mars", "water"],
        entities={"organization": ["NASA"]},
    )

    checks = [
        FactCheck(
            verdict=Verdict.TRUE,
            explanation="Confirmed.",
            confidence=0.9,
            claim="A true claim.",
            evidence_count=2,
        ),
        FactCheck(
            verdict=Verdict.FALSE,
            explanation="Contradicted.",
            confidence=0.8,
            claim="A false claim.",
            evidence_count=3,
        ),
    ]

    report = FactCheckReport(
        article_id=article.id,
        validation_passed=True,
        topic_ok=True,
        positive_ok=True,
        duplicate=False,
        claims_total=2,
        claims_selected=2,
        claim_checks=checks,
        overall_verdict=Verdict.FALSE,
        overall_confidence=0.85,
    )

    service = make_service(make_news(), article, report)

    result = service.analyze("https://example.com/a")

    assert result["title"] == "Test article"
    assert result["keywords"] == ["mars", "water"]
    assert result["entities"] == {"organization": ["NASA"]}

    # worst verdict (FALSE) sorted first
    assert [c["verdict"] for c in result["claims"]] == [Verdict.FALSE, Verdict.TRUE]
    assert all(c["reachedStage"] == "aggregation" for c in result["claims"])

    assert result["validity"] == {
        "isValid": True,
        "isDuplicate": False,
        "reasons": [],
        "failedStage": None,
    }

    assert result["sentiment"]["label"] == "neutral"
    assert result["sentiment"]["emotionalIntensity"] == 0.2
    assert result["quality"]["constructiveness"] == 0.8

    assert result["factCheck"]["overallVerdict"] == Verdict.FALSE
    assert result["factCheck"]["claimsChecked"] == 2

    # What was found, apart from how much could be checked (schema 13).
    for key in ("foundVerdict", "claimsJudged", "claimsUnverified", "claimsNotChecked"):
        assert key in result["factCheck"]


def test_analyze_exposes_evidence_with_cited_flag():

    from tests.factories import create_evidence

    article = create_article()

    cited_evidence = create_evidence(url="https://cited.com", relevance_score=0.9)
    other_evidence = create_evidence(url="https://ignored.com", relevance_score=0.4)

    checks = [
        FactCheck(
            verdict=Verdict.TRUE,
            explanation="Confirmed.",
            confidence=0.9,
            claim="A checked claim.",
            evidence=[cited_evidence, other_evidence],
            cited_evidence_indices=[0],
            evidence_count=2,
        ),
    ]

    report = FactCheckReport(
        article_id=article.id,
        validation_passed=True,
        topic_ok=True,
        positive_ok=True,
        duplicate=False,
        claims_total=1,
        claims_selected=1,
        claim_checks=checks,
        overall_verdict=Verdict.TRUE,
        overall_confidence=0.9,
    )

    service = make_service(make_news(), article, report)

    result = service.analyze("https://example.com/a")

    evidence = result["claims"][0]["evidence"]
    assert [item["url"] for item in evidence] == ["https://cited.com", "https://ignored.com"]
    assert [item["cited"] for item in evidence] == [True, False]


def test_analyze_includes_claims_dropped_during_selection():

    from src.models.core.claim import RejectedClaim

    article = create_article()

    checks = [
        FactCheck(
            verdict=Verdict.TRUE,
            explanation="Confirmed.",
            confidence=0.9,
            claim="A checked claim.",
            evidence_count=1,
        ),
    ]

    report = FactCheckReport(
        article_id=article.id,
        validation_passed=True,
        topic_ok=True,
        positive_ok=True,
        duplicate=False,
        claims_total=2,
        claims_selected=1,
        claim_checks=checks,
        unselected_claims=[
            RejectedClaim(text="A dropped claim.", confidence=0.4, reason="exceeds_max_claims_cap"),
        ],
        overall_verdict=Verdict.TRUE,
        overall_confidence=0.9,
    )

    service = make_service(make_news(), article, report)

    result = service.analyze("https://example.com/a")

    assert [c["text"] for c in result["claims"]] == ["A checked claim.", "A dropped claim."]

    dropped = result["claims"][1]
    assert dropped["verdict"] is None
    assert dropped["reachedStage"] == "claim_selection"
    assert dropped["stageNote"] == "exceeds_max_claims_cap"


def test_analyze_falls_back_to_raw_claims_when_validation_failed():

    claim = create_claim(text="Unchecked claim.", confidence=0.7)

    article = create_article(claims=[claim])

    admission = FakeAdmission(rejected())

    service = make_service(make_news(), article, report=None, admission=admission)

    result = service.analyze("https://example.com/a")

    # Turned away at admission: the fact-checker never sees it, and it is
    # not stored for later duplicate checks.
    service.fact_checker.run.assert_not_called()
    assert admission.remembered == []

    assert result["validity"]["isValid"] is False
    assert result["validity"]["isDuplicate"] is True
    assert result["validity"]["reasons"] == ["duplicate_article"]

    assert result["claims"] == [
        {
            "text": "Unchecked claim.",
            "confidence": 0.7,
            "verdict": None,
            "explanation": None,
            "evidenceCount": 0,
            "evidence": [],
            "rejectedSources": [],
            "reachedStage": PipelineStage.ADMISSION_FILTER,
            "stageNote": "duplicate_article",
            "rawVerdict": None,
            "rawConfidence": None,
            # Present and empty rather than absent: every claim the API
            # returns carries the same keys whether it was checked or
            # not, so the client never has to branch on their existence.
            "agreements": [],
            "discrepancies": [],
            "independentDomains": 0,
            "llmUnreachable": False,
            "searchUnavailable": False,
            "secondLook": None,
            "restatement": None,
            "questionPlan": None,
        }
    ]


def _successful_report(article) -> FactCheckReport:

    return FactCheckReport(
        article_id=article.id,
        validation_passed=True,
        topic_ok=True,
        positive_ok=True,
        duplicate=False,
        claims_total=0,
        claims_selected=0,
    )


def test_analyze_returns_cached_result_without_running_pipeline():

    cache = FakeCache()
    cache.store[cache._key("https://example.com/a", None)] = {"url": "https://example.com/a", "title": "Cached"}

    extractor = Mock()
    enrichment_pipeline = Mock()
    fact_checker = Mock()

    service = AnalysisService(
        fact_checker=fact_checker,
        extractor=extractor,
        enrichment_pipeline=enrichment_pipeline,
        cache=cache,
    )

    result = service.analyze("https://example.com/a")

    assert result["title"] == "Cached"
    assert result["cached"] is True

    extractor.extract.assert_not_called()
    enrichment_pipeline.process.assert_not_called()
    fact_checker.run.assert_not_called()


def test_analyze_caches_successful_result_for_next_call():

    article = create_article()
    cache = FakeCache()

    service = make_service(make_news(), article, _successful_report(article), cache=cache)

    first = service.analyze("https://example.com/a")

    assert first["cached"] is False
    assert cache.get("https://example.com/a") is not None

    second = service.analyze("https://example.com/a")

    assert second["cached"] is True
    # Only the first call should have touched the pipeline.
    service.extractor.extract.assert_called_once()


def test_analyze_does_not_cache_errors():

    cache = FakeCache()

    service = make_service(extract_return=None, article=None, report=None, cache=cache)

    service.analyze("https://example.com/a")

    assert cache.get("https://example.com/a") is None


def test_analyze_force_refresh_bypasses_and_overwrites_cache():

    article = create_article()
    cache = FakeCache()
    cache.store[cache._key("https://example.com/a", None)] = {"url": "https://example.com/a", "title": "Stale"}

    service = make_service(make_news(), article, _successful_report(article), cache=cache)

    result = service.analyze("https://example.com/a", force_refresh=True)

    assert result["cached"] is False
    assert result["title"] != "Stale"
    service.extractor.extract.assert_called_once()

    assert cache.get("https://example.com/a")["title"] != "Stale"


def test_analyze_reports_phases_in_order():

    article = create_article(title="Phased article")
    report = _successful_report(article)

    fact_checker = Mock()

    def run_with_phases(article, on_phase=None, thresholds=None):
        if on_phase:
            on_phase("validating", {})
            on_phase("fact_check_done", {"overallVerdict": report.overall_verdict})
        return report

    fact_checker.run.side_effect = run_with_phases

    extractor = Mock()
    extractor.extract.return_value = make_news()

    enrichment_pipeline = Mock()
    enrichment_pipeline.process.return_value = article
    # Since 2026-11-17 the article's entities come after its check.
    enrichment_pipeline.entities_of.return_value = article.entities if article is not None else {}

    service = AnalysisService(
        fact_checker=fact_checker,
        extractor=extractor,
        enrichment_pipeline=enrichment_pipeline,
        cache=FakeCache(),
    )

    events = []

    service.analyze("https://example.com/a", on_phase=lambda phase, data: events.append(phase))

    assert events == [
        "scraping",
        "scraped",
        "enriching",
        "enriched",
        "validating",
        "fact_check_done",
        # Checked out: the article's entities after its check (2026-11-17).
        "article_entities",
        "article_entities_extracted",
        "done",
    ]


def test_analyze_reports_cache_hit_instead_of_pipeline_phases():

    cache = FakeCache()
    cache.store[cache._key("https://example.com/a", None)] = {"url": "https://example.com/a", "title": "Cached"}

    service = AnalysisService(
        fact_checker=Mock(),
        extractor=Mock(),
        enrichment_pipeline=Mock(),
        cache=cache,
    )

    events = []

    service.analyze("https://example.com/a", on_phase=lambda phase, data: events.append(phase))

    assert events == ["cache_hit"]


def test_analyze_reports_failed_phase_on_extraction_error():

    service = make_service(extract_return=None, article=None, report=None)

    events = []

    service.analyze("https://example.com/a", on_phase=lambda phase, data: events.append(phase))

    assert events == ["scraping", "failed"]


# ----------------------------------------------------------------------
# Persist stage (the three-layer lake)
# ----------------------------------------------------------------------


def _service_with_lake(lake, article=None, report=None):

    article = article if article is not None else create_article()

    return AnalysisService(
        fact_checker=_fact_checker_returning(
            report if report is not None else _successful_report(article)
        ),
        # Same id as the enriched article: the real NewsEnrichmentPipeline
        # carries News.id straight through, and the lake keys every layer
        # on that id, so a fake that invented a new one would silently
        # split one article's lineage across two chains.
        extractor=_extractor_returning(make_news(id=article.id)),
        enrichment_pipeline=_enrichment_returning(article),
        cache=FakeCache(),
        lake=lake,
    )


def _extractor_returning(news):

    extractor = Mock()
    extractor.extract.return_value = news
    return extractor


def _enrichment_returning(article):

    pipeline = Mock()
    pipeline.process.return_value = article
    # Since 2026-11-17 the article's entities come after its check.
    pipeline.entities_of.return_value = article.entities if article is not None else {}
    return pipeline


def _fact_checker_returning(report):

    fact_checker = Mock()
    fact_checker.run.return_value = report
    return fact_checker


def test_analyze_without_a_lake_persists_nothing_and_reports_no_storage():

    article = create_article()

    service = make_service(make_news(), article, _successful_report(article))

    assert service.lake is None

    events = []

    result = service.analyze(
        "https://example.com/a",
        on_phase=lambda phase, data: events.append(phase),
    )

    assert result["storage"] is None
    assert "persisting" not in events


def test_analyze_persists_all_three_layers(tmp_path):

    from src.models.storage.lineage import DataLayer
    from src.repositories.datalake_repository import DataLakeRepository
    from src.repositories.lake_backend import JsonFileLakeBackend

    lake = DataLakeRepository(backend=JsonFileLakeBackend(tmp_path))

    article = create_article()

    result = _service_with_lake(lake, article=article).analyze("https://example.com/a")

    assert result["storage"]["persisted"] is True
    assert result["storage"]["runId"]
    assert set(result["storage"]["records"]) == {
        "raw",
        "processed",
        "exploitation",
    }

    for layer in DataLayer:
        assert len(lake.list(layer)) == 1

    assert lake.trace(article.id)["layers"]["exploitation"]


def test_analyze_reports_the_persist_phases_after_the_fact_check(tmp_path):

    from src.repositories.datalake_repository import DataLakeRepository
    from src.repositories.lake_backend import JsonFileLakeBackend

    lake = DataLakeRepository(backend=JsonFileLakeBackend(tmp_path))

    events = []
    detailed = []

    def record(phase, data):
        events.append(phase)
        detailed.append((phase, data))

    _service_with_lake(lake).analyze("https://example.com/a", on_phase=record)

    # One write per stage, as that stage completes: raw right after the
    # fetch, processed right after enrichment, then the verification
    # stage rewrites processed with the report and adds exploitation.
    assert events == [
        "scraping",
        "scraped",
        "storing",
        "stored_layer",
        "enriching",
        "enriched",
        "storing",
        "stored_layer",
        "article_entities",
        "article_entities_extracted",
        "storing",
        "stored_layer",
        "storing",
        "stored_layer",
        "stored",
        "done",
    ]

    layers = [
        data["layer"]
        for phase, data in detailed
        if phase == "stored_layer"
    ]

    assert layers == ["raw", "processed", "processed", "exploitation"]


def test_a_storage_failure_does_not_fail_the_analysis():
    """
    Persisting is a side effect of analysis. A full disk must not throw
    away a complete result that already cost a scrape, an enrichment and
    one LLM call per claim - it must degrade to a reported warning.
    """

    lake = Mock()
    lake.start_run.side_effect = OSError("disk full")

    events = []

    result = _service_with_lake(lake).analyze(
        "https://example.com/a",
        on_phase=lambda phase, data: events.append(phase),
    )

    assert result["storage"]["persisted"] is False

    # The analysis itself still completed and is still cacheable.
    assert result["title"] == "Test article"
    assert "error" not in result

    assert "store_failed" in events
    assert events[-1] == "done"


def test_a_cache_hit_does_not_re_persist(tmp_path):
    """
    A cached result short-circuits before the pipeline runs, so it must
    not write a second set of records describing a run that never
    happened. The cached payload keeps the original run's storage ids.
    """

    from src.models.storage.lineage import DataLayer
    from src.repositories.datalake_repository import DataLakeRepository
    from src.repositories.lake_backend import JsonFileLakeBackend

    lake = DataLakeRepository(backend=JsonFileLakeBackend(tmp_path))

    service = _service_with_lake(lake)

    first = service.analyze("https://example.com/a")
    second = service.analyze("https://example.com/a")

    assert second["cached"] is True
    assert second["storage"]["runId"] == first["storage"]["runId"]

    assert len(lake.list(DataLayer.EXPLOITATION)) == 1


def test_an_article_that_failed_validation_is_still_persisted(tmp_path):
    """
    Rejections are data too: the raw fetch and the reason for the
    rejection have to be traceable, otherwise the only record of a
    dropped article is a log line.
    """

    from src.models.storage.lineage import DataLayer
    from src.repositories.datalake_repository import DataLakeRepository
    from src.repositories.lake_backend import JsonFileLakeBackend

    lake = DataLakeRepository(backend=JsonFileLakeBackend(tmp_path))

    article = create_article()

    service = _service_with_lake(lake, article=article)
    service.admission = FakeAdmission(rejected())

    result = service.analyze("https://example.com/a")

    assert result["storage"]["publishable"] is False

    exploitation = lake.list(DataLayer.EXPLOITATION)[0]

    assert exploitation["publishable"] is False
    assert exploitation["rejection_reasons"] == ["duplicate_article"]
    assert exploitation["is_duplicate"] is True and exploitation["impact_score"] is None

    # ...and the raw fetch is still there to re-run from.
    assert lake.list(DataLayer.RAW)[0]["article"]["content"] == "Some article content."


def test_extraction_failure_persists_nothing():

    lake = Mock()

    service = AnalysisService(
        fact_checker=Mock(),
        extractor=_extractor_returning(None),
        enrichment_pipeline=Mock(),
        cache=FakeCache(),
        lake=lake,
    )

    service.analyze("https://example.com/a")

    lake.persist_all.assert_not_called()


# ----------------------------------------------------------------------
# Staged storage: each layer is written as its stage completes
# ----------------------------------------------------------------------


def _lake(tmp_path):

    from src.repositories.datalake_repository import DataLakeRepository
    from src.repositories.lake_backend import JsonFileLakeBackend

    return DataLakeRepository(backend=JsonFileLakeBackend(tmp_path))


def test_raw_is_stored_even_when_enrichment_blows_up(tmp_path):
    """
    The point of writing per stage: a fetch that succeeded is not thrown
    away because a later stage failed. Before this, nothing was written
    until the very end, so a crash anywhere lost the scrape too.
    """

    from src.models.storage.lineage import DataLayer

    lake = _lake(tmp_path)

    enrichment = Mock()
    enrichment.process.side_effect = RuntimeError("model exploded")

    service = AnalysisService(
        fact_checker=Mock(),
        extractor=_extractor_returning(make_news()),  # never enriched, id irrelevant
        enrichment_pipeline=enrichment,
        cache=FakeCache(),
        lake=lake,
    )

    with pytest.raises(RuntimeError):
        service.analyze("https://example.com/a")

    assert len(lake.list(DataLayer.RAW)) == 1
    assert lake.list(DataLayer.RAW)[0]["article"]["content"] == "Some article content."

    # ...and nothing downstream was invented.
    assert lake.list(DataLayer.PROCESSED) == []
    assert lake.list(DataLayer.EXPLOITATION) == []


def test_enrichment_is_stored_even_when_fact_checking_blows_up(tmp_path):
    """
    Verification is the stage most likely to fail in practice - it needs
    a live SearXNG and a live LLM. The enrichment it depends on must
    survive that, since re-running it costs the whole NLP stack.
    """

    from src.models.storage.lineage import DataLayer

    lake = _lake(tmp_path)

    article = create_article()

    fact_checker = Mock()
    fact_checker.run.side_effect = RuntimeError("searxng is down")

    service = AnalysisService(
        fact_checker=fact_checker,
        extractor=_extractor_returning(make_news(id=article.id)),
        enrichment_pipeline=_enrichment_returning(article),
        cache=FakeCache(),
        lake=lake,
    )

    with pytest.raises(RuntimeError):
        service.analyze("https://example.com/a")

    assert len(lake.list(DataLayer.RAW)) == 1

    processed = lake.list(DataLayer.PROCESSED)

    assert len(processed) == 1
    assert processed[0]["article"]["id"] == article.id
    assert processed[0]["article"]["embedding_model"] == "bge-m3"

    # Not verified, so no serving document and no report yet.
    assert processed[0]["fact_check"] is None
    assert lake.list(DataLayer.EXPLOITATION) == []


def test_the_processed_record_gains_the_report_after_verification(tmp_path):

    from src.models.storage.lineage import DataLayer

    lake = _lake(tmp_path)

    article = create_article()

    _service_with_lake(lake, article=article).analyze("https://example.com/a")

    processed = lake.list(DataLayer.PROCESSED)

    # One record, not two: the post-verification write rewrites the same
    # document (record ids are uuid5(layer, article, run)).
    assert len(processed) == 1
    assert processed[0]["fact_check"] is not None
    assert processed[0]["fact_check"]["validation_passed"] is True


def test_the_manifest_shows_processed_written_twice(tmp_path):
    """
    The record shows current state; the append-only manifest shows how it
    got there - written after enrichment, updated after verification.
    """

    lake = _lake(tmp_path)

    article = create_article()

    _service_with_lake(lake, article=article).analyze("https://example.com/a")

    layers = [entry["layer"] for entry in lake.trace(article.id)["manifest"]]

    assert layers == ["raw", "processed", "processed", "exploitation"]


def test_a_failure_at_one_layer_does_not_stop_the_next(tmp_path):
    """
    Layers are independently writable - the raw write failing costs the
    parent link, not the enrichment record.
    """

    from src.models.storage.lineage import DataLayer

    lake = _lake(tmp_path)

    lake.persist_raw = Mock(side_effect=OSError("disk full"))

    article = create_article()

    result = _service_with_lake(lake, article=article).analyze("https://example.com/a")

    assert lake.list(DataLayer.RAW) == []

    processed = lake.list(DataLayer.PROCESSED)

    assert len(processed) == 1
    assert processed[0]["lineage"]["parent_record_id"] is None

    assert len(lake.list(DataLayer.EXPLOITATION)) == 1

    # Reported honestly: some of it did not land.
    assert result["storage"]["persisted"] is False
    assert result["storage"]["records"]["raw"] is None
    assert result["storage"]["records"]["exploitation"] is not None


def test_storage_reports_a_record_id_per_layer_on_a_clean_run(tmp_path):

    lake = _lake(tmp_path)

    result = _service_with_lake(lake).analyze("https://example.com/a")

    records = result["storage"]["records"]

    assert result["storage"]["persisted"] is True
    assert all(records[layer] for layer in ("raw", "processed", "exploitation"))


class ExplodingCache(FakeCache):

    def set(self, url, result, thresholds=None):
        raise OSError("No space left on device")


def test_a_failing_cache_write_does_not_fail_a_finished_run():
    """
    The run has already paid for a scrape, an enrichment and an LLM call
    per claim. Losing the cache entry costs a re-run later; losing the
    result costs it now.
    """

    article = create_article()

    service = make_service(
        make_news(), article, _successful_report(article), cache=ExplodingCache()
    )

    phases = []

    result = service.analyze(
        "https://example.com/a",
        on_phase=lambda phase, data: phases.append(phase),
    )

    assert "error" not in result
    assert result["cached"] is False
    assert phases[-1] == "done"


# ----------------------------------------------------------------------
# Admission, composed ahead of the fact-check
# ----------------------------------------------------------------------


def test_an_admitted_article_is_fact_checked_then_remembered():

    article = create_article()
    log = []
    admission = FakeAdmission(admitted(similarity=0.41), log)

    service = make_service(make_news(), article, _successful_report(article), admission=admission)
    service.fact_checker.run.side_effect = lambda *args, **kwargs: (
        log.append("fact_check") or _successful_report(article)
    )

    result = service.analyze("https://example.com/a")

    # Remembered only after its own claims were checked: stored earlier,
    # it would be found as internal evidence for itself.
    assert log == ["admit", "fact_check", "remember"]
    assert admission.remembered == [article]

    # The report's admission field comes from the admission module, and
    # nothing of the gates removed on 2026-12-10 is left in the answer.
    assert result["validity"]["isValid"] is True
    assert result["validity"]["isDuplicate"] is False
    assert not {"hasTopic", "impactScore", "impactReasons"} & set(result["validity"])


def test_a_rejected_article_says_it_is_a_duplicate():

    article = create_article(claims=[create_claim()])

    service = make_service(
        make_news(), article, report=None,
        admission=FakeAdmission(rejected()),
    )

    result = service.analyze("https://example.com/a")

    assert result["validity"]["reasons"] == ["duplicate_article"]
    assert result["validity"]["isDuplicate"] is True
    assert result["validity"]["failedStage"] == PipelineStage.ADMISSION_FILTER
    assert result["factCheck"]["claimsChecked"] == 0


def test_admission_phases_come_between_enrichment_and_the_fact_check(repository):

    # A duplicate, the one thing admission turns away since 2026-12-10.
    repository.save(create_article(id="11111111-1111-1111-1111-111111111111", url="https://example.com/first"))
    article = create_article(id="22222222-2222-2222-2222-222222222222")

    service = make_service(
        make_news(), article, report=None, admission=AdmissionFilter(repository),
    )

    events = []
    service.analyze("https://example.com/a", on_phase=lambda phase, data: events.append(phase))

    assert events == [
        "scraping",
        "scraped",
        "enriching",
        "enriched",
        "validating",
        "validated",
        "skipped",
        # Rejected at admission: it did not check out, so no entities.
        "article_entities_skipped",
        "done",
    ]


def test_the_same_story_from_a_second_outlet_is_caught_as_a_duplicate(repository):
    """
    End to end through the real admission module: the first analysis
    stores the article, the second - same story, another URL - is turned
    away before any fact-checking.
    """

    first = create_article(id="11111111-1111-1111-1111-111111111111", claims=[])
    second = create_article(
        id="22222222-2222-2222-2222-222222222222",
        url="https://example.com/another-outlet",
        claims=[],
    )

    admission = AdmissionFilter(repository)

    one = make_service(make_news(), first, _successful_report(first), admission=admission)
    assert one.analyze("https://example.com/a")["validity"]["isValid"] is True
    assert repository.count() == 1

    two = make_service(
        make_news(url="https://example.com/another-outlet"), second, report=None,
        admission=admission,
    )
    result = two.analyze("https://example.com/another-outlet")

    assert result["validity"]["isDuplicate"] is True
    assert result["validity"]["isValid"] is False
    two.fact_checker.run.assert_not_called()
    assert repository.count() == 1


# ----------------------------------------------------------------------
# The graph write (src/services/graph/)


class FakeGraph:
    """Stands in for GraphWriter.write_analysis; fails on request."""

    def __init__(self, fail: bool = False):
        self.fail = fail
        self.written = []

    def write_analysis(self, article, report, run_id=None):
        if self.fail:
            from src.database.neo4j_client import GraphUnavailable
            raise GraphUnavailable("Neo4j is down")
        self.written.append((article, report, run_id))
        return {"url": article.url, "claims": 0, "verdicts": 0, "evidence": 0}


def test_the_fake_graph_matches_the_real_writer():

    import inspect

    from src.services.graph.graph_writer import GraphWriter

    real = inspect.signature(GraphWriter.write_analysis)
    fake = inspect.signature(FakeGraph.write_analysis)

    assert list(real.parameters) == list(fake.parameters)


def _service_with_graph(graph, tmp_path=None):

    article = create_article()

    service = _service_with_lake(_lake(tmp_path) if tmp_path else None, article=article)
    service.graph = graph

    return service, article


def test_a_finished_analysis_is_written_into_the_graph_after_the_lake(tmp_path):

    graph = FakeGraph()
    service, article = _service_with_graph(graph, tmp_path)

    events = []
    result = service.analyze("https://example.com/a", on_phase=lambda p, d: events.append(p))

    assert "error" not in result
    assert [a.id for a, _, _ in graph.written] == [article.id]
    # The run id ties the graph node back to the lake records it came from.
    assert graph.written[0][2] == result["storage"]["runId"]

    assert events.index("stored") < events.index("graph_storing") < events.index("graph_stored")
    assert events.index("graph_stored") < events.index("done")


def test_a_graph_outage_is_reported_and_does_not_fail_the_analysis():

    service, _ = _service_with_graph(FakeGraph(fail=True))

    events = []
    result = service.analyze(
        "https://example.com/a",
        on_phase=lambda phase, data: events.append((phase, data)),
    )

    assert "error" not in result
    assert result["factCheck"]["overallVerdict"] is not None

    failed = [data for phase, data in events if phase == "graph_failed"]
    assert failed and "Neo4j is down" in failed[0]["error"]
    assert "done" in [phase for phase, _ in events]


def test_without_a_graph_nothing_is_written_and_no_graph_phase_fires():

    article = create_article()
    service = make_service(make_news(), article, _successful_report(article))

    assert service.graph is None

    events = []
    service.analyze("https://example.com/a", on_phase=lambda p, d: events.append(p))

    assert not [phase for phase in events if phase.startswith("graph_")]


def test_a_cache_hit_is_not_written_into_the_graph_again():

    graph = FakeGraph()
    service, _ = _service_with_graph(graph)

    service.analyze("https://example.com/a")
    service.analyze("https://example.com/a")

    assert len(graph.written) == 1


# ----------------------------------------------------------------------
# The Devastating edition is not fact-checked (docs/decisions/editions.md)
# ----------------------------------------------------------------------


def test_a_devastating_article_is_admitted_and_published_without_a_fact_check():

    from src.config.thresholds import PipelineThresholds
    from src.repositories.datalake_repository import DataLakeRepository

    article = create_article(claims=[create_claim(), create_claim()])
    admission = FakeAdmission(admitted())
    service = make_service(make_news(), article, report=None, admission=admission)

    phases = []
    result = service.analyze(
        "https://example.com/a",
        on_phase=lambda phase, data: phases.append(phase),
        thresholds=PipelineThresholds(edition="devastating"),
    )

    service.fact_checker.run.assert_not_called()
    assert "fact_check_skipped" in phases
    assert "selecting_claims" not in phases

    # Remembered, so the next copy is caught as a duplicate.
    assert admission.remembered == [article]

    assert result["validity"]["isValid"]
    assert result["factCheck"]["claimsTotal"] == 2
    assert result["factCheck"]["claimsChecked"] == 0
    assert result["factCheck"]["overallVerdict"] == Verdict.UNVERIFIED

    # Published: no verdict of ours blocks it.
    assert DataLakeRepository._is_publishable(service._unchecked(article))


def test_a_positive_article_is_still_fact_checked():

    from src.config.thresholds import PipelineThresholds

    report = FactCheckReport(article_id="a", validation_passed=True, overall_verdict=Verdict.TRUE)
    service = make_service(make_news(), create_article(), report, admission=FakeAdmission(admitted()))

    service.analyze("https://example.com/a", thresholds=PipelineThresholds())

    service.fact_checker.run.assert_called_once()


def test_a_devastating_analysis_goes_into_its_own_graph_and_never_the_positive_one():

    from src.config.thresholds import PipelineThresholds

    def service(devastating_graph):
        made = make_service(make_news(), create_article(), report=None, admission=FakeAdmission(admitted()))
        made.graph = Mock()
        made.devastating_graph = devastating_graph
        return made

    own = Mock()
    with_graph = service(own)
    with_graph.analyze("https://example.com/a", thresholds=PipelineThresholds(edition="devastating"))

    own.write_analysis.assert_called_once()
    with_graph.graph.write_analysis.assert_not_called()

    # None configured: no graph at all, not the positive one.
    without = service(None)
    phases = []
    without.analyze("https://example.com/b", on_phase=lambda phase, data: phases.append(phase), thresholds=PipelineThresholds(edition="devastating"))

    without.graph.write_analysis.assert_not_called()
    assert "graph_storing" not in phases


def test_an_article_that_does_not_check_out_gets_no_entities():
    """Fetch -> check -> entities only if verified (2026-11-17)."""

    from src.models.fact_checker.fact_check_report import FactCheckReport

    article = create_article()
    false_report = FactCheckReport(
        article_id=str(article.id), overall_verdict=Verdict.FALSE, overall_confidence=0.9,
        claim_checks=[], claims_total=0, claims_selected=0, validation_passed=True,
    )

    service = make_service(make_news(), article, false_report)
    events = []

    result = service.analyze("https://example.com/false", on_phase=lambda phase, data: events.append((phase, data)))

    assert ("article_entities_skipped", {"reason": "not_verified", "verdict": Verdict.FALSE}) in events
    assert result["entities"] == {}
    service.enrichment_pipeline.entities_of.assert_not_called()
    # Enriched without the article-level pass, which waits for the check.
    assert service.enrichment_pipeline.process.call_args.kwargs.get("article_entities") is False


def test_the_check_still_reads_the_articles_subjects_from_its_sentences():

    from src.models.core.claim import Claim
    from src.services.fact_checker.fact_checker import FactChecker, sentence_entities

    article = create_article(entities={}, claims=[
        Claim(text="Ana Pérez led the project.", entities={"PERSON": ["Ana Pérez"]}, confidence=0.9),
        Claim(text="Ana Pérez visited Lima.", entities={"PERSON": ["Ana Pérez"], "LOC": ["Lima"]}, confidence=0.9),
    ])

    assert sentence_entities(article) == {"PERSON": ["Ana Pérez"], "LOC": ["Lima"]}
    assert FactChecker._context(article).entities == {"PERSON": ["Ana Pérez"], "LOC": ["Lima"]}
