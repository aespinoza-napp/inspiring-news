# Storage: three layers with lineage

> Extracted from CLAUDE.md. Read this before touching
> `src/repositories/datalake_repository.py`, `lake_backend.py`, or the
> `_store_*` methods on `AnalysisService`.


The pipeline writes into a three-layer lake under `settings.LAKE_PATH`
(`data/lake/`, gitignored) via `src/repositories/datalake_repository.py`
(`DataLakeRepository`) — **one write per stage, as that stage completes**,
not one write of everything at the end:

| Stage | Writes |
|---|---|
| extraction | `raw/` |
| enrichment | `processed/` (metadata + embedding, `fact_check` still null) |
| verification | `exploitation/`, and rewrites `processed/` with the report |

That ordering is the point: a fact-check that crashes (SearXNG down, LLM
timeout) no longer discards an enrichment that already cost the whole NLP
stack, and a failed enrichment no longer discards the fetch. Each write is
independently fail-soft — a failure at one layer is reported as its own
`store_failed` phase and does **not** stop the next layer, which simply
loses its parent link. `persist_all()` still exists for callers that
already hold a finished result (batch re-processing, tests); the live
pipeline does not use it.

The verification stage writes `processed/` a second time to attach the
report. That is not a duplicate record: ids are `uuid5(layer, article,
run)`, so both writes address the same document, while the append-only
manifest logs both — the audit trail reads "written after enrichment,
updated after verification". The full evidence and rejected candidates
live there rather than in `exploitation/`, which stays flat for serving.

The three layers:

- `raw/` — `RawRecord`: the extracted `News` plus fetch metadata. Nothing
  model-derived, so it stays valid when every downstream model changes.
- `processed/` — `ProcessedRecord`: the full `EnrichedArticle` and its
  `FactCheckReport`, rejections included. This is the layer you re-derive
  from, not the one you serve.
- `exploitation/` — `ExploitationRecord`: one flat, denormalised,
  ready-to-serve document. No embedding (it points at the Qdrant point id
  instead), no rejected candidates; the editorial decision is precomputed
  as `publishable` (validation passed and the verdict is not FALSE or
  MISLEADING — UNVERIFIED does *not* block, it is the common outcome with
  a local model).

Every record carries a `Lineage` (`src/models/storage/lineage.py`):
`run_id` (one per `analyze()` call), `article_id`, `content_hash` (sha256
of the body — the join key across layers and the dedupe key across runs),
`parent_layer`/`parent_record_id`, `pipeline_version`, the git revision,
and the model versions in play. Record ids are `uuid5(layer, article,
run)`, so re-running a persist step overwrites its own records instead of
duplicating them — the stage is idempotent and safely retryable.
`DataLakeRepository.trace(article_id)` walks the whole chain, using the
append-only `data/lake/_manifest.jsonl` audit log (one line per write) as
the history, since records themselves only show current state.

Storage is behind an interface (`src/repositories/lake_backend.py`'s
`LakeBackend` protocol; `JsonFileLakeBackend` is the default, with atomic
temp-file + `os.replace` writes because the persist stage runs in
FastAPI's background threadpool). Moving the lake to MongoDB/Postgres/S3
means writing one class with five methods — no pipeline change. 

`AnalysisService` does the staging in `_store_raw`/`_store_processed`/
`_store_verified` (all funnelled through `_store`, which owns the
fail-soft try/except and the phase events). `AnalysisService.lake` has
**no default**, like `fact_checker` and for the
same reason: it is the other collaborator that writes outside the
process, and a default would mean every test constructing an
`AnalysisService` silently wrote into the real data directory. The app
passes the container singleton (`get_datalake_repository()`); `None`
switches the stage off, as does `settings.LAKE_ENABLED=false`. The stage
is **fail-soft** — a storage error is reported as a `store_failed`
phase and logged, and the analysis still completes, because a failed
write must not discard a result that already cost a scrape, an enrichment
and one LLM call per claim. Read it back over
`GET /storage/{layer}`, `GET /storage/{layer}/records/{record_id}` and
`GET /storage/trace/{article_id}`.

Note the lake is deliberately *not* the legacy `data/raw` and
`data/processed` directories: those hold bare `News`/`EnrichedArticle`
JSON written ad hoc by scripts and `LocalRepository`, with no lineage,
and must not be mixed with lake records.

- `AnalysisService` (`src/services/analysis_service.py`) also caches `/analyze` results by URL under `settings.CACHE_PATH` (`AnalysisCache`) — a repeat request for the same URL returns the cached result instantly (`cached: true` in the response) instead of re-running everything; pass `forceRefresh` to bypass it. Cache entries are stamped with `AnalysisCache.SCHEMA_VERSION` and an older stamp is treated as a miss — the cache never expires and a hit never rewrites the entry, so without that an entry written before a response-shape change would be served forever. **Bump `SCHEMA_VERSION` whenever the dict returned by `AnalysisService.analyze()` changes shape.** `POST /analyze` catches per URL, not per batch: `AnalysisService` only handles extraction failures internally, so anything raised later used to discard the completed results for every other URL in the same call.

**Lazy construction, on purpose.** `src/container.py`'s `get_vector_repository()`/`get_enrichment_pipeline()`/`get_fact_checker()`/`get_claim_service()`/`get_enrichment_service()`/`get_analysis_service()`/`get_text_corrector()` all build on first use, not at import time. Two independent reasons this matters, both learned the hard way this project's history: (1) `NewsEnrichmentPipeline`/`TextCorrector` eagerly load transformer models (GLiNER, sentence-transformers, the sentiment classifier) — real seconds of work — and `uvicorn --reload` re-imports `container.py` in a fresh subprocess on every file save, so eager construction meant every single reload re-paid that cost; (2) `QdrantClient`'s local mode takes an *exclusive* file lock on `settings.QDRANT_PATH` — eager construction meant every reload (or literally any other process briefly touching that directory) could crash the *entire app* on import, not just the feature that needed Qdrant. If you add a new heavy/Qdrant-touching service to the container, make it lazy the same way — don't call it directly as an eagerly-evaluated argument either (e.g. `background_tasks.add_task(fn, get_x(), ...)` calls `get_x()` immediately, synchronously, in the request handler; pass the factory itself and call it inside the background function's own try/except, per `job_runner.py::run_analysis_job`).

The lazy-init checks are guarded by `_lock`, a `threading.RLock()` — it must stay reentrant, not a plain `Lock()`. `get_analysis_service()` acquires `_lock` and then, while still holding it, calls `get_vector_repository()`/`get_enrichment_pipeline()`, which also acquire `_lock`; a plain `Lock` self-deadlocks on the very first call (reproduced live: a job stuck forever on "initializing", no error, no timeout). The lock also matters for concurrency: two `/analyze/jobs` requests arriving close together (e.g. React 18 dev-mode Strict Mode's double-effect-invoke) run in FastAPI's background threadpool and can otherwise race to open Qdrant's exclusive-lock storage path at the same time — one fails with "already accessed by another instance" even though only one process is involved. See `tests/test_container.py` for both regression tests.

`get_fact_checker()` is a singleton shared by `/analyze` and `/verify-claim`: it owns the `VectorRepository` (one Qdrant client per process) and an `EmbeddingService`, and two instances would be two chances for the two entry points to reach different verdicts. `get_claim_service()` likewise borrows `get_enrichment_pipeline().entities` rather than loading a second GLiNER.

## Checking that it holds together

`src/services/lake_integrity.py` (`./scripts/check.sh lake`, `GET /lake/integrity`,
the button on `/trace`), read-only. **Errors**: a record's id is not the one its
run and article derive; a parent that is missing or of another run; a body that
does not hash to its lineage's `content_hash`; a served verdict or confidence
that is not its report's; publishable with a blocking verdict or without
passing admission. **Warnings**: outside the manifest, no parent link (allowed
by design), no code revision.

Its first run, 2026-11-03, over the dev lake: 37 records, 13 runs, 48 manifest
entries, **0 errors** and 37 warnings, all one thing: no record could say which
code produced it, since the container has no `.git`. The image now carries
`CODE_REVISION` (a build argument; `scripts/stack.sh` sets it). Each run's
lineage also holds every threshold it resolved to (`Lineage.thresholds`), since
the overrides alone cannot say what a default from this machine's `.env` was.

The gold set has its own checks: `tests/test_gold_set_integrity.py`.

## Imports

**The site itself, without an export, since 2026-12-01:**
`./scripts/update_app.sh` reads its published posts from its API and
`POST /imports/site` brings in what is new or changed, by the same rules as
below (`docs/decisions/news-map.md`, "Only the site's posts, and one
command"). What follows is the export, still how private posts and drafts
come in.

**The news the pipeline proposes, since 2026-12-02:** `./scripts/update_news.sh`
(also the last step of `update_app.sh`) and `POST /imports/news` bring in the
AI's picks of a discovery round per topic group, fetched from the web, by the
same rules: enriched, unchecked, never publishable, never evidence. An
article the lake or the graph already holds is never fetched or written
again, nor one a full check is running for (`services/imports/news_sync.py`;
`docs/decisions/news-map.md`, "The news the pipeline proposes").

A WordPress export comes in through `POST /imports/wordpress`
(`services/imports/`, `scripts/import_wordpress.py`): the text in the file, never
a fetched page, through the same three layers as any analysis, the file's post
id, status, categories, tags and linked sources in the raw record's metadata.
Not fact-checked unless `verify=true`; then not publishable
(`_is_publishable`, rejection reason `imported_not_checked`), and not
remembered in the vector store. `data/imports/<id>/snapshot.jsonl` is the posts
as read, with each text's sha256: two runs worked on the same data when those
agree. Git ignores `backend/data/imports/`: the export holds private posts.

**Since 2026-11-20, asked for by the author**, three things changed. Each one
means an import before that date and one after it did not read the same text:
their content hashes differ for the 104 posts that list their sources.

- **A post's list of sources is not its text.** "Fuentes:" and the outlets
  after it, "Fuente original: <link>", or an untitled run of links to other
  sites closing the post (`wordpress.split_sources`) are cut before anything
  reads the text, and kept as `source_list` in the raw record's metadata,
  item by item with its link. Read as text, the outlets were among the
  story's names, and GLiNER read the heading "Fuentes" as a person's surname
  in 5 posts. On the export of 2026-11-03, 104 of the 187 published posts list
  sources, 433 items, 382 with a link. A sentence that starts "Fuentes de la
  catedral resaltan..." is the story's own (no colon), and so is a heading
  followed by a paragraph.
- **The photos.** Every post's featured photo (its `_thumbnail_id`, an
  attachment of the same export) and those in its text, with alt text,
  caption and the sizes WordPress made, are `images` in the metadata, and the
  featured one is the article's `image_url` and `image_alt`, which the
  processed record and the graph's Article now keep (until then a fetched
  page's lead image stopped at the raw record). The export holds no image
  bytes: `scripts/wordpress_images.py` downloads them into
  `data/imports/<file name>/images/` with a `manifest.json` (897 files, 319 MB
  for 187 posts in three sizes, 2026-11-20). `scripts/optimize_map_photos.py`
  then makes WebP copies in the sizes the universe shows (150 px, 480, 768,
  at most 1600), listed in the same manifest beside the PNGs: 1,312 copies in
  59 s on 23 Nov, the 768 px and thumbnail sizes 82 MB as PNG and 12.5 MB as
  WebP. Run it again after `wordpress_images.py` to make the new photos'
  (`docs/decisions/news-map.md`, "Photos that wait for the reader"); since
  2026-12-01 that keeps the copies already listed, and both put the manifest
  in place whole, because the running map reads it.
- **An unverified import keeps its entities** (`unchecked_entities`): the
  rule of 17 Nov (`docs/decisions/writing.md`, "Checked twice") would
  otherwise give it none, since it never checks out, and its names are what
  joins its posts in the graph. A verified import follows the rule. Kept as
  it is by the author's decision on 25 Nov: nothing is drafted from an
  unverified import, and without its names the universe would join its
  posts by topic alone.

## Judgements

Every judgement made on `/discover` - what was sent, recorded, marked not
for us, and why - is kept in `data/lake/judgements/` (2026-11-26,
`services/selection/judgements.py`): `events.jsonl`, append-only, one line
per judgement with the list it was made from, and `dataset.jsonl` /
`dataset.csv` rebuilt from it alone. Outside the three layers on purpose:
a judgement is about a candidate a feed listed, usually never fetched, so
it has no article lineage; it joins the layers by `key` (host and path,
the reader id). `docs/decisions/selection.md`, "Every judgement, one
dataset in the lake".

## The job journal

The lake keeps *results*. Everything a run does on the way — the queries it
sent, every source that came back, the rating each one got — used to exist
only as phase events in `JobStore`'s memory, so a crash, a restart or a run
that failed halfway lost exactly the part needed to understand a bad
verdict. `src/services/job_journal.py` (`JobJournal`) appends each of them
to `data/lake/journal/<job_id>.jsonl` **as it happens**: one line per
`created` / `event` / `result` / `error`, so a run that dies keeps
everything up to that point.

- It is written from `JobStore`, the single place every job event passes
  through, outside its lock. Fail-soft: a full disk must not stop the
  analysis it records.
- `JobStore.get` falls back to it for a job this process no longer holds,
  so `GET /analyze/jobs/{id}` still answers after a restart. A file with no
  terminal line is reported as **failed: interrupted**, never left looking
  like it might still be running.
- The id in that URL comes from the client, so it is matched against
  `[0-9a-f]{32}` before it can reach a path.
- Like the lake, it has **no default**: `src/main.py` attaches it in the
  FastAPI *lifespan*, which `TestClient(app)` does not run unless used as a
  context manager. Do not build one into the container — every API test
  would start writing into the real lake.
- Not journalled: `/analyze` (synchronous, no phases) and anything before
  a job exists.
- `JobStore.list()` (behind `GET /analyze/jobs`) lists only jobs held in
  memory. Earlier runs are readable by id, not browsable.

After the lake, the same run is written into Neo4j (`AnalysisService._store_graph`) - last, and fail-soft, because the lake is the record and the graph is a view of it that `POST /graph/sync` can rebuild from `processed/`. See `docs/decisions/graph.md`.

