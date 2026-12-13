from dataclasses import dataclass
from typing import Callable, Optional

from src.config.thresholds import PipelineThresholds
from src.models.core.enriched_article import EnrichedArticle
from src.repositories.vector_repository import VectorRepository
from src.services.admission.duplicate_detector import DuplicateDetector

OnPhase = Callable[[str, dict], None]


def _noop(phase: str, data: dict) -> None:
    pass


@dataclass
class AdmissionResult:

    passed: bool

    duplicate: bool

    # How close the nearest stored article is (DuplicateDetector), and which
    # one, when it is close enough to be a duplicate or related.
    similarity: float = 0.0

    matched_article_id: str | None = None

    @property
    def reason(self) -> str | None:
        """
        Why the article was turned away, as the code the report and the
        frontend read. None when it was admitted.
        """

        if self.passed:
            return None

        return "duplicate_article" if self.duplicate else "validation_failed"


class AdmissionFilter:
    """
    Decides whether an enriched article is worth fact-checking at all:
    since 2026-12-10, only whether it is a story already stored
    (DuplicateDetector, a similarity search in Qdrant).

    Until then it also asked whether the article was on topic (TopicFilter,
    its topics' confidence) and of the tone its edition asks for (the
    positive-impact or devastation score). The author removed both gates on
    10 Dec: every article that reaches analysis was chosen first - by a
    person or the AI on /discover, from rounds already read by topic group
    and ranked by their positive (or devastating) impact - so the two gates
    repeated that choice with a coarser reading and turned away stories a
    person had picked. The scorers stay: the draft review and the corrector
    score a text's tone with them (services/corrector/). The duplicate check
    is the one admission keeps, as no one else makes it: the same story from
    another outlet is not checked twice.

    A module of its own, run before the fact-checker rather than inside it:
    it judges an *article* - its neighbours in the vector store - and needs
    no evidence, search or LLM; the fact-checker judges *claims*.
    """

    def __init__(
        self,
        repository: VectorRepository,
        duplicate_detector: DuplicateDetector | None = None,
    ):

        self.duplicate_detector = duplicate_detector or DuplicateDetector(repository)

    def admit(
        self,
        article: EnrichedArticle,
        thresholds: PipelineThresholds | None = None,
        on_phase: Optional[OnPhase] = None,
    ) -> AdmissionResult:

        report_phase = on_phase or _noop

        thresholds = thresholds or PipelineThresholds()

        report_phase("validating", {})

        duplicate = self.duplicate_detector.check(article, thresholds)

        result = AdmissionResult(
            passed=not duplicate.duplicate,
            duplicate=duplicate.duplicate,
            similarity=duplicate.similarity,
            matched_article_id=duplicate.matched_article_id,
        )

        report_phase("validated", {
            "duplicate": result.duplicate,
            "passed": result.passed,
            "similarity": round(result.similarity, 4),
            "edition": thresholds.edition,
        })

        if not result.passed:
            report_phase("skipped", {"reason": result.reason})

        return result

    def remember(self, article: EnrichedArticle) -> None:
        """
        Record an admitted, checked article so the next copy of it is
        caught as a duplicate. See DuplicateDetector.remember for why this
        waits until after the fact-check.
        """

        self.duplicate_detector.remember(article)
