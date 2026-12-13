from src.config.thresholds import PipelineThresholds
from src.services.admission.admission_filter import AdmissionFilter
from tests.factories import create_article

def test_pipeline_accepts_valid_article(repository):

    pipeline = AdmissionFilter(repository)

    article = create_article()

    result = pipeline.admit(article)

    assert not result.duplicate
    assert result.passed

def test_pipeline_rejects_duplicate(repository):

    repository.save(
        create_article(
            id="11111111-1111-1111-1111-111111111111",
            embedding=[0.1] * 1024,
        )
    )

    duplicated = create_article(
        id="22222222-2222-2222-2222-222222222222",
        url="https://example.com/another-outlet",
        embedding=[0.1] * 1024,
    )

    pipeline = AdmissionFilter(repository)

    result = pipeline.admit(duplicated)

    assert result.duplicate
    assert result.similarity >= PipelineThresholds().duplicate_threshold
    assert result.matched_article_id == "11111111-1111-1111-1111-111111111111"

    assert not result.passed
    assert result.reason == "duplicate_article"


def test_no_topic_and_no_tone_gate_since_they_were_removed(repository):
    """
    2026-12-10: admission is the duplicate check alone. An article with no
    topic, or as negative as it gets, is admitted - a person or the AI
    chose it on /discover, which is what the two gates repeated.
    """

    article = create_article(topics=[])
    article.sentiment.negative = 0.95
    article.sentiment.positive = 0.02
    article.sentiment.label = "negative"

    result = AdmissionFilter(repository).admit(
        article, PipelineThresholds(positive_impact_hard_fail_enabled=True, topic_min_confidence=0.99),
    )

    assert result.passed and result.reason is None


def test_an_admitted_article_has_no_reason(repository):

    result = AdmissionFilter(repository).admit(create_article())

    assert result.passed
    assert result.reason is None


def test_admission_reports_its_phases(repository):

    repository.save(create_article(id="11111111-1111-1111-1111-111111111111"))

    events = []

    AdmissionFilter(repository).admit(
        create_article(id="22222222-2222-2222-2222-222222222222", url="https://example.com/another-outlet"),
        on_phase=lambda phase, data: events.append((phase, data)),
    )

    # The frontend's PhaseStepper matches these literals; they did not
    # change when admission moved out of FactChecker, nor when it lost
    # its topic and tone gates.
    assert [phase for phase, _ in events] == ["validating", "validated", "skipped"]
    assert events[1][1]["passed"] is False and events[1][1]["duplicate"] is True
    assert "topicOk" not in events[1][1] and "impactScore" not in events[1][1]
    assert events[2][1] == {"reason": "duplicate_article"}


def test_an_admitted_article_reports_no_skip(repository):

    events = []

    AdmissionFilter(repository).admit(
        create_article(),
        on_phase=lambda phase, data: events.append((phase, data)),
    )

    assert [phase for phase, _ in events] == ["validating", "validated"]


def test_admitting_does_not_store_the_article(repository):
    """
    Storing is a separate step, `remember`, taken after the fact-check:
    stored at admission, the article would be found as internal evidence
    for its own claims.
    """

    AdmissionFilter(repository).admit(create_article())

    assert repository.count() == 0


def test_a_remembered_article_is_caught_as_a_duplicate_next_time(repository):

    admission = AdmissionFilter(repository)

    first = create_article(id="11111111-1111-1111-1111-111111111111")
    assert admission.admit(first).passed
    admission.remember(first)

    # Same embedding (the factory default), another outlet's URL.
    second = create_article(
        id="22222222-2222-2222-2222-222222222222",
        url="https://example.com/another-outlet",
    )

    result = admission.admit(second)

    assert result.duplicate is True
    assert not result.passed
    assert repository.count() == 1


def test_reanalysing_the_same_url_is_admitted_and_replaces_the_stored_copy(repository):
    """
    Regression: extraction mints a new id every time, so re-running a URL
    hit its own stored copy at similarity 1.0 and was rejected as a
    duplicate of itself. It must pass, and the collection must keep one
    point per URL rather than growing a copy per run.
    """

    admission = AdmissionFilter(repository)

    admission.remember(create_article(id="11111111-1111-1111-1111-111111111111"))

    rerun = create_article(id="22222222-2222-2222-2222-222222222222")
    result = admission.admit(rerun)
    admission.remember(rerun)

    assert result.passed
    assert result.duplicate is False
    assert repository.count() == 1
    assert repository.exists("22222222-2222-2222-2222-222222222222")
    assert not repository.exists("11111111-1111-1111-1111-111111111111")


def test_a_failing_vector_store_does_not_fail_remember():

    class BrokenRepository:
        def save(self, article):
            raise RuntimeError("disk full")

    AdmissionFilter(BrokenRepository()).remember(create_article())
