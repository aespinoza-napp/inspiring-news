from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from src.models.core.claim import RejectedClaim
from src.models.fact_checker.fact_check import FactCheck, Verdict
from src.models.fact_checker.pipeline_stage import PipelineStage


class FactCheckReport(BaseModel):

    article_id: str

    checked_at: datetime = Field(default_factory=datetime.now)

    validation_passed: bool

    skipped_reason: Optional[str] = None

    # Admission's topic and tone gates, as they judged an article until
    # 2026-12-10, when the author removed both: admission is the duplicate
    # check alone (services/admission/admission_filter.py). Kept so the
    # records written before still read as written; None on every report
    # since, which no gate judged.
    topic_ok: Optional[bool] = None

    positive_ok: Optional[bool] = None

    impact_score: Optional[float] = None

    impact_reasons: list[str] = Field(default_factory=list)

    duplicate: bool = False

    # Why no fact-check ran on an admitted article, when none did: "edition"
    # (the Devastating edition, by request, 2026-10-30) or "import" (an
    # article brought in from a file to be compared on later, never
    # published by it: services/imports/) or "published" (the newsroom's
    # own story, enriched after it was published, admitted by nobody since
    # it was chosen and checked before it was written:
    # services/publishing/enrichment.py). None when it was checked, or
    # rejected before it could be. Its overall_verdict is then the default
    # UNVERIFIED, which is nobody's finding - read this first.
    fact_check_skipped: Optional[str] = None

    # The analysed article a "published" story was written from, by its URL
    # (the Article node it rests on). Kept on the report rather than only in
    # the graph so a graph rebuilt from the lake (GraphSync) links the two
    # again. None for everything else.
    written_from: Optional[str] = None

    failed_stage: Optional[PipelineStage] = None

    unselected_claims: list[RejectedClaim] = Field(default_factory=list)

    claims_total: int = 0

    claims_selected: int = 0

    claim_checks: list[FactCheck] = Field(default_factory=list)

    overall_verdict: Verdict = Verdict.UNVERIFIED

    overall_confidence: float = 0.0

    # "How much could be checked" apart from "what was found" (Sep 21
    # audit). overall_verdict is worst-claim-wins over every claim, so one
    # UNVERIFIED outweighs any number of TRUE and a search outage reads
    # like a finding. found_verdict is the worst among the claims that
    # reached a definitive verdict (None when none did); the three counts
    # say how the rest ended. overall_verdict keeps its meaning: the
    # reader's admission and the thesis's numbers rest on it.
    found_verdict: Optional[Verdict] = None

    claims_judged: int = 0

    claims_unverified: int = 0

    claims_not_checked: int = 0

    # True when the article yielded fewer anchor claims than
    # anchor_claims_min. The verdict still stands for what was checked,
    # but it rests on one assertion rather than on the two-to-four an
    # article's credibility is supposed to be judged by - which is a
    # caveat on the whole report, not on any single claim.
    below_anchor_floor: bool = False
