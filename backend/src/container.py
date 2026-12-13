import threading

from src.config.settings import settings

from src.database.qdrant import QdrantDatabase
from src.repositories.datalake_repository import DataLakeRepository
from src.repositories.vector_repository import VectorRepository
from src.services.admission.admission_filter import AdmissionFilter
from src.services.analysis_service import AnalysisService
from src.services.claim_service import ClaimService
from src.services.enrichment_service import EnrichmentService
from src.services.corrector.text_corrector import TextCorrector
from src.services.fact_checker.fact_checker import FactChecker
from src.services.ingestion_service import IngestionService
from src.services.job_queue import AnalysisJobQueue
from src.services.job_store import JobStore
from src.services.scraper.source_probe import SourceProbe
from src.workflows.enrichment import NewsEnrichmentPipeline

# ---------------------------------------------------------------------
# Everything below is constructed lazily (on first actual use), not at
# import time.
#
# The original reason has narrowed: NewsEnrichmentPipeline/TextCorrector
# used to eagerly load transformer models (GLiNER, the sentiment
# classifier, sentence-transformers) on construction - several seconds
# of real work each, re-paid on every `uvicorn --reload`. Those models
# now live in the inference/ service and are reached over HTTP
# (src/services/inference_client.py), so EntityExtractor,
# SentimentAnalyzer and EmbeddingService are cheap objects wrapping an
# httpx client. What remains genuinely expensive here is
# VectorRepository, which additionally has the QdrantClient
# local-storage lock problem (see get_vector_repository below): eager
# construction meant every reload also raced to grab an exclusive file
# lock. TopicClassifier is the other one worth deferring - it encodes
# every configured TOPICS entry at construction, which is now a burst
# of real HTTP calls rather than local matrix work.
#
# Deferring construction to first use means `uvicorn --reload` restarts
# are near-instant; only the first request that actually needs a given
# service pays its setup cost, once, and it's cached for the rest of
# that process's life (until the next reload).
#
# The lazy-init checks below are guarded by a lock (double-checked
# locking): /analyze/jobs runs each request in FastAPI's background
# threadpool, so two requests arriving close together (e.g. the
# frontend's two near-simultaneous POSTs for the same URL, which
# React 18 dev-mode Strict Mode's double-effect-invoke produces) can
# both observe "not built yet" and race to construct a service at the
# same time. For VectorRepository specifically, that meant two threads
# racing to open the *same* exclusive-lock Qdrant storage path
# concurrently - one would win, the other would fail with "already
# accessed by another instance", even though only one process was
# ever involved. Reproduced live: two jobs created ~0ms apart, one
# failed on exactly that error while the other succeeded.
# ---------------------------------------------------------------------

# In-memory, no I/O - safe to construct eagerly, unlike everything below.
job_store = JobStore()

# RLock, not Lock: get_analysis_service() acquires this and then, while
# still holding it, calls get_vector_repository()/get_enrichment_pipeline()
# - which also acquire it. A plain Lock isn't reentrant, so that's a
# guaranteed self-deadlock on the very first call (reproduced live: the
# job's "initializing" phase fired, then everything hung forever - no
# "initialized", no timeout, nothing, because the thread was blocked
# waiting on a lock it already held). RLock allows the same thread to
# re-acquire it.
_lock = threading.RLock()

_vector_repository: VectorRepository | None = None
_analysis_service: AnalysisService | None = None
_enrichment_pipeline: NewsEnrichmentPipeline | None = None
_text_corrector: TextCorrector | None = None
_datalake_repository: DataLakeRepository | None = None
_fact_checker: FactChecker | None = None
_admission_filter: AdmissionFilter | None = None
_claim_service: ClaimService | None = None
_enrichment_service: EnrichmentService | None = None
_job_queue: AnalysisJobQueue | None = None
_ingestion_service: IngestionService | None = None
_source_probe: SourceProbe | None = None

_source_check_service = None

# One per edition (docs/decisions/editions.md): two graphs, two databases.
_graph_clients: dict = {}
_graph_writers: dict = {}
_graph_readers: dict = {}

_wordpress_import = None
_site_sync = None
_news_sync = None

_reader_index = None
_map_index = None
_map_search = None
_account_service = None
_reader_data = None

_selection_service = None

_trend_service = None

_draft_store = None

_related_news_finder = None
_article_writer = None
_draft_writer = None


def get_vector_repository() -> VectorRepository:

    global _vector_repository

    if _vector_repository is None:
        with _lock:
            if _vector_repository is None:
                _vector_repository = VectorRepository(QdrantDatabase())

    return _vector_repository


def get_enrichment_pipeline() -> NewsEnrichmentPipeline:

    global _enrichment_pipeline

    if _enrichment_pipeline is None:
        with _lock:
            if _enrichment_pipeline is None:
                _enrichment_pipeline = NewsEnrichmentPipeline(settings)

    return _enrichment_pipeline


def get_datalake_repository() -> DataLakeRepository:
    """
    Shared handle on the three-layer lake (raw/processed/exploitation).
    Cheap to build (it only ensures directories exist), but a singleton
    anyway so the pipeline that writes records and the endpoints that
    read them always agree on one backend - and so swapping the backend
    for a real database later is a one-line change here rather than at
    every call site.
    """

    global _datalake_repository

    if _datalake_repository is None:
        with _lock:
            if _datalake_repository is None:
                _datalake_repository = DataLakeRepository()

    return _datalake_repository


def get_fact_checker() -> FactChecker:
    """
    Shared FactChecker. A singleton because it owns the VectorRepository
    (single Qdrant client per process) and an EmbeddingService, and
    because /analyze and /verify-claim must run the identical verifier -
    two instances would be two chances to drift.
    """

    global _fact_checker

    if _fact_checker is None:
        with _lock:
            if _fact_checker is None:
                _fact_checker = FactChecker(get_vector_repository())

    return _fact_checker


def get_admission_filter() -> AdmissionFilter:
    """
    Shared admission module: topic, positive impact, duplicates. Shares
    the one VectorRepository with the FactChecker - the duplicate check
    and the internal-evidence lookup read the same collection.
    """

    global _admission_filter

    if _admission_filter is None:
        with _lock:
            if _admission_filter is None:
                _admission_filter = AdmissionFilter(get_vector_repository())

    return _admission_filter


def get_claim_service() -> ClaimService:
    """
    Backs POST /verify-claim. Lazy for the usual reason: reaching it
    builds the FactChecker, which opens Qdrant.
    """

    global _claim_service

    if _claim_service is None:
        with _lock:
            if _claim_service is None:
                _claim_service = ClaimService(
                    fact_checker=get_fact_checker(),
                    # Shares the enrichment pipeline's EntityExtractor.
                    # This mattered more when that meant sharing a loaded
                    # GLiNER; now they share an inference/ HTTP client
                    # and, more usefully, the same configured labels and
                    # default threshold.
                    entity_extractor=get_enrichment_pipeline().entities,
                )

    return _claim_service


def get_enrichment_service() -> EnrichmentService:
    """
    Backs POST /enrich. Wraps the same NewsEnrichmentPipeline singleton
    the article pipeline uses, so /enrich and /analyze cannot derive
    different things from the same text.
    """

    global _enrichment_service

    if _enrichment_service is None:
        with _lock:
            if _enrichment_service is None:
                _enrichment_service = EnrichmentService(get_enrichment_pipeline())

    return _enrichment_service


def get_analysis_service() -> AnalysisService:

    global _analysis_service

    if _analysis_service is None:
        with _lock:
            if _analysis_service is None:
                _analysis_service = AnalysisService(
                    fact_checker=get_fact_checker(),
                    admission=get_admission_filter(),
                    enrichment_pipeline=get_enrichment_pipeline(),
                    lake=get_datalake_repository() if settings.LAKE_ENABLED else None,
                    graph=get_graph_writer() if settings.GRAPH_ENABLED else None,
                    devastating_graph=get_graph_writer("devastating") if settings.GRAPH_ENABLED else None,
                )

    return _analysis_service


def get_job_queue() -> AnalysisJobQueue:
    """
    Bounds concurrent /analyze/jobs runs (single or batch) at
    settings.ANALYSIS_MAX_CONCURRENCY. Sized from settings here, at
    construction time - not frozen into a class body - so it still
    picks up per-process env/.env values, it just can't change mid-run.
    """

    global _job_queue

    if _job_queue is None:
        with _lock:
            if _job_queue is None:
                _job_queue = AnalysisJobQueue(settings.ANALYSIS_MAX_CONCURRENCY)

    return _job_queue


def get_text_corrector() -> TextCorrector:

    global _text_corrector

    if _text_corrector is None:
        with _lock:
            if _text_corrector is None:
                _text_corrector = TextCorrector()

    return _text_corrector


def get_ingestion_service() -> IngestionService:
    """
    Backs POST /ingest. A singleton so the last run's report survives
    between the POST and the page that shows it. The source YAMLs are read
    once, here: adding a source means restarting, as it always has.
    """

    global _ingestion_service

    if _ingestion_service is None:
        with _lock:
            if _ingestion_service is None:
                from src.repositories.source_repository import SourceRepository
                from src.services.selection.mission_screen import MissionScreen

                _ingestion_service = IngestionService(
                    sources=SourceRepository().list(),
                    lake=get_datalake_repository(),
                    screen=MissionScreen(),
                )

    return _ingestion_service


def get_selection_service():
    """
    Backs /ingest/rounds: candidate rounds over the ingestion service's
    discovery, the AI selection and the queue. A singleton because an AI
    selection runs in the background and only one may run at a time - the
    model is shared and slow. The rounds themselves are on disk
    (src/services/selection/rounds.py), so a restart loses none.
    """

    global _selection_service

    if _selection_service is None:
        with _lock:
            if _selection_service is None:
                from src.services.selection.photos import PhotoKeeper
                from src.services.selection.selection_service import SelectionService
                from src.services.trends.ledger import trend_ledger
                from src.services.trends.trending import TrendingDiscovery

                _selection_service = SelectionService(
                    ingestion=get_ingestion_service(),
                    trending=TrendingDiscovery(get_ingestion_service(), get_trend_service()),
                    ledger=trend_ledger,
                    # The photos of a compared round's picks, copied beside
                    # its file (src/services/selection/photos.py).
                    photos=PhotoKeeper(),
                )

    return _selection_service


def get_trend_service():
    """
    The trend signals (data/trends/*.yaml) and their reading
    (src/services/trends/trend_service.py, docs/decisions/trends.md). Read
    once, here, like the sources: adding a signal means restarting. Builds
    no client until a round searches.
    """

    global _trend_service

    if _trend_service is None:
        with _lock:
            if _trend_service is None:
                from src.repositories.trend_signal_repository import TrendSignalRepository
                from src.services.trends.trend_service import TrendService

                _trend_service = TrendService(signals=TrendSignalRepository().list())

    return _trend_service


def get_source_check_service():
    """
    Backs /sources/check. A singleton for the same reason as ingestion:
    the last report is shown when the page is reopened.
    """

    global _source_check_service

    if _source_check_service is None:
        with _lock:
            if _source_check_service is None:
                from src.repositories.source_repository import SourceRepository
                from src.services.scraper.source_check import SourceCheckService

                _source_check_service = SourceCheckService(
                    sources=SourceRepository().list(),
                )

    return _source_check_service



def get_source_probe() -> SourceProbe:
    """
    Backs /scraper/probe. A singleton for the same reason as ingestion:
    the run happens on a background thread, and the page polls this one
    object for it. The last report is read back from the lake on start.
    """

    global _source_probe

    if _source_probe is None:
        with _lock:
            if _source_probe is None:
                from src.repositories.source_repository import SourceRepository
                from src.services.search import SearxngClient

                _source_probe = SourceProbe(
                    sources=SourceRepository().list(),
                    path=settings.LAKE_PATH / "stats" / "source_probe.json",
                    search_client=SearxngClient(),
                )

    return _source_probe


def graph_uri(edition: str = "positive") -> str:
    """
    Where `edition`'s graph is: NEO4J_URI, or for the Devastating edition
    its own instance (NEO4J_DEVASTATING_URI) - empty when it has none.
    """

    return settings.NEO4J_DEVASTATING_URI if edition == "devastating" else settings.NEO4J_URI


def get_graph_client(edition: str = "positive"):
    """
    One Neo4j driver per process and edition - each owns a connection
    pool, and the two editions' graphs are two databases
    (docs/decisions/editions.md). Building it does not connect (the first
    session does), so this is safe with Neo4j down; the imports are local
    for the same reason as the source probe's. None for an edition with
    no graph configured.
    """

    if edition not in _graph_clients:
        with _lock:
            if edition not in _graph_clients:
                uri = graph_uri(edition)

                if not uri:
                    return None

                from src.database.neo4j_client import GraphClient

                _graph_clients[edition] = GraphClient(
                    uri=uri,
                    user=settings.NEO4J_USER,
                    password=settings.NEO4J_PASSWORD.get_secret_value(),
                )

    return _graph_clients[edition]


def get_graph_writer(edition: str = "positive"):
    """
    Writes each finished analysis into its edition's graph
    (AnalysisService's `graph` and `devastating_graph`), and backs POST
    /graph/sync. The source YAMLs are read once, here, like ingestion's.
    None for an edition with no graph configured.
    """

    if edition not in _graph_writers:
        with _lock:
            if edition not in _graph_writers:
                client = get_graph_client(edition)

                if client is None:
                    return None

                from src.repositories.source_repository import SourceRepository
                from src.services.graph.graph_writer import GraphWriter

                _graph_writers[edition] = GraphWriter(
                    client,
                    sources=SourceRepository().list(),
                )

    return _graph_writers[edition]


def get_graph_reader(edition: str = "positive"):

    if edition not in _graph_readers:
        with _lock:
            if edition not in _graph_readers:
                client = get_graph_client(edition)

                if client is None:
                    return None

                from src.services.graph.graph_reader import GraphReader

                _graph_readers[edition] = GraphReader(client)

    return _graph_readers[edition]


def get_wordpress_import():
    """
    Backs /imports/wordpress (services/imports/wordpress_import.py). Runs in
    this process because it borrows the analysis service - whose admission
    reads the on-disk Qdrant this process holds locked. Its snapshots and
    results go beside the lake, in data/imports/.
    """

    global _wordpress_import

    if _wordpress_import is None:
        with _lock:
            if _wordpress_import is None:
                from src.services.imports.wordpress_import import WordPressImport

                _wordpress_import = WordPressImport(
                    get_analysis_service(),
                    directory=settings.LAKE_PATH.parent / "imports",
                )

    return _wordpress_import


def get_site_sync():
    """
    Backs /imports/site (services/imports/site_sync.py): the posts the site
    publishes, brought in and kept as the app's list. In this process for
    the same reason as the import above.
    """

    global _site_sync

    if _site_sync is None:
        with _lock:
            if _site_sync is None:
                from src.services.imports.site_sync import SiteSync

                _site_sync = SiteSync(
                    get_analysis_service(), get_graph_client(), get_datalake_repository(), settings.SITE_PATH,
                )

    return _site_sync


def get_news_sync():
    """
    Backs /imports/news (services/imports/news_sync.py): the news the
    pipeline proposes, discovered, chosen by the AI and brought in unchecked.
    A singleton because it runs in the background, one at a time; in this
    process because it writes the lake and the graph as an analysis does.
    Its runs are kept beside the site's list, under imports/news/.
    """

    global _news_sync

    if _news_sync is None:
        with _lock:
            if _news_sync is None:
                from src.services.imports.news_sync import NewsSync

                _news_sync = NewsSync(
                    get_selection_service(),
                    get_analysis_service(),
                    get_graph_client(),
                    get_ingestion_service().stored_urls,
                    settings.SITE_PATH.parent.parent / "news",
                    # Left to a full check a person started meanwhile.
                    busy_urls=job_store.in_flight,
                )

    return _news_sync


def get_reader_index():
    """
    Backs /reader/*. A singleton because it *is* a cache: the feed index
    over the exploitation layer, kept in step by file stamps so a request
    reads only what changed (src/services/reader/index.py). Shares the
    lake singleton, so it reads exactly what the pipeline writes. The
    source YAMLs are read once, here, for display names - adding a source
    means restarting, as it does for ingestion.
    """

    global _reader_index

    if _reader_index is None:
        with _lock:
            if _reader_index is None:
                from src.repositories.source_repository import SourceRepository
                from src.services.reader.index import ReaderIndex
                from src.services.reader.views import SourceNames

                _reader_index = ReaderIndex(
                    get_datalake_repository(),
                    SourceNames(SourceRepository().list()),
                )

    return _reader_index


def get_map_index():
    """
    Backs /map/*: the news map's view of the published articles
    (src/services/news_map/index.py). Built on the reader's index, so
    which articles are published is decided in one place, and a singleton
    for the same reason: it is a cache of each record's place and links.
    Source countries are read once, here, for the zone a naive
    publication time is in.

    With MAP_SOURCE=graph (the default since 2026-11-23), the positive
    graph's articles instead (src/services/news_map/graph_source.py): all of
    them, or MAP_GRAPH_SOURCE_ID's - the WordPress import, which the lake
    never publishes, and every analysis the pipeline wrote.
    """

    global _map_index

    if _map_index is None:
        with _lock:
            if _map_index is None:
                from src.repositories.source_repository import SourceRepository
                from src.services.news_map.index import MapIndex
                from src.services.reader.views import SourceNames

                sources = SourceRepository().list()

                if settings.MAP_SOURCE == "graph":
                    from src.services.news_map.graph_source import GraphMapIndex

                    _map_index = GraphMapIndex(
                        get_graph_client(),
                        settings.MAP_GRAPH_SOURCE_ID,
                        {source.id: source.country for source in sources},
                        labels_path=settings.MAP_GRAPH_LABELS,
                        images_dir=settings.MAP_IMAGES_DIR,
                        site_path=settings.SITE_PATH,
                        site_only=settings.MAP_SITE_ONLY,
                    )

                    return _map_index

                if settings.MAP_SOURCE == "snapshot":
                    # The graph's articles as one file, no Neo4j: the
                    # deployed universe's search and For you (2026-12-10,
                    # news_map/snapshot.py). The site's list and the labels
                    # come in the file and are kept beside the process's
                    # data, the photos are the hosting's.
                    import tempfile

                    from src.services.news_map.graph_source import GraphMapIndex
                    from src.services.news_map.snapshot import SnapshotGraph

                    if not settings.MAP_SNAPSHOT:
                        raise RuntimeError("MAP_SOURCE=snapshot needs MAP_SNAPSHOT, the snapshot file.")

                    snapshot = SnapshotGraph(settings.MAP_SNAPSHOT, tempfile.mkdtemp(prefix="universe-snapshot-"))

                    _map_index = GraphMapIndex(
                        snapshot,
                        settings.MAP_GRAPH_SOURCE_ID,
                        {source.id: source.country for source in sources},
                        labels_path=str(snapshot.labels_path),
                        images_dir=settings.MAP_IMAGES_DIR,
                        site_path=snapshot.site_path,
                        site_only=settings.MAP_SITE_ONLY,
                    )

                    return _map_index

                _map_index = MapIndex(
                    get_datalake_repository(),
                    get_reader_index(),
                    SourceNames(sources),
                    {source.id: source.country for source in sources},
                )

    return _map_index


def get_map_search():
    """
    Backs /map/search (src/services/news_map/search.py). A singleton
    because it holds the per-client limits and the cache: one per request
    would limit nothing. Meaning is embedded through the same
    EmbeddingService as the pipeline, so it shares inference/'s permit.
    """

    global _map_search

    if _map_search is None:
        with _lock:
            if _map_search is None:
                from src.services.embeddings.service import EmbeddingService
                from src.services.news_map.search import MapSearch

                _map_search = MapSearch(get_map_index(), embed=lambda text: EmbeddingService().encode(text))

    return _map_search


def get_account_service():
    """
    Backs /account/*: reader accounts (src/services/accounts/). A
    singleton because it holds the sign-in limits and the hashing ceiling;
    the accounts themselves are in their own SQLite file
    (settings.USERS_DB_PATH), never the lake or the graph.
    """

    global _account_service

    if _account_service is None:
        with _lock:
            if _account_service is None:
                from src.services.accounts.service import AccountService
                from src.services.accounts.store import AccountStore

                _account_service = AccountService(AccountStore(settings.USERS_DB_PATH))

    return _account_service


def get_reader_data():
    """
    Backs /account/interests, /saved and /connections: what a reader
    follows, saves and connects (src/services/accounts/reader_data.py), in
    the accounts' own database, checked against the published map.
    """

    global _reader_data

    if _reader_data is None:
        with _lock:
            if _reader_data is None:
                from src.services.accounts.reader_data import ReaderData

                _reader_data = ReaderData(get_account_service().store, get_map_index())

    return _reader_data


def get_draft_store():
    """
    Backs /drafts/*: the newsroom's articles in progress
    (src/services/writer/draft_store.py). A singleton because its lock is
    what keeps a background review and a person's edit from overwriting
    each other; two stores over one directory would each hold their own.
    Tests replace it with one over tmp_path (tests/conftest.py,
    `draft_store`).
    """

    global _draft_store

    if _draft_store is None:
        with _lock:
            if _draft_store is None:
                from src.services.writer.draft_store import DraftStore

                _draft_store = DraftStore(settings.DRAFTS_PATH)

    return _draft_store


_publishers = None


def get_publishers():
    """
    Backs publishing and the public stories (src/api/publish_routes.py):
    the web publisher over `DRAFTS_PATH / "published"`, then TikTok and
    Instagram, which refuse with their reason
    (src/services/publishing/). A singleton like the draft store it sits
    beside. Tests replace it with one over tmp_path.
    """

    global _publishers

    if _publishers is None:
        with _lock:
            if _publishers is None:
                from src.services.publishing.registry import Publishers
                from src.services.publishing.social import InstagramPublisher, TikTokPublisher
                from src.services.publishing.web import WebPublisher

                _publishers = Publishers(
                    WebPublisher(settings.DRAFTS_PATH / "published"),
                    [TikTokPublisher(), InstagramPublisher()],
                )

    return _publishers


_story_enrichment = None


def get_story_enrichment():
    """
    Enriches each story once it is published (src/services/publishing/
    enrichment.py): the app's analysis service over the web publisher's
    snapshots. A singleton because its lock is what keeps a publish and a
    backfill from enriching one story twice at once. Tests replace it.
    """

    global _story_enrichment

    if _story_enrichment is None:
        with _lock:
            if _story_enrichment is None:
                from src.services.publishing.enrichment import StoryEnrichment

                _story_enrichment = StoryEnrichment(get_analysis_service(), get_publishers().web)

    return _story_enrichment


_package_builder = None


def get_package_builder():
    """
    Backs /drafts/{id}/packages (src/api/package_routes.py): ready-to-post
    packages under PACKAGES_PATH (src/services/packages/). Tests replace it
    with one over tmp_path.
    """

    global _package_builder

    if _package_builder is None:
        with _lock:
            if _package_builder is None:
                from src.services.packages.builder import PackageBuilder

                _package_builder = PackageBuilder(settings.PACKAGES_PATH, settings.PUBLIC_SITE_URL)

    return _package_builder


_photo_studio = None


def get_photo_studio():
    """
    Backs /photos/* (src/api/photo_routes.py): the article's text to a
    prompt (an LLM under the pre-prompt), the prompt to photos (SD 3.5 or FLUX.1
    [dev] on Modal), a person's verdict on each (src/services/photos/).

    Its own LLMClient over PHOTO_LLM_MODEL, else LLM_MODEL - Groq first
    in the API process, so the local one is the fallback - with the
    writer's timeout, a prompt being a short piece of writing the local
    model on a CPU may take a minute over. A singleton for its store's
    lock, like the draft store. Tests replace it (tests/api/test_photo_routes.py).
    """

    global _photo_studio

    if _photo_studio is None:
        with _lock:
            if _photo_studio is None:
                from src.services.llms import LLMClient
                from src.services.photos.painter import ModalPainter
                from src.services.photos.prompt_writer import PhotoPromptWriter
                from src.services.photos.store import PhotoStore
                from src.services.photos.studio import PhotoStudio

                secret = settings.MODAL_TOKEN_SECRET

                _photo_studio = PhotoStudio(
                    store=PhotoStore(settings.PHOTOS_PATH),
                    writer=PhotoPromptWriter(
                        LLMClient(
                            model=settings.PHOTO_LLM_MODEL or settings.LLM_MODEL,
                            timeout=settings.WRITER_LLM_TIMEOUT,
                        )
                    ),
                    painter=ModalPainter(
                        settings.MODAL_TOKEN_ID,
                        secret.get_secret_value() if secret else None,
                        timeout=settings.PHOTO_TIMEOUT,
                    ),
                    default_gpu=settings.PHOTO_GPU,
                    default_model=settings.PHOTO_MODEL,
                )

    return _photo_studio


_draft_reviewer = None


def get_draft_reviewer():
    """
    Backs POST /drafts/{id}/review (src/services/corrector/draft_reviewer.py).

    Its own LLMClient: the corrector's model (CORRECTOR_LLM_MODEL, else
    LLM_MODEL) - kept apart from the writer's so a draft need not be
    judged by the model that wrote it - and the writer's timeout, because
    reading a whole article with its sources, or proposing one back,
    overruns LLM_TIMEOUT's 30 s, which is sized for one verdict.

    Shares the text corrector's sentiment and quality analysers: one
    inference/ client, and /correct and the draft review scoring
    coverage with the same objects.
    """

    global _draft_reviewer

    if _draft_reviewer is None:
        with _lock:
            if _draft_reviewer is None:
                from src.services.corrector.draft_reviewer import DraftReviewer
                from src.services.llms import LLMClient

                corrector = get_text_corrector()

                _draft_reviewer = DraftReviewer(
                    llm=LLMClient(
                        model=settings.CORRECTOR_LLM_MODEL or settings.LLM_MODEL,
                        timeout=settings.WRITER_LLM_TIMEOUT,
                    ),
                    sentiment_analyzer=corrector.sentiment_analyzer,
                    quality_analyzer=corrector.quality_analyzer,
                    impact_scorer=corrector.impact_scorer,
                    correction=settings.REVIEW_CORRECTION,
                )

    return _draft_reviewer


def get_related_news_finder():
    """
    News on the same story as an analysed article, for the writer
    (src/services/writer/related_news.py). Takes the Qdrant repository as
    its getter, not the repository: the corpus is opened only when a
    draft searches it, and a store another process holds is a note on
    the draft rather than a failure here.
    """

    global _related_news_finder

    if _related_news_finder is None:
        with _lock:
            if _related_news_finder is None:
                from src.services.writer.related_news import RelatedNewsFinder

                _related_news_finder = RelatedNewsFinder(repository=get_vector_repository)

    return _related_news_finder


def get_article_writer():
    """
    The writer's model: WRITER_LLM_MODEL, or LLM_MODEL when unset, with
    its own timeout - an article is many times a verdict's output.
    """

    global _article_writer

    if _article_writer is None:
        with _lock:
            if _article_writer is None:
                from src.services.llms import LLMClient
                from src.services.writer.article_writer import ArticleWriter

                _article_writer = ArticleWriter(
                    LLMClient(
                        model=settings.WRITER_LLM_MODEL or settings.LLM_MODEL,
                        timeout=settings.WRITER_LLM_TIMEOUT,
                    )
                )

    return _article_writer


_draft_fact_checker = None


def get_draft_fact_checker():
    """
    The draft's own fact-check (services/writer/draft_fact_check.py): each
    cited sentence against its sources' excerpts, by MiniCheck in inference/.
    Shared by generation, review, rewrite and POST /drafts/{id}/check.
    """

    global _draft_fact_checker

    if _draft_fact_checker is None:
        with _lock:
            if _draft_fact_checker is None:
                from src.services.writer.draft_fact_check import DraftFactChecker
                _draft_fact_checker = DraftFactChecker()

    return _draft_fact_checker


def get_draft_writer():
    """
    Backs POST /drafts: the analysed article (through the reader's index
    and the lake), the related news and the writer. The draft store is
    passed per call, not held, so a test's store over tmp_path is the one
    written to.
    """

    global _draft_writer

    if _draft_writer is None:
        with _lock:
            if _draft_writer is None:
                from src.services.trends.angles import AngleFinder
                from src.services.trends.ledger import trend_ledger
                from src.services.writer.analysed_article import AnalysedArticles
                from src.services.writer.draft_writer import DraftWriter

                _draft_writer = DraftWriter(
                    articles=AnalysedArticles(get_reader_index(), get_datalake_repository()),
                    related=get_related_news_finder(),
                    writer=get_article_writer(),
                    # A draft from a trend: which trend, and its angles
                    # (docs/decisions/trends.md). Nothing is built until one is.
                    ledger=trend_ledger,
                    angles=AngleFinder(),
                    # The draft's own fact-check, before its review (2026-11-17).
                    checker=get_draft_fact_checker(),
                )

    return _draft_writer


_draft_rewriter = None


def get_draft_rewriter():
    """
    Backs POST /drafts/{id}/rewrite (src/services/writer/rewriter.py).
    Rewrites with the writer's model and holds each rewrite to the
    writer's rules, so it is built on the writer itself; reviews the new
    text with the draft reviewer, so a rewrite is scored by the same
    instrument as the text it replaced.
    """

    global _draft_rewriter

    if _draft_rewriter is None:
        with _lock:
            if _draft_rewriter is None:
                from src.services.writer.rewriter import DraftRewriter

                _draft_rewriter = DraftRewriter(
                    writer=get_article_writer(),
                    reviewer=get_draft_reviewer(),
                    checker=get_draft_fact_checker(),
                )

    return _draft_rewriter
