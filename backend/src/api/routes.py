import json
import secrets
from logging import getLogger
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Query, Request, Response
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field, model_validator

from src.container import (
    get_analysis_service,
    get_claim_service,
    get_datalake_repository,
    get_enrichment_service,
    get_graph_reader,
    get_graph_writer,
    get_ingestion_service,
    get_reader_index,
    get_selection_service,
    get_source_check_service,
    get_job_queue,
    get_source_probe,
    get_text_corrector,
    get_trend_service,
    get_site_sync,
    get_news_sync,
    get_wordpress_import,
    job_store,
)
from src.config.editions import DEFAULT_EDITION, Edition, known_edition
from src.config.settings import settings
from src.config.thresholds import PipelineThresholds, ThresholdOverrides
from src.models.core.job import JobStatus
from src.models.storage.lineage import DataLayer
from src.services.enrichment_service import NothingToEnrich
from src.services.health import default_checks, run_checks
from src.services.imports.wordpress import Export, Post
from src.services.selection.ai_selector import AI_PICKS_PER_TOPIC
from src.services.job_runner import run_analysis_job
from src.services.run_metrics import run_metrics
from src.services.scraper.article_stats import article_stats_cache
from src.services.scraper.request_stats import request_stats

logger = getLogger(__name__)

router = APIRouter()


@router.get("/healthz")
def healthz(response: Response):
    """
    200 when every dependency an analysis needs answers, 503 naming the
    ones that do not (src/services/health.py). For an uptime monitor -
    the container's own healthcheck asks only whether uvicorn is up.
    Unauthenticated, so it says which dependency failed and how, never
    the error text.
    """

    report = run_checks(health_checks())

    if not report["ok"]:
        response.status_code = 503

    return report


# Swapped by the tests, which have none of these services.
health_checks = default_checks


@router.get("/metrics", response_class=PlainTextResponse)
def metrics():
    """
    This process's analysis runs as Prometheus counters: runs by outcome,
    time per pipeline stage, verdicts, and web searches that came back
    empty or failed (src/services/run_metrics.py). Unauthenticated, like
    most /metrics endpoints - it holds counts and durations, no URLs or
    claims - but not meant for the public internet either: in production
    the backend listens on loopback only (docker-compose.prod.yml).
    """

    return PlainTextResponse(
        run_metrics.render(), media_type="text/plain; version=0.0.4; charset=utf-8"
    )


def require_storage_key(x_api_key: str | None = Header(default=None)) -> None:
    """
    The API key. Named for what it first guarded - /storage/*, which
    returns whole article bodies and the full lineage of every run - and
    since 2026-10-02 in front of every endpoint that costs CPU, can
    launch the headless browser, writes data, reaches someone else's
    server or returns what was stored. That is everything but /healthz,
    /metrics and polling a job by its id
    (tests/api/test_api_key.py::OPEN_ENDPOINTS holds the list).

    The analysis endpoints used to be left open on purpose ("the key
    guards stored content, not the ability to run an analysis"). That was
    right while only a browser on the same machine could reach them. With
    the frontend on a public address, one POST /analyze/jobs is minutes
    of the server's CPU and a request to an arbitrary site, and two of
    these can start Chromium. The frontend's server routes send the key,
    so the browser never sees it.

    Open when STORAGE_API_KEY is unset - the local-dev default, and
    src/main.py logs a warning at startup so that is never a silent
    choice. docker-compose.prod.yml refuses to start without one.
    Compared with secrets.compare_digest so a wrong key cannot be
    recovered by timing the response.
    """

    expected = settings.STORAGE_API_KEY

    if expected is None:
        return

    if not x_api_key or not secrets.compare_digest(
        x_api_key, expected.get_secret_value()
    ):
        raise HTTPException(
            status_code=401,
            detail="A valid X-API-Key header is required (STORAGE_API_KEY).",
        )


class AnalyzeRequest(BaseModel):
    urls: list[str]
    forceRefresh: bool = False

    # Per-run threshold overrides. Send only the knobs you want to
    # change; anything omitted falls back to the environment default
    # (settings.*). Out-of-range values are rejected with a 422 by
    # ThresholdOverrides rather than reaching the pipeline.
    thresholds: ThresholdOverrides | None = None


class CorrectRequest(BaseModel):
    text: str


class VerifyClaimRequest(BaseModel):
    claim: str = Field(min_length=1, max_length=2000)
    thresholds: ThresholdOverrides | None = None


class EnrichRequest(BaseModel):
    # Either may be omitted, not both. A URL is fetched with the
    # analyzer's own extractor; pasted text, when also given, wins over
    # the fetched body.
    text: str | None = None
    title: str | None = None
    url: str | None = None
    # Omit to let the pipeline detect it. "en" and "es" are the two
    # supported lexicons; anything else is scored with the English one.
    language: str | None = Field(default=None, max_length=8)
    thresholds: ThresholdOverrides | None = None

    @model_validator(mode="after")
    def _text_or_url(self):
        if not (self.text or "").strip() and not (self.url or "").strip():
            raise ValueError("Provide the article text, a URL, or both.")
        return self


def _known_groups(groups: list[str] | None, edition: str = "positive") -> list[str] | None:
    """
    Topic groups as asked for: the edition's known ones only
    (src/config/editions.py), each once, at most MAX_GROUPS.
    """

    from src.config.editions import groups_of
    from src.services.ingestion_service import MAX_GROUPS

    if groups is None:
        return None

    known = groups_of(edition)
    groups = list(dict.fromkeys(groups))
    unknown = sorted(set(groups) - set(known))

    if unknown:
        raise ValueError(f"Unknown topic group(s): {', '.join(unknown)}. Expected some of {', '.join(known)}.")

    if not 1 <= len(groups) <= MAX_GROUPS:
        raise ValueError(f"Choose between 1 and {MAX_GROUPS} topic groups.")

    return groups


def _told(edition: str) -> dict:
    """
    `edition` as a keyword, said only of the Devastating edition, so a
    service that predates the editions is called exactly as before.
    """

    return {"edition": edition} if edition != DEFAULT_EDITION else {}


class IngestRequest(BaseModel):
    # Source ids to discover from; omitted means every enabled source.
    sources: list[str] | None = None
    # Up to three topic groups (src/config/topics.py TOPIC_GROUPS): only
    # their sources are read, for their topics only. Omitted means all.
    groups: list[str] | None = None
    # New articles queued per source per run. Each one is a full analysis
    # (scrape, enrichment, an LLM call per claim), so the ceiling is low.
    perSource: int = Field(default=3, ge=1, le=20)
    forceRefresh: bool = False
    thresholds: ThresholdOverrides | None = None

    @model_validator(mode="after")
    def _groups(self):
        self.groups = _known_groups(self.groups)
        return self


def _trending_groups(groups: list[str] | None, edition: str = "positive") -> list[str]:
    """
    A trending round's groups: none is fine - the trends decide what is
    found, and groups only order what fits them first - and otherwise
    known ones, each once, at most MAX_GROUPS. Trending does not count
    towards them.
    """

    return _known_groups(groups, edition) if groups else []


class RoundRequest(BaseModel):
    # Required for a topic round, the topic-scoped way in. A trending round
    # takes none or up to three, to order what fits them first.
    groups: list[str] | None = None
    # Further limited to these source ids; omitted means every enabled
    # source of the groups.
    sources: list[str] | None = None
    # Candidates listed per source. Listing costs only the feeds; the
    # cost comes later, per article sent to analysis.
    perSource: int = Field(default=3, ge=1, le=10)
    # How many of the ranked candidates are shown, best first; the rest
    # are kept as the round's reserve (selection_service LISTED,
    # MAX_LISTED).
    listed: int = Field(default=20, ge=1, le=40)
    # How much fitting the groups weighs against positive impact in the
    # order: 0 all positive impact, 1 all topic. Omitted (None) is the
    # default, ranking.DEFAULT_TOPIC_EMPHASIS, which favours the topic.
    # A request parameter like `groups`, not a PipelineThresholds field:
    # it orders what a person reads, it judges nothing an analysis does
    # (docs/decisions/selection.md, "Positive impact or the topic").
    topicEmphasis: float | None = Field(default=None, ge=0.0, le=1.0)
    # A trending round (docs/decisions/trends.md): the candidates are the
    # articles behind what is spreading right now, not a group's sources.
    # `perSource` is then articles per trend, at most five.
    trending: bool = False
    # Trend signals to read (data/trends/*.yaml ids); omitted means every
    # enabled one, [] none (a seed alone).
    signals: list[str] | None = None
    # A hashtag, a few words, a TikTok link or a news link a person saw
    # trending. TikTok itself is never scraped (src/services/trends/seeds.py).
    seed: str | None = Field(default=None, max_length=300)
    # Also look each signal's trend up in the news (SearXNG; slower, and
    # every query is one more for engines that rate-limit). A seed is
    # always looked up.
    search: bool = False
    # Which edition the round is for (src/config/editions.py,
    # docs/decisions/editions.md): its groups, sources, screen, AI
    # question - and the edition every article queued from it is analysed
    # in. Recorded with the round.
    edition: Edition = DEFAULT_EDITION

    @model_validator(mode="after")
    def _groups(self):

        if not self.trending:

            if self.signals is not None or self.seed or self.search:
                raise ValueError("signals, seed and search belong to a trending round (trending: true).")

            if self.groups is None:
                raise ValueError("Choose between 1 and 3 topic groups, or a trending round.")

            self.groups = _known_groups(self.groups, self.edition)

            return self

        from src.services.trends.trending import MAX_PER_TREND

        if self.perSource > MAX_PER_TREND:
            raise ValueError(f"At most {MAX_PER_TREND} articles per trend.")

        self.seed = (self.seed or "").strip() or None
        self.groups = _trending_groups(self.groups, self.edition)

        return self


class AISelectionRequest(BaseModel):
    limit: int = Field(default=20, ge=1, le=20)
    # 0-10, the score a candidate needs to be picked
    # (src/services/selection/ai_selector.py DEFAULT_MIN_SCORE).
    minScore: float = Field(default=6.0, ge=0.0, le=10.0)
    # "llm" (the default) or "laya": the fine-tuned Laya decision in
    # inference/, not adopted as the default (src/services/selection/
    # laya_selector.py, data/evaluation/experiments/laya/results.md).
    scorer: Literal["llm", "laya"] = "llm"


class QueueRoundRequest(BaseModel):
    urls: list[str] = Field(min_length=1, max_length=20)
    forceRefresh: bool = False
    thresholds: ThresholdOverrides | None = None
    # Why each was sent, optional, as with a recorded choice below.
    notes: dict[str, str] | None = Field(default=None, max_length=20)
    reasons: dict[str, list[str]] | None = Field(default=None, max_length=20)


class RejectRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2000)
    # From GET /ingest/sources' `rejectReasons`; an unknown one is a 422.
    reasons: list[str] | None = Field(default=None, max_length=20)
    note: str | None = Field(default=None, max_length=2000)
    # Nothing more from this article's site, in this edition.
    site: bool = False
    # Takes the rejection back.
    undo: bool = False


class ForgetFeedbackRequest(BaseModel):
    edition: Edition = DEFAULT_EDITION
    # One of the two: a rejected article, or a blocked site.
    url: str | None = Field(default=None, max_length=2000)
    host: str | None = Field(default=None, max_length=300)

    @model_validator(mode="after")
    def one_of_the_two(self):
        if not self.url and not self.host:
            raise ValueError("Say which: the rejected article's url, or the blocked site's host.")
        return self


class PersonSelectionRequest(BaseModel):
    # At most five (selection_service.COMPARED), checked by the service so
    # the message says why; this bound only keeps the body small.
    urls: list[str] = Field(min_length=1, max_length=20)
    # url -> why this one, optional; cut to NOTE_CHARS by the service.
    notes: dict[str, str] | None = Field(default=None, max_length=20)
    # url -> the reasons given for it, from GET /ingest/sources' `pickReasons`
    # (src/services/selection/reasons.py); an unknown one is a 422.
    reasons: dict[str, list[str]] | None = Field(default=None, max_length=20)


class SourceCheckRequest(BaseModel):
    # Source ids to check; omitted means every configured source,
    # disabled ones included.
    sources: list[str] | None = None
    # Sample articles extracted per source. Nothing is analysed, so this
    # costs one to two requests per article - kept low all the same,
    # they are other people's servers.
    perSource: int = Field(default=2, ge=1, le=5)


class ProbeRequest(BaseModel):
    # Source ids to probe; omitted means every enabled source.
    sources: list[str] | None = None
    # Articles extracted per source. Cheap next to an ingestion (no
    # enrichment, no LLM), but each is still a request to someone else's
    # server.
    perSource: int = Field(default=5, ge=0, le=20)


class CreateAnalysisJobRequest(BaseModel):
    url: str
    forceRefresh: bool = False
    thresholds: ThresholdOverrides | None = None


class CreateAnalysisJobsBatchRequest(BaseModel):
    urls: list[str]
    forceRefresh: bool = False
    thresholds: ThresholdOverrides | None = None


@router.post("/analyze", dependencies=[Depends(require_storage_key)])
def analyze(request: AnalyzeRequest):

    try:
        service = get_analysis_service()
    except Exception as exc:
        return {
            "results": [
                {"url": url, "error": f"Analysis service unavailable: {exc}"}
                for url in request.urls
            ]
        }

    thresholds = PipelineThresholds.resolve(request.thresholds)

    results = []

    for url in request.urls:

        # Per URL, not per batch. AnalysisService only catches extraction
        # failures internally; anything raised later (enrichment, the
        # fact-checker, storage) propagated out of the whole request, so
        # one unusual URL discarded the completed results for every other
        # URL in the same call.
        try:
            results.append(
                service.analyze(
                    url,
                    force_refresh=request.forceRefresh,
                    thresholds=thresholds,
                )
            )
        except Exception as exc:
            logger.warning("Analysis failed for %s", url, exc_info=True)
            results.append({"url": url, "error": f"Analysis failed: {exc}"})

    return {"results": results}


def _start_job(
    url: str,
    force_refresh: bool,
    thresholds: PipelineThresholds,
    purpose: str = "article",
) -> tuple[str, bool]:
    """
    Shared by the single and batch job routes: dedupes onto any job
    already in flight for this URL in this edition, otherwise creates
    one and submits it to the bounded job queue (see src/services/job_queue.py).
    Returns (jobId, reused).
    """

    job, reused = job_store.get_or_create(url, edition=thresholds.edition)

    if not reused:
        get_job_queue().submit(
            run_analysis_job,
            job_store,
            get_analysis_service,  # factory, not called here - see job_runner.py
            job.job_id,
            url,
            force_refresh,
            thresholds,
            purpose,
        )

    return job.job_id, reused


@router.post("/analyze/jobs", status_code=202, dependencies=[Depends(require_storage_key)])
def create_analysis_job(request: CreateAnalysisJobRequest):
    """
    Starts an analysis run on the bounded job queue and returns
    immediately with a job id. Poll GET /analyze/jobs/{jobId} (e.g. every
    1s) to follow its progress phase by phase instead of blocking on one
    long request. A second call for a URL already in flight reuses that
    job instead of starting a duplicate run.
    """

    # Resolved here, on the request thread, so an out-of-range override
    # is a 422 on the POST rather than a job that starts and then fails.
    thresholds = PipelineThresholds.resolve(request.thresholds)

    job_id, _ = _start_job(request.url, request.forceRefresh, thresholds)

    return {"jobId": job_id}


@router.post("/analyze/jobs/batch", status_code=202, dependencies=[Depends(require_storage_key)])
def create_analysis_jobs_batch(request: CreateAnalysisJobsBatchRequest):
    """
    Bulk form of POST /analyze/jobs: submits every URL onto the same
    bounded job queue and returns a job id per URL, in input order, so a
    client can poll them (individually, or via GET /analyze/jobs/batch)
    as a single parallel workflow instead of one request per URL.

    Duplicate URLs in the same batch - or a URL already in flight from an
    earlier call - reuse the existing job's id rather than running the
    pipeline twice for it; the response still carries one entry per input
    URL so the caller can see which ones were deduped.
    """

    thresholds = PipelineThresholds.resolve(request.thresholds)

    jobs = [
        {"url": url, "jobId": _start_job(url, request.forceRefresh, thresholds)[0]}
        for url in request.urls
    ]

    return {"jobs": jobs}


def _job_view(job, with_events: bool = True, with_result: bool = True) -> dict:
    return {
        "jobId": job.job_id,
        "url": job.url,
        "kind": job.kind,
        "status": job.status,
        "events": [
            {"phase": event.phase, "data": event.data, "at": event.at}
            for event in job.events
        ] if with_events else [],
        "eventCount": len(job.events),
        "result": job.result if with_result else None,
        "error": job.error,
        "createdAt": job.created_at,
        "updatedAt": job.updated_at,
    }


@router.get("/analyze/jobs", dependencies=[Depends(require_storage_key)])
def list_analysis_jobs(limit: int = Query(default=20, ge=1, le=100)):
    """
    What is running now and what ran recently, for a second screen that
    wants to watch verification happen without having started it.

    Active jobs come first and carry every event, so the viewer can draw
    the searches, sources and ratings as they arrive. Finished jobs are
    summarised without their events or their result (a long run is
    hundreds of KB, and this is polled every second) - fetch one by id for
    the full record. Only jobs this process holds are listed; earlier runs
    stay readable by id from the journal.

    Behind the same optional key as /storage/*: a job id used to be a
    capability nobody could guess, and this lists every one of them along
    with the URLs and claims people submitted.
    """

    return {
        "jobs": [
            _job_view(
                job,
                with_events=job.status in (JobStatus.QUEUED, JobStatus.RUNNING),
                with_result=False,
            )
            for job in job_store.list(limit)
        ]
    }


@router.get("/analyze/jobs/batch")
def get_analysis_jobs_batch(ids: str):
    """
    Polls several jobs in one round trip: ids is a comma-separated list
    of job ids, as returned by POST /analyze/jobs/batch. Unknown ids
    come back as {"status": "not_found"} entries rather than failing the
    whole request - a batch is expected to still have jobs in flight
    while others have already been polled to completion elsewhere.
    """

    job_ids = [job_id for job_id in ids.split(",") if job_id]

    results = []

    for job_id in job_ids:
        job = job_store.get(job_id)
        if job is None:
            results.append({"jobId": job_id, "status": "not_found"})
        else:
            results.append(_job_view(job))

    return {"jobs": results}


@router.get("/analyze/jobs/{job_id}")
def get_analysis_job(job_id: str):
    """
    One job, every event and its result. Open, like the batch poll above,
    while everything that starts a job takes the key: a job id is a
    uuid4 nobody can guess, handed only to whoever started the job, and
    reading one costs a dictionary lookup. The listing that would
    enumerate them (GET /analyze/jobs) is behind the key. The frontend
    sends the key here anyway, so closing this is a backend-only change.
    """

    job = job_store.get(job_id)

    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")

    return _job_view(job)


@router.post("/correct", dependencies=[Depends(require_storage_key)])
def correct(request: CorrectRequest):

    return get_text_corrector().correct(request.text)


@router.post("/verify-claim", dependencies=[Depends(require_storage_key)])
def verify_claim(request: VerifyClaimRequest):
    """
    Verify one claim on its own - no article, no scraping.

    Runs the article pipeline's verification stage unchanged (evidence
    retrieval -> ranking -> LLM -> confidence recalibration), so a claim
    checked here gets the same verdict it would get inside a full run.
    The article-level gates (topic relevance, positive impact, duplicate
    detection, claim selection) do not apply and are skipped: they judge
    an article, and a bare claim is not one.

    Synchronous, like POST /analyze: it still costs a live search plus
    one LLM call, but only one, so it does not need the job machinery.
    """

    thresholds = PipelineThresholds.resolve(request.thresholds)

    try:
        service = get_claim_service()
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Claim verification unavailable: {exc}",
        )

    # Registered as a job so a second screen can watch the verification
    # and the journal keeps it, even though this request still answers
    # synchronously.
    job = job_store.create(request.claim, kind="claim")

    def on_phase(phase: str, data: dict) -> None:

        if phase == "done":
            job_store.complete(job.job_id, data)
        else:
            job_store.add_event(job.job_id, phase, data)

    try:
        return service.verify(request.claim, on_phase=on_phase, thresholds=thresholds)
    except Exception as exc:
        job_store.fail(job.job_id, str(exc))
        raise


@router.post("/enrich", dependencies=[Depends(require_storage_key)])
def enrich(request: EnrichRequest):
    """
    Run only the NLP enrichment stage over supplied text: keywords,
    entities, topics, claims, sentiment, quality and the embedding.

    Reuses NewsEnrichmentPipeline exactly as the article pipeline does,
    so the output matches what a full run would derive from the same
    text. With a `url`, the page is first fetched with the analyzer's
    extractor and `extraction` reports the title, author, date and body
    it produced. Nothing is stored - this is for inspecting and tuning
    ("what would the pipeline make of this, at these thresholds?"), not
    for ingesting articles.
    """

    thresholds = PipelineThresholds.resolve(request.thresholds)

    try:
        service = get_enrichment_service()
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Enrichment unavailable: {exc}",
        )

    try:
        return service.enrich(
            request.text,
            title=request.title,
            url=request.url,
            language=request.language,
            thresholds=thresholds,
        )
    except NothingToEnrich as exc:
        raise HTTPException(status_code=422, detail=str(exc))

# ---------------------------------------------------------------------
# Ingestion
# ---------------------------------------------------------------------


@router.get("/ingest/sources", dependencies=[Depends(require_storage_key)])
def ingestion_sources(edition: Edition = Query(default=DEFAULT_EDITION)):
    """
    The enabled configured sources, and the report of the last run; the
    groups, sources and signals are `edition`'s (src/config/editions.py).
    """

    from src.config.editions import EDITION_NAMES, EDITIONS, group_names_of, groups_of, topics_of
    from src.services.ingestion_service import MAX_GROUPS
    from src.services.selection.ranking import DEFAULT_TOPIC_EMPHASIS
    from src.services.selection.reasons import reasons_for, reject_reasons_for
    from src.services.selection.selection_service import COMPARED, LISTED, MAX_LISTED, MAX_SELECTED, TRENDING_MAX
    from src.services.trends.trending import MAX_ARTICLE_AGE, MAX_PER_TREND, MAX_TREND_AGE, PER_TREND

    service = get_ingestion_service()
    devastating = edition == "devastating"
    # The edition's own sources: one read only for the other edition is
    # not offered (NewsSource.groups_in).
    sources = service.sources_for(edition=edition)
    topics_by_id = topics_of(edition)

    return {
        "edition": edition,
        "editions": [{"id": known, "name": EDITION_NAMES[known]} for known in EDITIONS],
        "sources": [
            {
                "id": source.id,
                "name": source.name,
                "language": source.language,
                "rssUrl": str(source.rss_url) if source.rss_url else None,
                "requiresJavascript": source.requires_javascript,
                "groups": source.groups_in(edition),
            }
            for source in sources
        ],
        "groups": [
            {
                "id": group,
                "name": group_names_of(edition)[group],
                "topics": [{"id": topic, "name": topics_by_id[topic].name} for topic in topics],
                "sources": sum(1 for source in sources if group in source.groups_in(edition)),
            }
            for group, topics in groups_of(edition).items()
        ],
        "maxGroups": MAX_GROUPS,
        "maxSelected": MAX_SELECTED,
        # The most a person records, and the AI picks, to compare the two.
        "compared": COMPARED,
        # Why a person may say they chose a story, in this edition (several at once).
        "pickReasons": [reason.to_dict() for reason in reasons_for(edition)],
        # And why a story is not for us (selection/feedback.py learns from those).
        "rejectReasons": [reason.to_dict() for reason in reject_reasons_for(edition)],
        "listed": LISTED,
        "maxListed": MAX_LISTED,
        # Where /discover's positive-impact-or-topic control starts: one
        # definition, the backend's.
        "topicEmphasis": DEFAULT_TOPIC_EMPHASIS,
        # The trending lens: its signals and limits (docs/decisions/trends.md).
        "signals": [
            {
                "id": signal.id,
                "name": signal.name,
                "kind": signal.kind,
                "language": signal.language,
                "country": signal.country,
                "positive": signal.positive,
                "devastating": signal.devastating,
            }
            for signal in get_trend_service().signals_for(edition=edition)
        ],
        "trending": {
            "perTrend": PER_TREND,
            "maxPerTrend": MAX_PER_TREND,
            "maxTrendAgeHours": int(MAX_TREND_AGE.total_seconds() // 3600),
            "maxArticleAgeDays": MAX_ARTICLE_AGE.days,
            # The most a trending round keeps, whatever its groups: no "more".
            "maxCandidates": TRENDING_MAX,
        },
        "lastRun": service.last_run,
    }


@router.post("/ingest", dependencies=[Depends(require_storage_key)])
def ingest(request: IngestRequest):
    """
    Discovers article URLs from the configured sources and queues every
    new one (not already in the lake) as an analysis job, up to
    `perSource` per source. Returns once discovery is done; the jobs run
    on the bounded queue and show on /live.

    Behind the storage key: one call can start dozens of full analyses,
    each costing a scrape, an enrichment and an LLM call per claim.
    """

    thresholds = PipelineThresholds.resolve(request.thresholds)

    service = get_ingestion_service()

    unknown = sorted(
        set(request.sources or []) - {source.id for source in service.enabled_sources()}
    )

    if unknown:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown or disabled sources: {', '.join(unknown)}",
        )

    return service.run(
        start_job=lambda url: _start_job(
            url, request.forceRefresh, thresholds, purpose="ingestion"
        ),
        source_ids=request.sources,
        per_source=request.perSource,
        groups=request.groups,
    )


# ---------------------------------------------------------------------
# Candidate rounds: discover -> choose up to 20 (a person or the AI) ->
# analyse. src/services/selection/.
# ---------------------------------------------------------------------

# Round ids are minted by SelectionService: 16 hex characters.
ROUND_ID = Path(pattern=r"^[0-9a-f]{16}$")


def _unknown_sources(source_ids: list[str] | None) -> list[str]:

    return sorted(
        set(source_ids or []) - {source.id for source in get_ingestion_service().enabled_sources()}
    )


@router.post("/ingest/rounds", dependencies=[Depends(require_storage_key)])
def create_round(request: RoundRequest):
    """
    Lists the new articles from the sources of up to three topic groups,
    with each one's feed title and summary, best first: the first
    `listed` are shown, the rest kept as the round's reserve. Reads feeds
    and section pages only: nothing is fetched or analysed until a
    selection is queued. `topicEmphasis` (0-1) weighs fitting the groups
    against positive impact in that order; the round records it.
    """

    from src.services.selection.selection_service import InvalidSelection
    from src.services.trends.seeds import SeedError

    unknown = _unknown_sources(request.sources)

    if unknown:
        raise HTTPException(status_code=422, detail=f"Unknown or disabled sources: {', '.join(unknown)}")

    if not request.trending:
        return get_selection_service().create_round(
            request.groups, request.sources, request.perSource, request.listed,
            topic_emphasis=request.topicEmphasis,
            **_told(request.edition),
        )

    known_signals = {signal.id for signal in get_trend_service().signals_for(edition=request.edition)}
    strangers = sorted(set(request.signals or []) - known_signals)

    if strangers:
        raise HTTPException(status_code=422, detail=f"Unknown or disabled trend signals: {', '.join(strangers)}")

    if request.signals == [] and not request.seed:
        raise HTTPException(status_code=422, detail="A trending round needs a signal to read or a seed to search for.")

    try:
        return get_selection_service().create_round(
            request.groups, None, request.perSource, request.listed,
            topic_emphasis=request.topicEmphasis,
            trending=True, signal_ids=request.signals, seed=request.seed, search=request.search,
            **_told(request.edition),
        )
    except (SeedError, InvalidSelection) as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.get("/ingest/rounds", dependencies=[Depends(require_storage_key)])
def list_rounds(limit: int = Query(default=20, ge=1, le=200)):
    """The newest rounds, summarised."""

    return {"rounds": get_selection_service().list(limit)}


@router.get("/ingest/rounds/{round_id}", dependencies=[Depends(require_storage_key)])
def get_round(round_id: str = ROUND_ID):
    """A round in full: candidates, the AI selection (polled while it runs), what was queued."""

    from src.services.selection.selection_service import RoundNotFound

    try:
        return get_selection_service().get(round_id)
    except RoundNotFound:
        raise HTTPException(status_code=404, detail="No such round.")


@router.post("/ingest/rounds/{round_id}/more", dependencies=[Depends(require_storage_key)])
def show_more_of_round(round_id: str = ROUND_ID):
    """
    Shows the next of the round's ranked candidates, up to forty in all.
    Nothing is discovered again. 409 while its AI selection runs.
    """

    from src.services.selection.selection_service import InvalidSelection, RoundNotFound, SelectionBusy

    try:
        return get_selection_service().show_more(round_id)
    except RoundNotFound:
        raise HTTPException(status_code=404, detail="No such round.")
    except SelectionBusy:
        raise HTTPException(status_code=409, detail="The AI is reading this round's list; wait until it is done.")
    except InvalidSelection as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.post("/ingest/rounds/{round_id}/ai-selection", status_code=202, dependencies=[Depends(require_storage_key)])
def start_ai_selection(request: AISelectionRequest, round_id: str = ROUND_ID):
    """
    The LLM scores every candidate from its title and summary and picks
    up to `limit`, in the background - poll GET /ingest/rounds/{id}. One
    at a time: 409 while another runs. `scorer: "laya"` scores with the
    fine-tuned Laya decision instead (inference/, seconds, no LLM).
    """

    from src.services.selection.selection_service import InvalidSelection, RoundNotFound, SelectionBusy

    try:
        return get_selection_service().start_ai_selection(round_id, request.limit, request.minScore, request.scorer)
    except RoundNotFound:
        raise HTTPException(status_code=404, detail="No such round.")
    except SelectionBusy:
        raise HTTPException(status_code=409, detail="An AI selection is already running.")
    except InvalidSelection as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.post("/ingest/rounds/{round_id}/person-selection", dependencies=[Depends(require_storage_key)])
def record_person_selection(request: PersonSelectionRequest, round_id: str = ROUND_ID):
    """
    Records a person's own choice of at most five of the round's shown
    candidates, with a note per pick if they like, to compare with the
    AI's five (docs/decisions/selection.md, "The person against the AI").
    Once per round; blind when no AI proposal had been made. Nothing is
    sent to analysis. 409 while the AI reads the round. The photos of the
    picks are copied beside the round before it answers.
    """

    from src.services.selection.selection_service import InvalidSelection, RoundNotFound, SelectionBusy

    try:
        return get_selection_service().record_person_selection(round_id, request.urls, request.notes, request.reasons)
    except RoundNotFound:
        raise HTTPException(status_code=404, detail="No such round.")
    except SelectionBusy:
        raise HTTPException(status_code=409, detail="The AI is choosing from this round; record your choice once it is done.")
    except InvalidSelection as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.post("/ingest/rounds/{round_id}/reject", dependencies=[Depends(require_storage_key)])
def reject_candidate(request: RejectRequest, round_id: str = ROUND_ID):
    """
    Marks one of the round's shown candidates not for us, with why and,
    with `site`, nothing more from its site; `undo` takes it back. The
    round's list stays as it is; every later round of its edition leaves
    the article out and lowers stories like it
    (src/services/selection/feedback.py).
    """

    from src.services.selection.selection_service import InvalidSelection, RoundNotFound, SelectionBusy

    try:
        return get_selection_service().reject(
            round_id, request.url, request.reasons, request.note, request.site, request.undo,
        )
    except RoundNotFound:
        raise HTTPException(status_code=404, detail="No such round.")
    except SelectionBusy:
        raise HTTPException(status_code=409, detail="The AI is reading this round; mark it once it is done.")
    except InvalidSelection as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.get("/ingest/feedback", dependencies=[Depends(require_storage_key)])
def selection_feedback(edition: Edition = Query(default=DEFAULT_EDITION)):
    """
    What the person taught the ranking in `edition`: every article marked
    not for us, every site blocked, how many stories were chosen, and the
    rule's constants (src/services/selection/feedback.py).
    """

    return get_selection_service().feedback.summary(edition)


@router.post("/ingest/feedback/forget", dependencies=[Depends(require_storage_key)])
def forget_feedback(request: ForgetFeedbackRequest):
    """Takes back one rejection (`url`) or one blocked site (`host`). 404 when there was none."""

    service = get_selection_service()

    if not service.forget(request.edition, url=request.url, host=request.host):
        raise HTTPException(status_code=404, detail="Nothing like that was rejected or blocked.")

    return service.feedback.summary(request.edition)


@router.get("/ingest/judgements", dependencies=[Depends(require_storage_key)])
def selection_judgements_summary(
    edition: Edition | None = Query(default=None),
    limit: int = Query(default=50, ge=0, le=500),
):
    """
    Every judgement made on /discover, as the lake keeps it
    (`lake/judgements/`, src/services/selection/judgements.py): how many of
    each kind, the dataset's rows by label, and the newest lines without
    their candidate lists. No edition: both.
    """

    return get_selection_service().judgements.summary(edition, limit)


@router.get("/ingest/judgements/events", dependencies=[Depends(require_storage_key)])
def selection_judgements_events(edition: Edition | None = Query(default=None)):
    """The log itself, one JSON line per judgement, oldest first (`events.jsonl`)."""

    events = get_selection_service().judgements.events()
    lines = "".join(
        json.dumps(event, ensure_ascii=False) + "\n"
        for event in events
        if edition is None or event.get("edition") == edition
    )

    return PlainTextResponse(lines, media_type="application/x-ndjson")


@router.get("/ingest/judgements/dataset", dependencies=[Depends(require_storage_key)])
def selection_judgements_dataset(
    edition: Edition | None = Query(default=None),
    format: Literal["jsonl", "csv"] = Query(default="jsonl"),
):
    """
    The dataset built from the log: one row per candidate shown in a round
    a person judged, labelled chosen / not_for_us / not_chosen, as JSON
    lines or CSV, to download.
    """

    from src.services.selection.judgements import dataset_csv, dataset_jsonl

    rows = get_selection_service().judgements.dataset(edition)
    name = f"judgements-{edition or 'all'}.{format}"

    if format == "csv":
        body, media_type = dataset_csv(rows), "text/csv"
    else:
        body, media_type = dataset_jsonl(rows), "application/x-ndjson"

    return PlainTextResponse(body, media_type=media_type, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/ingest/rounds/{round_id}/photos/{name}", dependencies=[Depends(require_storage_key)])
def round_photo(round_id: str = ROUND_ID, name: str = Path(pattern=r"^[0-9a-f]{16}\.(jpg|png|gif|webp|avif)$")):
    """
    A photo kept with the round (src/services/selection/photos.py): one of
    a compared pick's, as copied when the choice was recorded. Its type is
    the one its bytes proved when it was kept, never the source's say.
    """

    from fastapi.responses import FileResponse

    from src.services.selection.photos import MEDIA_TYPES

    path = get_selection_service().rounds.photo_path(round_id, name)

    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="No such photo.")

    return FileResponse(
        path,
        media_type=MEDIA_TYPES[name.rsplit(".", 1)[1]],
        headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=604800"},
    )


@router.post("/ingest/rounds/{round_id}/queue", dependencies=[Depends(require_storage_key)])
def queue_round(request: QueueRoundRequest, round_id: str = ROUND_ID):
    """
    Sends up to 20 of the round's candidates to analysis, as ordinary
    jobs with purpose "ingestion" (follow them on /live), and records who
    chose them and how far that matched the AI's proposal. 409 while the
    AI reads the round: its picks would land on a selection recorded as
    the person's alone.
    """

    from src.services.selection.selection_service import InvalidSelection, RoundNotFound, SelectionBusy, edition_of

    # Analysed in the round's edition, whatever the request says: a
    # Devastating round's picks judged by the positive gate would all be
    # turned away, and the reverse.
    try:
        edition = edition_of(get_selection_service().get(round_id))
    except RoundNotFound:
        raise HTTPException(status_code=404, detail="No such round.")

    overrides = (request.thresholds or ThresholdOverrides()).model_copy(update={"edition": edition})
    thresholds = PipelineThresholds.resolve(overrides)

    try:
        return get_selection_service().queue(
            round_id,
            request.urls,
            start_job=lambda url: _start_job(
                url, request.forceRefresh, thresholds, purpose="ingestion"
            ),
            notes=request.notes,
            reasons=request.reasons,
        )
    except RoundNotFound:
        raise HTTPException(status_code=404, detail="No such round.")
    except SelectionBusy:
        raise HTTPException(status_code=409, detail="The AI is choosing from this round; send it once it is done.")
    except InvalidSelection as exc:
        raise HTTPException(status_code=422, detail=str(exc))


# ---------------------------------------------------------------------
# Source check
# ---------------------------------------------------------------------


@router.get("/sources/check", dependencies=[Depends(require_storage_key)])
def source_check_sources():
    """Every configured source, and the report of the last check."""

    service = get_source_check_service()

    return {
        "sources": [
            {
                "id": source.id,
                "name": source.name,
                "language": source.language,
                "enabled": source.enabled,
                "rssUrl": str(source.rss_url) if source.rss_url else None,
                "requiresJavascript": source.requires_javascript,
            }
            for source in service.all_sources()
        ],
        "lastRun": service.last_run,
    }


@router.post("/sources/check", dependencies=[Depends(require_storage_key)])
def check_sources(request: SourceCheckRequest):
    """
    For each source YAML: discover its article links, extract up to
    `perSource` of them, and report what came back - outcome, strategy,
    title, author, date, body length. Nothing is stored or analysed.

    Behind the storage key: it makes real requests to every configured
    site, and returns what those sites served.
    """

    service = get_source_check_service()

    unknown = sorted(
        set(request.sources or []) - {source.id for source in service.all_sources()}
    )

    if unknown:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown sources: {', '.join(unknown)}",
        )

    return service.run(source_ids=request.sources, per_source=request.perSource)


# ---------------------------------------------------------------------
# Scraper request stats
# ---------------------------------------------------------------------


@router.get("/scraper/stats", dependencies=[Depends(require_storage_key)])
def scraper_stats():
    """
    Every page fetch this process has made - article, evidence and
    enrichment alike - counted per domain, with what each came to (ok,
    too short, HTTP error, timeout, blocked...). Behind the storage key
    because it names every URL the server has been asked to read.
    """

    return request_stats.snapshot()


@router.get("/scraper/probe", dependencies=[Depends(require_storage_key)])
def source_probe_state():
    """Whether a probe is running, and the last report (kept on disk)."""

    return get_source_probe().state()


@router.post("/scraper/probe", status_code=202, dependencies=[Depends(require_storage_key)])
def start_source_probe(request: ProbeRequest):
    """
    Checks every enabled source - feed, topic section pages, and a sample
    of real extractions - plus SearXNG, on a background thread; poll GET
    for the report. 409 while one is already running. Behind the storage
    key: one call sends ~10-15 requests to every configured site.
    """

    probe = get_source_probe()

    unknown = sorted(
        set(request.sources or []) - {source.id for source in probe.enabled_sources()}
    )

    if unknown:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown or disabled sources: {', '.join(unknown)}",
        )

    if not probe.start(source_ids=request.sources, per_source=request.perSource):
        raise HTTPException(status_code=409, detail="A probe is already running.")

    return probe.state()


@router.get("/scraper/articles", dependencies=[Depends(require_storage_key)])
def scraped_articles():
    """
    What the scraper has to show for its requests: articles stored in the
    lake's raw layer, per domain - how many, how many distinct, how many
    arrived with a title, author and date, and how many went on to be
    processed, stored and published. Read from the lake, again only when
    one of its records changed: the page asks every 10 seconds.
    """

    return article_stats_cache.get(get_datalake_repository())


@router.get("/scraper/freshness", dependencies=[Depends(require_storage_key)])
def scraped_freshness():
    """
    How long articles take to reach us after they are published, per
    source: published -> first seen by ingestion -> fetched -> available
    on the reader, in hours, from the feed's or the page's own time.
    src/services/freshness.py says what each lag means and what it does
    not.
    """

    from src.services.freshness import freshness
    from src.services.scraper.sightings import sightings

    return freshness(get_datalake_repository(), sightings.all())


# ---------------------------------------------------------------------
# Reader
#
# The reader-facing view: published articles only, as a reader sees them.
# Read from the lake - nothing is re-run - through an index that reads
# only what changed since the last request (src/services/reader/).
#
# Not behind the storage key, unlike /storage/*: these return exactly
# what the public reader page shows anyone - publishable articles, their
# lead rather than their body, and the checks behind them; no lineage,
# no rejected articles, no scraped pages. A key the frontend attaches for
# every visitor would protect nothing.
#
# Open for the Positive edition only (the author's decision, 2026-12-02).
# The Devastating one is not fact-checked, and its articles were on the
# public feed, in its RSS and its sitemap, for whoever asked without
# naming an edition. Naming it takes the key, which the frontend sends for
# an operator only: its proxy for this is behind the site password
# (frontend/src/app/api/newsroom/reader/), and the public ones never send
# an edition.
# ---------------------------------------------------------------------


def reader_edition(
    edition: Edition | None = Query(default=None),
    x_api_key: str | None = Header(default=None),
) -> str:
    """
    The edition a reader route answers with: the Positive one, unless an
    operator asks for another. Without the key that is a 401, as anywhere
    else, never a quiet Positive answer to a Devastating question.
    """

    asked = known_edition(edition)

    if asked != DEFAULT_EDITION:
        require_storage_key(x_api_key)

    return asked


@router.get("/reader/articles")
def reader_articles(
    topic: str | None = Query(default=None, max_length=100),
    language: str | None = Query(default=None, max_length=8),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
    edition: str = Depends(reader_edition),
):
    """
    The feed: one entry per published article (its newest run), newest
    first - by publication date, or by when it was checked if no date was
    extracted. Filter by `topic` (the article's primary topic) and
    `language`. Carries facet counts and how many articles the lake holds
    at all, so an empty feed can say why it is empty. The Positive
    edition's, unless `edition=devastating` comes with the key.
    """

    return get_reader_index().feed(
        topic=topic,
        language=language,
        offset=offset,
        limit=limit,
        edition=edition,
    )


@router.get("/reader/articles/{article_id}")
def reader_article(
    article_id: str = Path(pattern=r"^[0-9a-f]{16}$"),
    edition: str = Depends(reader_edition),
):
    """
    One published article: every checked claim with its verdict and
    confidence, the sources it rests on and why each was trusted
    (reliability and whether it is a real rating, how well it addresses
    the claim, the ranking factors, whether the model cited it), and a
    claim whose search or model failed reported as that, not as a verdict.
    An article of another edition than the one asked for is a 404.
    """

    view = get_reader_index().article(article_id, edition=edition)

    if view is None:
        raise HTTPException(status_code=404, detail="No published article with this id.")

    return view


# ---------------------------------------------------------------------
# Storage layers
#
# Read-only views over the three-layer lake the analysis pipeline writes
# to (raw -> processed -> exploitation). `layer` is the DataLayer enum,
# so FastAPI rejects an unknown layer with a 422 before any I/O happens.
# ---------------------------------------------------------------------


@router.get("/storage/{layer}", dependencies=[Depends(require_storage_key)])
def list_records(layer: DataLayer, limit: int = 50):

    return {
        "layer": layer,
        "records": get_datalake_repository().list(layer, limit=limit),
    }


@router.get(
    "/storage/{layer}/records/{record_id}",
    dependencies=[Depends(require_storage_key)],
)
def get_record(layer: DataLayer, record_id: str):

    record = get_datalake_repository().get(layer, record_id)

    if record is None:
        raise HTTPException(status_code=404, detail="Record not found")

    return record


@router.get("/storage/trace/{article_id}", dependencies=[Depends(require_storage_key)])
def trace_article(article_id: str):
    """
    The full lineage chain for one article: its record in each layer,
    plus the manifest entries that recorded those writes. Answers "which
    fetch, which run and which model versions produced this served
    document".
    """

    return get_datalake_repository().trace(article_id)


@router.get("/lake/integrity", dependencies=[Depends(require_storage_key)])
def lake_integrity():
    """
    Whether the lake holds together: parents that exist, bodies that hash
    to what their lineage states, served verdicts that are their reports'
    (src/services/lake_integrity.py). Opens every record, so it is asked
    for, never polled.
    """

    from src.services.lake_integrity import verify

    return verify(get_datalake_repository()).view()


@router.get("/trace", dependencies=[Depends(require_storage_key)])
def trace_journey(q: str = Query(min_length=1, max_length=2_000)):
    """
    One article's journey through every stage, from whatever id a page
    shows: its URL, a job id, a draft or story id, or a reader id. The
    rounds that listed it and who chose it, the jobs that analysed it, each
    run's records in the lake with the code and models behind them, the
    reader's decision and the drafts written from it
    (src/services/trace.py). Behind the key like /storage/*: it is the
    lineage, rejected runs included.
    """

    from src.container import get_draft_store
    from src.services.selection.rounds import selection_rounds
    from src.services.trace import NotTraceable, trace

    try:
        return trace(
            q,
            lake=get_datalake_repository(),
            jobs=job_store,
            rounds=selection_rounds,
            drafts=get_draft_store(),
            reader=get_reader_index(),
        )
    except NotTraceable as exc:
        raise HTTPException(status_code=422, detail=str(exc))


# ---------------------------------------------------------------------
# Graph (Neo4j)
#
# Read views over the graph every analysis is written into, the query
# console behind the frontend's /graph page, and the backfill. Behind the
# storage key like /storage/*: the graph holds every analysed URL, claim
# and verdict. Neo4j being down is a 503 with the reason, never a 500 -
# the page says "start Neo4j", not "something broke".
# ---------------------------------------------------------------------


class GraphQueryRequest(BaseModel):
    cypher: str = Field(max_length=20_000)
    params: dict = Field(default_factory=dict)


def _edition_args(edition: str) -> tuple:
    """
    The edition as an argument for the graph getters, said only of the
    Devastating one - so a getter that predates the editions (and the
    tests' fakes) is called exactly as before.
    """

    return ("devastating",) if edition == "devastating" else ()


def _graph(getter, edition: str):
    """
    The edition's reader or writer: two graphs, two databases
    (docs/decisions/editions.md). 503 when the Devastating edition has no
    graph configured.
    """

    found = getter(*_edition_args(edition))

    if found is None:
        raise HTTPException(
            status_code=503,
            detail=(
                "The Devastating edition has no graph configured: set NEO4J_DEVASTATING_URI "
                "and start it with: cd docker && docker compose --env-file ../backend/.env up -d neo4j-devastating"
            ),
        )

    return found


def _graph_call(call, edition: str = "positive"):

    from neo4j.exceptions import ClientError, Neo4jError

    from src.container import graph_uri
    from src.database.neo4j_client import GraphUnavailable
    from src.services.graph.graph_reader import QueryRejected

    service = "neo4j-devastating" if edition == "devastating" else "neo4j"

    try:
        return call()
    except GraphUnavailable as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                f"Neo4j is not reachable at {graph_uri(edition)}: {exc}. "
                f"Start it with: cd docker && docker compose --env-file ../backend/.env up -d {service}"
            ),
        )
    except QueryRejected as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except ClientError as exc:
        # Syntax errors, a write attempted in the read-only console, an
        # unknown parameter, a timeout: all the query's fault, all shown.
        raise HTTPException(status_code=400, detail=exc.message or str(exc))
    except Neo4jError as exc:
        raise HTTPException(status_code=502, detail=exc.message or str(exc))


# Every graph route takes `edition` (src/config/editions.py): the two
# editions' graphs are two databases, and a person on the Devastating
# edition sees, queries and syncs only that one.
EDITION_QUERY = Query(default=DEFAULT_EDITION)


@router.get("/graph/schema", dependencies=[Depends(require_storage_key)])
def graph_schema(edition: Edition = EDITION_QUERY):
    """The declared schema, and what the database actually holds."""

    return _graph_call(lambda: _graph(get_graph_reader, edition).schema(), edition)


@router.get("/graph/presets", dependencies=[Depends(require_storage_key)])
def graph_presets():
    """Starting queries for the console. Needs no database."""

    from src.services.graph.graph_reader import GraphReader

    return {"presets": GraphReader.presets()}


@router.post("/graph/query", dependencies=[Depends(require_storage_key)])
def graph_query(request: GraphQueryRequest, edition: Edition = EDITION_QUERY):
    """
    Run one Cypher query, read-only (enforced by Neo4j), 10 s and 500 rows
    at most. Returns the rows and, separately, every node and
    relationship in them for drawing.
    """

    return _graph_call(lambda: _graph(get_graph_reader, edition).query(request.cypher, request.params), edition)


@router.get("/graph/articles", dependencies=[Depends(require_storage_key)])
def graph_articles(
    search: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=50, ge=1, le=200),
    edition: Edition = EDITION_QUERY,
):

    return {"articles": _graph_call(lambda: _graph(get_graph_reader, edition).articles(search, limit), edition)}


@router.get("/graph/related", dependencies=[Depends(require_storage_key)])
def graph_related(
    url: str = Query(max_length=2048),
    limit: int = Query(default=10, ge=1, le=50),
    edition: Edition = EDITION_QUERY,
):
    """
    Articles related to this one through the graph: a shared claim, a
    shared evidence page, a shared entity (weighted down the more
    articles mention it) or a shared topic - each reported with what was
    shared.
    """

    return _graph_call(lambda: _graph(get_graph_reader, edition).related_articles(url, limit), edition)


@router.post("/graph/sync", dependencies=[Depends(require_storage_key)])
def graph_sync(edition: Edition = EDITION_QUERY):
    """
    Backfill: configured sources, the hand-labelled facts and the lake's
    verified records, into the edition's graph - each record into its own
    edition's only. Idempotent - see graph_sync.py.
    """

    from src.services.graph.graph_sync import GraphSync

    writer = _graph(get_graph_writer, edition)

    return _graph_call(lambda: GraphSync(
        writer,
        lake=get_datalake_repository() if settings.LAKE_ENABLED else None,
        **({"edition": edition} if edition != DEFAULT_EDITION else {}),
    ).run(), edition)


# ---------------------------------------------------------------------
# Imports
#
# A WordPress export brought into the lake and the graph without a
# fact-check, so every comparison after it works on the same articles
# (src/services/imports/wordpress_import.py, scripts/import_wordpress.py).
# ---------------------------------------------------------------------

# The site's own export of 2026-11-03 is 6 MB; this is room for years more.
MAX_IMPORT_BYTES = 64 * 1024 * 1024


@router.post("/imports/wordpress", status_code=202, dependencies=[Depends(require_storage_key)])
async def start_wordpress_import(
    request: Request,
    statuses: str = Query("publish", max_length=100),
    verify: bool = Query(False),
    limit: int | None = Query(None, ge=1, le=10_000),
):
    """
    The export's bytes as the body. `statuses`: which posts, comma-separated
    (`publish` - what the site shows - by default; `publish,private,draft`
    for every one). `verify=true` fact-checks them too: the same file, read
    the same way, for the comparison after. 202, then poll the GET.
    """

    from src.services.imports.wordpress import NotAnExport

    data = await request.body()

    if not data:
        raise HTTPException(status_code=422, detail="Send the WordPress export (the .xml file) as the request body.")

    if len(data) > MAX_IMPORT_BYTES:
        raise HTTPException(status_code=413, detail=f"An export over {MAX_IMPORT_BYTES // (1024 * 1024)} MB.")

    wanted = tuple(part.strip() for part in statuses.split(",") if part.strip())

    try:
        return get_wordpress_import().start(data, statuses=wanted, verify=verify, limit=limit)
    except NotAnExport as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.get("/imports/wordpress", dependencies=[Depends(require_storage_key)])
def wordpress_import_state(results: bool = Query(True)):
    """The running or last import: progress, then each post's line and a summary."""

    return get_wordpress_import().state(with_results=results)


@router.get("/imports/wordpress/snapshot", dependencies=[Depends(require_storage_key)])
def wordpress_import_snapshot():
    """The last import's posts exactly as read, one JSON object a line."""

    path = get_wordpress_import().snapshot_path()

    if path is None or not path.exists():
        raise HTTPException(status_code=404, detail="No import has been run by this process.")

    return PlainTextResponse(path.read_text(encoding="utf-8"), media_type="application/x-ndjson")


class SitePosts(BaseModel):
    """Every post the site publishes now, as imports/wordpress_site.py reads them."""

    baseUrl: str = Field(max_length=500)
    # How many the site says it publishes: one with no text is not in `posts`.
    items: int = Field(ge=1, le=100_000)
    posts: list[Post] = Field(min_length=1, max_length=100_000)


@router.post("/imports/site", status_code=202, dependencies=[Depends(require_storage_key)])
def start_site_sync(
    body: SitePosts,
    dry: bool = Query(False),
    allowRemovals: bool = Query(False),
    replaceChecked: bool = Query(False),
):
    """
    Bring the app into step with what the site publishes: what is new or
    says something else is brought in, unchecked like an export's, and what
    is gone is no longer shown (src/services/imports/site_sync.py,
    scripts/update_app.py). `dry` only says what it would do. 202, then
    poll the GET. 409 while one runs, or when more posts are gone than is
    likely on purpose; 503 when Neo4j is down, since the app reads it.
    """

    from src.database.neo4j_client import GraphUnavailable
    from src.services.imports.site_sync import SiteRefused

    export = Export(site=body.baseUrl, base_url=body.baseUrl, language=None, items=body.items, posts=body.posts)

    try:
        return get_site_sync().start(export, dry=dry, allow_removals=allowRemovals, replace_checked=replaceChecked)
    except GraphUnavailable as exc:
        raise HTTPException(status_code=503, detail=f"Neo4j is not reachable, and the app reads it: {exc}")
    except SiteRefused as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except RuntimeError as exc:
        # One already running, or TooManyRemovals.
        raise HTTPException(status_code=409, detail=str(exc))


@router.get("/imports/site", dependencies=[Depends(require_storage_key)])
def site_sync_state():
    """The running or last update of the app: its plan, its progress, each post's line and a summary."""

    return get_site_sync().state()


class NewsRequest(BaseModel):
    """What the news step reads and how many it brings in (services/imports/news_sync.py)."""

    # The positive edition's topic groups, one round each; omitted, all five.
    groups: list[str] | None = Field(default=None, max_length=10)
    # How many of the AI's picks of each round are brought in, best first: it
    # proposes at most AI_PICKS_PER_TOPIC (2) from one group.
    perGroup: int = Field(default=AI_PICKS_PER_TOPIC, ge=1, le=AI_PICKS_PER_TOPIC)
    # Candidates listed per source, as on /discover.
    perSource: int = Field(default=3, ge=1, le=10)
    # 0-10, the score a candidate needs; omitted, the selection's default.
    minScore: float | None = Field(default=None, ge=0.0, le=10.0)
    scorer: Literal["llm", "laya"] = "llm"


@router.post("/imports/news", status_code=202, dependencies=[Depends(require_storage_key)])
def start_news_sync(body: NewsRequest | None = None):
    """
    The news the pipeline proposes, into the database (2026-12-02,
    scripts/update_news.py): for each topic group a round of what its
    sources published that the lake does not hold, the AI's choice of it,
    and up to `perGroup` (2) of its picks downloaded, enriched and written to
    the lake and the graph, not fact-checked. What the lake or the graph
    already holds is never fetched or written again. The app's map does not
    show them while MAP_SITE_ONLY is on. 202, then poll the GET; 409 while
    one runs, 422 for an unknown group, 503 without Neo4j.
    """

    from src.database.neo4j_client import GraphUnavailable
    from src.services.imports.news_sync import NewsRefused

    body = body or NewsRequest()

    try:
        return get_news_sync().start(
            body.groups, per_group=body.perGroup, per_source=body.perSource,
            min_score=body.minScore, scorer=body.scorer,
        )
    except GraphUnavailable as exc:
        raise HTTPException(status_code=503, detail=f"Neo4j is not reachable, and the news go into it: {exc}")
    except NewsRefused as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.get("/imports/news", dependencies=[Depends(require_storage_key)])
def news_sync_state():
    """The running or last news run: its rounds, its progress, each article's line and a summary."""

    return get_news_sync().state()


# ---------------------------------------------------------------------
# Evaluation results
#
# The labelled set, the claim selector's precision over the daily
# batches, and the harness's reports, for the frontend's /evaluation
# page. Read-only, from data/evaluation/. Behind the storage key like
# the other read endpoints that hand out whole records.
# ---------------------------------------------------------------------


@router.get("/evaluation/summary", dependencies=[Depends(require_storage_key)])
def evaluation_summary_route():

    from src.services.evaluation_summary import evaluation_summary

    return evaluation_summary()
