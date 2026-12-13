from logging import getLogger
from typing import Callable, Optional

from src.config.settings import settings
from src.config.thresholds import PipelineThresholds
from src.models.core.enriched_article import EnrichedArticle
from src.models.fact_checker.evidence import RejectedEvidence
from src.models.fact_checker.fact_check import FactCheck, Verdict
from src.models.fact_checker.fact_check_report import FactCheckReport
from src.models.fact_checker.pipeline_stage import PipelineStage
from src.models.core.news import News
from src.models.storage.lineage import DataLayer, RunContext
from src.models.storage.records import ProcessedRecord, RawRecord
from src.repositories.datalake_repository import DataLakeRepository, content_hash
from src.services.admission.admission_filter import AdmissionFilter, AdmissionResult
from src.services.analysis_cache import AnalysisCache
# _VERDICT_SEVERITY is imported, not restated: it orders claims
# worst-first for display, and the second copy that used to live here
# drifted the moment a verdict was added to the enum - the sort then
# raises KeyError on the verdict the copy has never heard of.
from src.services.fact_checker.fact_checker import _VERDICT_SEVERITY, FactChecker
from src.services.fact_checker.retrieval.scraper import EvidenceScraper
from src.services.graph.graph_writer import GraphWriter
from src.services.scraper.extractor import ExtractorService
from src.workflows.enrichment import NewsEnrichmentPipeline

logger = getLogger(__name__)

OnPhase = Callable[[str, dict], None]


def _noop(phase: str, data: dict) -> None:
    pass


class AnalysisService:
    """
    Runs a single arbitrary URL through the full pipeline: scrape -> enrich
    -> admit -> fact-check, and shapes the result for the frontend.

    Admission and fact-checking are separate modules, composed here:
    `admission` decides whether the article is new - since 2026-12-10 the
    duplicate check alone, the topic and tone gates removed, as a person or
    the AI chose the article first (services/admission/admission_filter.py);
    only an admitted article reaches `fact_checker`.

    Results are cached by URL (see AnalysisCache) - a repeat request for
    the same URL returns the stored result instead of re-scraping and
    re-running a real SearXNG search + LLM call per claim. Pass
    force_refresh=True to bypass the cache and re-run the pipeline.

    `fact_checker` has no default: it owns a VectorRepository backed by a
    single-process Qdrant client, and this app must only ever have one of
    those (opening a second one against the same on-disk collection can
    fail to acquire the storage lock) - it's expected to come from the
    shared container singleton, not be constructed ad hoc per request.
    """

    def __init__(
        self,
        fact_checker: FactChecker,
        extractor: ExtractorService | None = None,
        enrichment_pipeline: NewsEnrichmentPipeline | None = None,
        cache: AnalysisCache | None = None,
        lake: DataLakeRepository | None = None,
        admission: AdmissionFilter | None = None,
        graph: GraphWriter | None = None,
        devastating_graph: GraphWriter | None = None,
    ):
        self.fact_checker = fact_checker
        self.extractor = extractor or ExtractorService()
        self.enrichment_pipeline = enrichment_pipeline or NewsEnrichmentPipeline(settings)
        self.cache = cache or AnalysisCache()

        # `lake` has no default, like `fact_checker`: it is the only
        # other collaborator here that writes outside the process, and a
        # default would mean every test constructing an AnalysisService
        # silently wrote records into the real data directory. The app
        # passes the container singleton (see container.py); None simply
        # switches the persist stage off.
        self.lake = lake

        # No default either, for the same reason as `fact_checker`: the
        # duplicate check reads the one shared VectorRepository. The app
        # passes the container singleton; None switches the admission
        # stage off, and every article goes straight to fact-checking.
        self.admission = admission

        # No default, for the same reason as `lake`: it writes outside the
        # process, into a Neo4j every test would otherwise share with the
        # developer's own graph. None switches the graph write off.
        self.graph = graph

        # The Devastating edition's graph, a database of its own; None:
        # that edition's analyses are written into no graph.
        self.devastating_graph = devastating_graph

    def analyze(
        self,
        url: str,
        force_refresh: bool = False,
        on_phase: Optional[OnPhase] = None,
        thresholds: PipelineThresholds | None = None,
        purpose: str = "article",
    ) -> dict:
        """
        `thresholds` is the effective threshold set for this one run.
        None means "use the environment defaults" (settings.*), which is
        what PipelineThresholds() resolves to.

        `purpose` is why the article is being fetched - "article" for one
        someone posted, "ingestion" for one discovery found - and only
        affects how the fetch is counted in the scraper stats.
        """

        report_phase = on_phase or _noop

        thresholds = thresholds or PipelineThresholds()

        if not force_refresh:

            # Keyed by URL *and* thresholds: the same URL analysed with a
            # different admission threshold is a different result, and
            # serving the cached one would silently ignore the caller's
            # override.
            cached = self.cache.get(url, thresholds)

            if cached is not None:
                final = {**cached, "cached": True}
                report_phase("cache_hit", final)
                return final

        result = self._run_pipeline(url, report_phase, thresholds, purpose)

        final = {**result, "cached": False}

        if "error" in result:
            return final

        # Fail-soft like every storage write below: a full disk must not
        # turn a finished run - one that already paid for a scrape, an
        # enrichment and an LLM call per claim - into a failed job.
        try:
            self.cache.set(url, result, thresholds)
        except Exception:
            logger.warning("Could not cache the result for %s", url, exc_info=True)

        report_phase("done", final)

        return final

    def _run_pipeline(
        self,
        url: str,
        report_phase: OnPhase,
        thresholds: PipelineThresholds,
        purpose: str = "article",
    ) -> dict:

        report_phase("scraping", {"url": url, "thresholds": thresholds.model_dump()})

        try:
            news = self.extractor.extract(
                EvidenceScraper.GENERIC_SOURCE,
                url,
                thresholds,
                purpose=purpose,
            )
        except Exception as exc:
            error = {"url": url, "error": f"Failed to fetch article: {exc}"}
            report_phase("failed", error)
            return error

        if news is None:
            error = {"url": url, "error": "Could not extract article content from this URL."}
            report_phase("failed", error)
            return error

        report_phase("scraped", {"title": news.title, "url": news.url})

        return self._analyse_news(url, news, report_phase, thresholds)

    def analyze_news(
        self,
        news: News,
        thresholds: PipelineThresholds | None = None,
        on_phase: Optional[OnPhase] = None,
        verify: bool = True,
        remember: bool = True,
        extractor: str = "supplied",
        unchecked_entities: bool = False,
        published_story: bool = False,
        written_from: str | None = None,
    ) -> dict:
        """
        An article already in hand - its text from a file, not fetched - through
        every stage after extraction: the lake's three layers, enrichment,
        admission (the duplicate check), the fact-check, the graph. Not cached: the cache is keyed by
        URL for what a fetch would return, and this text was not fetched.

        `published_story=True` is the newsroom's own story, enriched after it
        was published (services/publishing/enrichment.py, 2026-12-10): no
        admission and no check - it was chosen, checked twice and approved
        before it went out - never remembered, never publishable as an
        analysed article, and with its names; `written_from` is the URL of
        the analysed article it was written from, kept on its report
        (FactCheckReport.written_from). `verify` and `remember` are then
        ignored.

        `verify=False` stops after enrichment: no admission, which would decide
        nothing (it was asked and recorded until 2026-12-10), and no check. The
        article is stored as checked by nobody (`fact_check_skipped="import"`),
        never publishable, and goes into the graph. `remember=False` keeps it
        out of the vector store: that collection is the corpus the fact-checker
        searches, so an imported article remembered there would be found as
        evidence for itself when the same text is verified later
        (services/imports/, 2026-11-03).

        `unchecked_entities=True` extracts the article's entities although it
        will not check out (_entities_if_verified): for an unverified import,
        whose names the graph and the readers' universe show.
        """

        report_phase = on_phase or _noop
        thresholds = thresholds or PipelineThresholds()

        result = self._analyse_news(
            news.url, news, report_phase, thresholds,
            verify=verify, remember=remember, extractor=extractor,
            unchecked_entities=unchecked_entities,
            published_story=published_story,
            written_from=written_from,
        )

        final = {**result, "cached": False}
        report_phase("done", final)

        return final

    def _analyse_news(
        self,
        url: str,
        news: News,
        report_phase: OnPhase,
        thresholds: PipelineThresholds,
        verify: bool = True,
        remember: bool = True,
        extractor: str | None = None,
        unchecked_entities: bool = False,
        published_story: bool = False,
        written_from: str | None = None,
    ) -> dict:

        # Layer 1, immediately: what was extracted is worth keeping even
        # if every later stage fails.
        run = self._start_run(url, thresholds, report_phase)
        raw = self._store_raw(run, news, report_phase, extractor)

        report_phase("enriching", {})

        # Fetch -> check -> entities (2026-11-17): the article-level entity
        # pass waits for the check (_entities_if_verified). Each claim's
        # sentence still has its own, which the search needs.
        article = self.enrichment_pipeline.process(news, thresholds, article_entities=False)

        topics = [topic.model_dump() for topic in (article.topics or [])]
        sentiment = self._build_sentiment(article)
        quality = self._build_quality(article)

        report_phase("enriched", {
            "title": article.title,
            "keywords": article.keywords,
            "entities": article.entities,
            "topics": topics,
            "sentiment": sentiment,
            "quality": quality,
        })

        # Layer 2, before fact-checking: the enrichment (metadata,
        # embedding) is durable from here on, so a SearXNG outage or an
        # LLM timeout during verification no longer throws away the whole
        # NLP pass.
        processed = self._store_processed(run, raw, article, report_phase)

        report = self._check(
            article, report_phase, thresholds, verify=verify, remember=remember,
            published_story=published_story, written_from=written_from,
        )

        article = self._entities_if_verified(
            article, report, report_phase, thresholds,
            unchecked_entities or published_story,
            reason="published" if published_story else "import",
        )

        # Layer 3, and the report attached back onto layer 2 - with the
        # entities, when the check let them be extracted.
        storage = self._store_verified(
            run, raw, processed, article, report, report_phase
        )

        self._store_graph(run, article, report, report_phase, thresholds.edition)

        return {
            "url": url,
            "storage": storage,
            "thresholds": thresholds.model_dump(),
            "title": article.title,
            "keywords": article.keywords,
            "entities": article.entities,
            "topics": topics,
            "sentiment": sentiment,
            "quality": quality,
            "claims": self._build_claims(article, report),
            "validity": {
                "isValid": report.validation_passed,
                "isDuplicate": report.duplicate,
                # hasTopic, impactScore and impactReasons went with the
                # topic and tone gates (2026-12-10, cache schema 17).
                "reasons": report.skipped_reason.split(",") if report.skipped_reason else [],
                "failedStage": report.failed_stage,
            },
            "factCheck": {
                "overallVerdict": report.overall_verdict,
                "overallConfidence": report.overall_confidence,
                "claimsTotal": report.claims_total,
                "claimsChecked": report.claims_selected,
                "belowAnchorFloor": report.below_anchor_floor,
                # What was found, apart from how much could be checked
                # (FactChecker._coverage; cache schema 13).
                "foundVerdict": report.found_verdict,
                "claimsJudged": report.claims_judged,
                "claimsUnverified": report.claims_unverified,
                "claimsNotChecked": report.claims_not_checked,
            },
        }

    def _entities_if_verified(
        self,
        article: EnrichedArticle,
        report: FactCheckReport,
        report_phase: OnPhase,
        thresholds: PipelineThresholds,
        unchecked: bool = False,
        reason: str = "import",
    ) -> EnrichedArticle:
        """
        The article's entities, extracted only once it checked out: the
        order the newsroom asked for on 2026-11-17 (fetch -> fact-check ->
        entities -> draft -> fact-check the draft -> review -> publish).
        "Checked out" is the lake's own editorial rule
        (DataLakeRepository.is_publishable): admitted, not an import, and no
        FALSE or MISLEADING overall. A Devastating-edition article, published
        unchecked by request, passes it, as it is published. One that does
        not pass keeps no entities: nothing will be written from it.

        `unchecked`: an unverified import (services/imports/), which never
        checks out, keeps its entities all the same. Nothing is written from
        it either - never publishable, so never drafted - but its names are
        what the graph and the readers' universe join its posts by: without
        them, the import of 2026-11-20 would have none (it ran on 3 Nov,
        before this rule, with them). The newsroom's own published story
        keeps them too (`reason` "published"): it checked out before it was
        written.
        """

        if unchecked:
            report_phase("article_entities", {"reason": reason})

        elif not DataLakeRepository.is_publishable(report):
            report_phase("article_entities_skipped", {"reason": "not_verified", "verdict": report.overall_verdict})
            return article

        else:
            report_phase("article_entities", {})

        try:
            entities = self.enrichment_pipeline.entities_of(article.body, thresholds)
        except Exception:  # noqa: BLE001 - one weak signal, never the analysis
            logger.warning("Extracting the entities of %s failed", article.url, exc_info=True)
            report_phase("article_entities_skipped", {"reason": "failed"})
            return article

        report_phase("article_entities_extracted", {"entities": entities})

        return article.model_copy(update={"entities": entities})

    def _check(
        self,
        article: EnrichedArticle,
        report_phase: OnPhase,
        thresholds: PipelineThresholds,
        verify: bool = True,
        remember: bool = True,
        published_story: bool = False,
        written_from: str | None = None,
    ) -> FactCheckReport:
        """
        Admission (the duplicate check), then - only for an admitted
        article - the fact-check.

        The report keeps admission's finding (`duplicate`: the lake stores
        it, the response's `validity` block reads it), so the two modules'
        results are joined into it here rather than either module knowing
        about the other.
        """

        # The newsroom's own published story (2026-12-10): chosen, checked
        # twice and approved before it went out, so there is nothing to
        # admit and nothing to check again. Admission would only record
        # noise - its duplicate search finds the very article the story was
        # written from - and the story is never remembered: in the corpus it
        # would be evidence for the articles it cites.
        if published_story:
            report_phase("fact_check_skipped", {"reason": "published", "writtenFrom": written_from})
            report = self._unchecked(article, "published")
            report.written_from = written_from
            return report

        # Brought in to be compared on or shown, not checked: an export's or
        # the site's posts, the news the pipeline proposes. Admission is not
        # asked (since 2026-12-10): it would decide nothing, and its
        # duplicate search would only find the article a post was written
        # from. Never remembered either: its own check, if any, comes later.
        if not verify:
            report_phase("fact_check_skipped", {"reason": "import"})
            return self._unchecked(article, "import")

        if self.admission is None:

            return self.fact_checker.run(
                article,
                on_phase=report_phase,
                thresholds=thresholds,
            )

        admission = self.admission.admit(article, thresholds, on_phase=report_phase)

        if not admission.passed:
            return self._rejected(article, admission)

        # The Devastating edition is not fact-checked: the person running it
        # asked, on 2026-10-30, to publish its stories as their outlets
        # report them (docs/decisions/editions.md). An admitted article goes
        # straight to storage - no claim selection, search or model - and
        # is stored as checked by nobody: no verdicts, every claim
        # unselected, UNVERIFIED overall, so the reader says "Not checked"
        # rather than anything a check would.
        if thresholds.edition == "devastating":
            report_phase("fact_check_skipped", {"reason": "edition", "edition": thresholds.edition})
            report = self._unchecked(article)
        else:
            report = self.fact_checker.run(
                article,
                on_phase=report_phase,
                thresholds=thresholds,
            )

        # Only now, after its own claims were checked: stored earlier, the
        # article would be found as internal evidence for itself.
        if remember:
            self.admission.remember(article)

        return report.model_copy(update={"duplicate": admission.duplicate})

    @staticmethod
    def _unchecked(article: EnrichedArticle, reason: str = "edition") -> FactCheckReport:
        """
        An admitted article no one checked, with no verdict of ours on any
        claim: publishable for the Devastating edition, never for an import
        or the newsroom's own published story (DataLakeRepository._is_publishable).
        """

        return FactCheckReport(
            article_id=article.id,
            validation_passed=True,
            fact_check_skipped=reason,
            claims_total=len(article.claims or []),
            claims_selected=0,
            overall_verdict=Verdict.UNVERIFIED,
            overall_confidence=0.0,
        )

    @staticmethod
    def _rejected(article: EnrichedArticle, admission: AdmissionResult) -> FactCheckReport:

        return FactCheckReport(
            article_id=article.id,
            validation_passed=False,
            skipped_reason=admission.reason,
            duplicate=admission.duplicate,
            failed_stage=PipelineStage.ADMISSION_FILTER,
            claims_total=len(article.claims or []),
            claims_selected=0,
        )

    # ------------------------------------------------------------------
    # Storage
    #
    # One write per stage, as that stage completes, rather than one write
    # of everything at the end:
    #
    #   extract  -> raw/
    #   enrich   -> processed/          (metadata + embedding)
    #   verify   -> exploitation/       (+ the report back onto processed)
    #
    # Every one of these is fail-soft and independent. Storage is a side
    # effect of analysis: a full disk must not discard a result that
    # already cost a scrape, an enrichment and one LLM call per claim.
    # Each failure is reported as its own phase event and logged, so it
    # is visible rather than silent, and a failure at one layer does not
    # stop the next from being written (the later record simply loses its
    # parent link).
    # ------------------------------------------------------------------

    def _start_run(
        self,
        url: str,
        thresholds: PipelineThresholds,
        report_phase: OnPhase,
    ) -> RunContext | None:

        if self.lake is None:
            return None

        try:
            return self.lake.start_run(url, thresholds)
        except Exception as exc:
            logger.warning("Could not start a lake run for %s", url, exc_info=True)
            report_phase("store_failed", {"layer": None, "error": str(exc)})
            return None

    def _store_raw(
        self,
        run: RunContext | None,
        news: News,
        report_phase: OnPhase,
        extractor: str | None = None,
    ) -> RawRecord | None:

        # Who produced the text: the cascade's default unless told, as for a
        # file's own text ("wordpress_export"), which nothing extracted.
        return self._store(
            run,
            DataLayer.RAW,
            report_phase,
            lambda: self.lake.persist_raw(run, news, extractor=extractor) if extractor else self.lake.persist_raw(run, news),
        )

    def _store_processed(
        self,
        run: RunContext | None,
        raw: RawRecord | None,
        article: EnrichedArticle,
        report_phase: OnPhase,
    ) -> ProcessedRecord | None:

        return self._store(
            run,
            DataLayer.PROCESSED,
            report_phase,
            lambda: self.lake.persist_processed(run, article, parent=raw),
        )

    def _store_verified(
        self,
        run: RunContext | None,
        raw: RawRecord | None,
        processed: ProcessedRecord | None,
        article: EnrichedArticle,
        report: FactCheckReport,
        report_phase: OnPhase,
    ) -> dict | None:
        """
        The verification stage's write. Two records, not one: the flat
        serving document in exploitation/, and the processed record
        rewritten with the report attached so the evidence and the
        rejected candidates - far too bulky for a serving document - stay
        in the layer meant to hold them.
        """

        # No lake configured at all -> no storage section in the result.
        # A lake that failed to open a run is a different thing, and must
        # not look like "storage is switched off": say so explicitly.
        if self.lake is None:
            return None

        if run is None:
            return {
                "persisted": False,
                "error": "Could not start a storage run; see the store_failed event.",
                "records": {layer.value: None for layer in DataLayer},
            }

        processed = self._store(
            run,
            DataLayer.PROCESSED,
            report_phase,
            lambda: self.lake.persist_processed(
                run, article, parent=raw, report=report
            ),
        ) or processed

        exploitation = self._store(
            run,
            DataLayer.EXPLOITATION,
            report_phase,
            lambda: self.lake.persist_exploitation(
                run, article, report=report, parent=processed
            ),
        )

        records = {
            DataLayer.RAW.value: raw.record_id if raw else None,
            DataLayer.PROCESSED.value: processed.record_id if processed else None,
            DataLayer.EXPLOITATION.value: (
                exploitation.record_id if exploitation else None
            ),
        }

        storage = {
            "persisted": all(records.values()),
            "runId": run.run_id,
            "contentHash": content_hash(article.body),
            "publishable": exploitation.publishable if exploitation else False,
            "records": records,
        }

        report_phase("stored", storage)

        return storage

    def _store(
        self,
        run: RunContext | None,
        layer: DataLayer,
        report_phase: OnPhase,
        write,
    ):

        if run is None or self.lake is None:
            return None

        report_phase("storing", {"layer": layer.value})

        try:
            record = write()
        except Exception as exc:
            logger.warning(
                "Failed to write the %s layer for run %s",
                layer.value,
                run.run_id,
                exc_info=True,
            )
            report_phase("store_failed", {"layer": layer.value, "error": str(exc)})
            return None

        report_phase(
            "stored_layer",
            {"layer": layer.value, "recordId": record.record_id},
        )

        return record

    def _store_graph(
        self,
        run: RunContext | None,
        article: EnrichedArticle,
        report: FactCheckReport,
        report_phase: OnPhase,
        edition: str = "positive",
    ) -> None:
        """
        The article, its entities, topics, claims, verdicts and evidence,
        into Neo4j (src/services/graph/) - its edition's graph: a
        Devastating analysis goes into that edition's own database or
        none, never the positive one (docs/decisions/editions.md). Last, after the lake: the lake is
        the record, the graph is a view of it that GraphSync can rebuild -
        so a Neo4j outage is reported and skipped, never fatal, and never
        in the way of the lake write.

        Rejected articles are written too: what they mention and what they
        are about is real, and `admitted: false` on the node says the rest.
        """

        graph = self.devastating_graph if edition == "devastating" else self.graph

        if graph is None:
            return

        report_phase("graph_storing", {})

        try:
            summary = graph.write_analysis(
                article,
                report,
                run_id=run.run_id if run else None,
            )
        except Exception as exc:
            logger.warning("Could not write %s into the graph", article.url, exc_info=True)
            report_phase("graph_failed", {"error": str(exc)})
            return

        report_phase("graph_stored", summary)

    @staticmethod
    def _build_sentiment(article: EnrichedArticle) -> dict:

        sentiment = article.sentiment

        return {
            "label": sentiment.label,
            "positive": sentiment.positive,
            "neutral": sentiment.neutral,
            "negative": sentiment.negative,
            "polarity": sentiment.polarity,
            "subjectivity": sentiment.subjectivity,
            "confidence": sentiment.confidence,
            "emotionalIntensity": sentiment.emotional_intensity,
        }

    @staticmethod
    def _build_quality(article: EnrichedArticle) -> dict:

        quality = article.quality

        return {
            "readability": quality.readability,
            "objectivity": quality.objectivity,
            "constructiveness": quality.constructiveness,
            "inspirationalScore": quality.inspirational_score,
            "hopefulness": quality.hopefulness,
            "societalImpact": quality.societal_impact,
            "novelty": quality.novelty,
        }

    def _build_claims(
        self,
        article: EnrichedArticle,
        report: FactCheckReport,
    ) -> list[dict]:

        if not report.validation_passed:

            # The article never got past admission (a duplicate), so nothing
            # was selected or checked - show the raw extracted claims,
            # all tagged as having failed at that first gate.
            return [
                {
                    "text": claim.text,
                    "confidence": claim.confidence,
                    "verdict": None,
                    "explanation": None,
                    "evidenceCount": 0,
                    "evidence": [],
                    "rejectedSources": [],
                    "reachedStage": PipelineStage.ADMISSION_FILTER,
                    "stageNote": report.skipped_reason,
                    "rawVerdict": None,
                    "rawConfidence": None,
                    "agreements": [],
                    "discrepancies": [],
                    "independentDomains": 0,
                    "llmUnreachable": False,
                    "searchUnavailable": False,
                    "secondLook": None,
                    "restatement": None,
                    "questionPlan": None,
                }
                for claim in (article.claims or [])
            ]

        checks = sorted(
            report.claim_checks,
            key=lambda check: _VERDICT_SEVERITY[check.verdict],
            reverse=True,
        )

        checked = [
            {
                "text": check.claim,
                "confidence": check.confidence,
                "verdict": check.verdict,
                "explanation": check.explanation,
                "evidenceCount": check.evidence_count,
                "evidence": self._build_evidence(check),
                "rejectedSources": self._build_rejected_sources(check.rejected_sources),
                "reachedStage": check.reached_stage,
                "stageNote": check.stage_note,
                "rawVerdict": check.raw_verdict,
                "rawConfidence": check.raw_confidence,
                "agreements": check.agreements,
                "discrepancies": check.discrepancies,
                "independentDomains": check.independent_domains,
                "llmUnreachable": check.llm_unreachable,
                "searchUnavailable": check.search_unavailable,
                # The first verdict, when a second look replaced it.
                "secondLook": self._build_second_look(check),
                # What the sentence was checked as, when it was restated.
                "restatement": check.restatement.model_dump() if check.restatement else None,
                # The questions it was searched by, under QUERY_PLAN=questions.
                "questionPlan": check.question_plan.model_dump() if check.question_plan else None,
            }
            for check in checks
        ]

        unselected = [
            {
                "text": rejected.text,
                "confidence": rejected.confidence,
                "verdict": None,
                "explanation": None,
                "evidenceCount": 0,
                "evidence": [],
                "rejectedSources": [],
                "reachedStage": PipelineStage.CLAIM_SELECTION,
                "stageNote": rejected.reason,
                "rawVerdict": None,
                "rawConfidence": None,
                "agreements": [],
                "discrepancies": [],
                "independentDomains": 0,
                "llmUnreachable": False,
                "searchUnavailable": False,
                "secondLook": None,
            }
            for rejected in report.unselected_claims
        ]

        return checked + unselected

    @staticmethod
    def _build_second_look(check: FactCheck) -> dict | None:

        trace = check.second_look

        if trace is None:
            return None

        return {
            "trigger": trace.trigger,
            "firstVerdict": trace.first_verdict,
            "firstConfidence": trace.first_confidence,
            "firstExplanation": trace.first_explanation,
            "queries": trace.queries,
            "newEvidence": trace.new_evidence,
            "searchUnavailable": trace.search_unavailable,
        }

    @staticmethod
    def _build_evidence(check: FactCheck) -> list[dict]:

        cited = set(check.cited_evidence_indices)

        return [
            {
                "url": item.url,
                "title": item.title,
                "origin": item.origin,
                "relevanceScore": item.relevance_score,
                "sourceReliability": item.source_reliability,
                "publishedAt": item.published_at,
                "cited": index in cited,
                "domain": item.domain,
                "engines": item.engines,
                "foundBy": item.found_by,
                "fusionScore": item.fusion_score,
                # The arithmetic behind relevanceScore, so the UI can say
                # why this source outranked the next one instead of just
                # showing that it did.
                "semanticScore": item.semantic_score,
                "lexicalScore": item.lexical_score,
                # Whether this source addresses the claim at all, as
                # opposed to how highly it ranks among those that do.
                "pertinenceScore": item.pertinence_score,
                "recencyScore": item.recency_score,
                "reliabilityScore": item.reliability_score,
                "reliabilityKnown": item.reliability_known,
                "stance": item.stance,
                "quote": item.quote,
            }
            for index, item in enumerate(check.evidence)
        ]

    @staticmethod
    def _build_rejected_sources(sources: list[RejectedEvidence]) -> list[dict]:

        return [
            {
                "url": source.url,
                "title": source.title,
                "origin": source.origin,
                "stage": source.stage,
                "reason": source.reason,
                "score": source.score,
            }
            for source in sources
        ]
