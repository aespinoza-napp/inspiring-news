# Backend

Loaded when working under `backend/`. The root `CLAUDE.md` holds the
invariants and the check command; this file is the map.

## Commands

Dependency management is `uv`. Run from `backend/`.

```bash
uv sync                                   # install
uv run uvicorn src.main:app --reload      # http://localhost:8000, /docs
uv run pytest tests/processors/nlp/test_claims.py    # one file
uv run pytest tests/processors/nlp/test_claims.py::test_name -v
```

Prefer `./scripts/check.sh` from the repo root for a full run.

**Running locally now takes two processes.** GLiNER, the sentiment
model and the embedding model live in `inference/`, not here, so the
backend needs that service reachable at `settings.INFERENCE_URL`
(default `http://localhost:8001`, same host-dev default pattern as
`LLM_BASE_URL`):

```bash
cd inference && uv run uvicorn src.main:app --port 8001   # first
cd backend   && uv run uvicorn src.main:app --reload      # then
```

Tests that need real models skip rather than fail when that service
isn't running - see `tests/conftest.py`'s `require_inference`.

`backend/.env` is required (`Settings` reads it via `pydantic-settings`);
`backend/.env-example` lists every key. `NEO4J_PASSWORD` has no default
and raises on startup. `Settings` creates
the `data/*` directories on import as a side effect.

## The pipeline

`src/workflows/enrichment.py` (`NewsEnrichmentPipeline`) runs the NLP
stack in `src/processors/nlp/` — keywords, entities, claims, topic
classifier, sentiment, quality, embeddings — into an `EnrichedArticle`.
Three of those (entities, sentiment, embeddings) are **Adapters over
`inference/`**, not local models: `EntityExtractor`, `SentimentAnalyzer`
and `EmbeddingService` keep their original signatures but delegate to
`src/services/inference_client.py`. Error handling differs per
component on purpose — entities degrade to `{}` (one weak signal among
several in claim scoring), sentiment and embeddings **raise**
`InferenceUnavailable` (they feed the stored record, the tone scores and
duplicate detection, where a silently empty result corrupts a decision).
`TopicClassifier` also scores each matched topic's own keywords (`src/config/topics.py`) against the article by embedding similarity and counts literal mentions (`TopicPrediction.keywords`); the keyword vectors are embedded once per process in one batched call. `yake` keywords and `textstat` quality stay local — no model to move.
`AnalysisService` then runs two separate modules over it, in order:

- **Entities after the check** (2026-11-17): `process(..., article_entities=False)`
  leaves the article-level entity pass for after the fact-check, which runs it
  only when the article checked out (`AnalysisService._entities_if_verified`,
  the lake's `is_publishable` rule; phases `article_entities*`). The check reads
  the sentences' own entities meanwhile (`fact_checker.sentence_entities`).
  `docs/decisions/writing.md`, "Checked twice".
- `src/services/admission/` (`AdmissionFilter`) decides whether the
  article is worth checking: **since 2026-12-10 only whether it is a
  duplicate** (`duplicate_detector`, a Qdrant similarity search). Its topic
  and tone gates were removed by the author: every analysed article is
  picked first, on `/discover`, by a person or the AI, and the gates
  turned editors' picks away (3 of 13). `positive_impact` and
  `devastation` stay as the draft review's tone scores. A duplicate never
  reaches the fact-checker; an import (`analyze_news(verify=False)`) asks
  no admission at all. `DuplicateDetector.remember` stores an admitted
  article **after** its fact-check — earlier, it would be found as
  internal evidence for its own claims. See its README.
- `src/services/fact_checker/fact_checker.py` (`FactChecker`) knows
  nothing about admission. It orchestrates `claim_selector.py` → then, **per claim and in this
  order**, `retrieval/evidence_retriever.py` (SearXNG web hits via
  `retrieval/search_provider.py` merged with internal corpus hits from
  `retrieval/vector_retriever.py`; `retrieval/scraper.py` fetches full
  text for top web hits) → `ranking/ranking_retrieval.py` →
  `verification/llm_verification.py` →
  `verification/confidence_scorer.py`. Result: a `FactCheckReport`,
  aggregated worst-case-wins (`FALSE > MISLEADING > UNVERIFIED > TRUE`).
- **Claims run concurrently; a claim's own stages do not.** Each stage
  consumes what the previous one produced, so there is nothing to
  overlap inside a claim. Between claims there is nothing shared.
  `docs/decisions/concurrency.md` has the ceilings, the deadlock rule and
  why `bounded_map` preserves input order (evidence indices are what the
  LLM cites by number).
- `retrieval/query_builder.py` plans **three** queries per claim — anchor
  (who and what), proposition (what is being asserted) and refutation —
  run concurrently and fused by reciprocal rank. The anchor query alone
  retrieves the claim's *subject*, which is how a claim mentioning ACME
  came back FALSE at 83% citing pages on the Greek etymology of the word.
  `services/fact_checker/terms.py` is shared by query building and by
  lexical ranking on purpose: one judgement of what a claim is about.
- **The pertinence gate**, in `EvidenceRanker.rank`, cuts a source that
  does not address the claim *before* the LLM sees it, so it cannot be
  cited, counted or corroborated. Per-run
  (`evidence_min_pertinence`) because it is the knob that trades a
  confident wrong answer for an honest `UNVERIFIED`.
  `docs/decisions/retrieval.md`.
- `ConfidenceScorer` **forces `UNVERIFIED`** when no evidence was
  retrieved or the LLM cited nothing, keeping the raw verdict visible.
  This is the guardrail that stops a cheap local model bluffing — don't
  weaken it.
- Every stage takes an optional `on_phase(phase, data)` callback. This
  backs the job-polling API and the Live screen. Claim checking emits,
  in order **within one claim**: `retrieving_evidence`, `searching_web`
  (the queries and what each one asks, **before** the search runs),
  `web_results` (every hit with its engines), `scraping_sources` /
  `sources_scraped`, `evidence_retrieved`, `evidence_ranked` (each
  source's relevance and the four factors behind it), `verifying_claim`,
  `claim_checked` (verdict plus each source's stance, quote and whether
  it was cited). The first, and the events inside
  `EvidenceRetriever.retrieve`, exist because those sub-stages are the
  slowest in the pipeline. Per-source detail goes through
  `fact_checker/progress.py::source_summary`, which never includes a
  scraped body — events are held in memory, polled every second and
  journalled.
- **Every claim reports where its seconds went** (2026-10-22), as extra
  fields on those same events, no new phase: `web_results.queryTimings`
  (each query's seconds, results and how it was answered -
  `SearxngClient.last_route`) and `.timings` (claim embedding, search,
  internal corpus, pre-rank); `sources_scraped` each page's seconds and
  outcome; `evidence_ranked.seconds`; `claim_checked.timings` (retrieval,
  ranking, `llmWait` - queued behind another claim's call - `llm`, total),
  `.llm` (model, tokens) and `.deadline`. The model call's record comes
  from `LLMClient.last_call()`, per thread. The frontend's
  `TimingBreakdown` draws them; the harness record keeps `search`, `pages`,
  `llmWait` and `llmCall` in `latency`.
- **A claim can have a deadline** (`claim_deadline_seconds`, 0 = none;
  `fact_checker/deadline.py`): pages are waited for until half of it
  (`bounded_map(timeout=, late=)` - late pages keep their snippet, input
  order kept), the model gets the rest (`complete_json(timeout=)` covers
  the permit wait too, `BoundedResource.permit(timeout=)`), and running out
  is `llm_unreachable` ("not checked") with a stage note, never a verdict.
  No second look under a deadline. The speed switches beside it -
  `verifier_answer`, `evidence_prerank`, `ranking_text`,
  `fetch_evidence_pages` - and the presets that combine them
  (`data/evaluation/thresholds/fast.json`) are in
  `docs/decisions/performance.md`, "The 20-second fact-check".
- **What a verdict means is a threshold too** (`verifier_rules`):
  `original` is the prompt as it always was; `stated` defines each verdict
  by what a source states, adds the `silent` stance (`EvidenceStance`),
  and `ConfidenceScorer` turns a FALSE no cited source contradicts, or a
  TRUE none supports, into UNVERIFIED (`holds_to_stances`).
  `verifier_answer=per_source` - **the default since 2026-10-22** - asks
  one short question per source (`verification/per_source.py`) and makes
  the verdict the side more outlets take, a tie UNVERIFIED; the scorer
  does not split its TRUE into PARTIALLY_TRUE. Its calls run on the
  claim's own thread, because the harness meters calls by thread. Tests
  written against the single-call list verifier say so with
  `pytest.mark.usefixtures("list_verifier")` (conftest). Compare verifiers with
  `cli run --replay <run>` (same evidence, `docs/decisions/evaluation.md`,
  "Replay"), never with two searched runs.
- **A source is compared with the claim's sentence before it is weighed**
  (2026-11-03, `evidence_independence`, on by default):
  `fact_checker/independence.py`, in `_judge`, so a replay and a second look go
  through it. One repeating the sentence word for word is rejected, since a copy
  says nothing independent; one carrying it with a short detail changed makes
  the claim FALSE without asking the model, unless a copy also exists. Outlets
  are counted by `fact_checker/outlets.py` (registrable domain and a few
  aliases), not by host; reliability ratings stay per host.
- **A claim can be restated before it is searched** (2026-11-03,
  `claim_restatement=standalone`, off by default):
  `fact_checker/restatement.py` asks the model, from the headline, the
  opening and the sentence, for the one checkable statement - for reported
  speech, the fact inside the quote - and the stages after it search and
  judge `working_claim(...)`, while the check and every event keep the
  sentence as `claim`. Held to the sentence without a model (no invented
  number, no question, no dropped figure), else the sentence as written
  with a `note`. Events `restating_claim` / `claim_restated`;
  `FactCheck.restatement`. `docs/fact-checking-changes.md` section 10.
  An opinion with a speaker is judged as their having said it
  (`opinion_claims: attribution`, `ArticleContext.attributed_to`): a
  "contradicts" counts only with a quote naming them (section 16).
- **Across claims those events interleave**, because the claims run at
  once. Two things make a client's life possible and both are
  load-bearing: `claims_selected` carries the whole claim set with
  indices before any check starts, and every per-claim event carries
  `claimIndex` as well as `claim`. The callback itself is serialised for
  you (`FactChecker._serialised`) so the job runner's phase timers and
  the journal's list append keep their single-threaded contract.
- `Evidence.reliability_known` says whether `reliability_score` is a rating
  we hold for that domain or just `RANKING_DEFAULT_RELIABILITY`. Do not
  draw an unrated 0.5 like a real one.

## Language

7 of the 12 sources publish in Spanish, so the NLP stack branches on
language: `src/config/lexicons.py` holds per-language word sets (entries
ending `*` are prefix matches — Spanish is heavily inflected), and
`src/processors/nlp/language.py` detects `en`/`es` by stopword frequency.
`News.language` is set at extraction, carried into `EnrichedArticle`, and
drives `QualityAnalyzer`, `ClaimExtractor`, `KeywordExtractor` (yake) and
the `textstat` readability formula. An unsupported language falls back to
English rather than raising. See `docs/decisions/incidents.md`.

## Entry points (`src/api/routes.py`)

| Endpoint | Notes |
|---|---|
| `POST /analyze` | Synchronous, N URLs. Catches per URL, not per batch. Behind `STORAGE_API_KEY` when set, like every endpoint that runs the pipeline (see Security). |
| `POST /analyze/jobs` + `GET /analyze/jobs/{id}` | What the frontend uses. Starting a job (and `/analyze/jobs/batch`) takes the key; polling one by id does not - its uuid4 is the capability. `job_store.py` is in-memory, single-process. `job_runner.py` bridges `on_phase` into it and logs per-phase timing at INFO. Every event is also appended to the job journal (`docs/decisions/storage.md`), and `GET /{id}` falls back to it after a restart. |
| `GET /analyze/jobs` | What is running and what ran recently, for the Live screen: active jobs with every event, finished ones as a summary (`events: []`, `result: null`, `eventCount`). In-memory jobs only. Behind `STORAGE_API_KEY` when set — it enumerates every job id, which used to be an unguessable capability. |
| `POST /verify-claim` | One claim, no article. Runs `FactChecker.check_claim()` — the pipeline's own stage made public so the two cannot drift. Skips admission and claim selection: those judge an *article*. Still answers synchronously, but is registered as a `kind: "claim"` job so the Live screen shows it and the journal keeps it. Behind `STORAGE_API_KEY` when set. |
| `POST /enrich` | NLP stage alone over supplied text, or over a `url` fetched with the analyzer's own extractor. `extraction` reports the title, author, date and body it started from and where each came from (`supplied` / `extracted` / `missing`). **Side-effect free** — nothing written to the lake. Behind `STORAGE_API_KEY` when set. |
| `POST /correct` | `readability` and `coverageVerification` are deterministic; the other 5 come from one LLM call. Behind `STORAGE_API_KEY` when set. |
| `POST /ingest` + `GET /ingest/sources` | Discovery over the configured sources, queuing each new article (not already in the lake, at most `perSource`) as an analysis job with purpose `ingestion`; `groups` (up to 3 of `TOPIC_GROUPS`) reads only those groups' sources, for their topics. `GET` lists the sources with their `groups`, the five groups with their topics and source counts, and the limits. Manual only; behind `STORAGE_API_KEY`. `services/ingestion_service.py`, `docs/decisions/scraping.md`. |
| `POST /ingest/rounds`, `GET /ingest/rounds[/{id}]`, `POST /ingest/rounds/{id}/more`, `POST /ingest/rounds/{id}/ai-selection`, `POST /ingest/rounds/{id}/queue`, `POST /ingest/rounds/{id}/person-selection`, `GET /ingest/rounds/{id}/photos/{name}`, `POST /ingest/rounds/{id}/reject`, `GET /ingest/feedback`, `POST /ingest/feedback/forget` | The selection step behind `/discover`: a round lists new articles from the sources of 1-3 topic groups with their feed title and summary (feeds and section pages only), ranked best first by the story's own reading, its fit with the groups, its source's record in the round's screen and its reliability rating (`services/selection/ranking.py`), the first two weighed against each other by the round's optional `topicEmphasis` (0-1, by default 0.6, favouring the topic; a request parameter passed per call, not a threshold) and recorded with the round; the best `listed` (20) are shown, `more` shows the next, up to 40 (a trending round keeps 20 in all, whatever its groups: `TRENDING_MAX`), and only shown ones can be chosen; the AI selection scores them from those (LLM, background thread, one at a time, 202 then poll the round); the queue sends at most 20 of the round's own candidates to analysis (purpose `ingestion`), once, recording who chose and how far the AI's proposal was kept - refused (409) while the AI reads the round. `POST .../person-selection` records a person's own choice of at most 5, once, blind or not (worked out here), to compare with the AI's 5 (`comparison`, kept with the round); `GET .../photos/{name}` serves the compared picks' photos kept beside it (`selection/photos.py`). Every candidate carries its feed's picture as a link (`image`). `POST .../reject` marks a candidate not for us (why, `site` to block its site, `undo`): it stays in its round, and every later round of the edition leaves it out and lowers stories like it - by a share of their lean toward the marked ones, from 3 marked and 3 chosen, left out over 0.08 from 40 and 20 (`selection/feedback.py`, measured by `experiments feedback`); `GET /ingest/feedback` lists what was taught, `POST /ingest/feedback/forget` takes one back. Rounds persist in `lake/stats/selection/`. Every judgement is also logged in `lake/judgements/` as one dataset (`selection/judgements.py`): `GET /ingest/judgements` counts it, `/events` is the log, `/dataset?format=jsonl|csv` the labelled rows. Behind `STORAGE_API_KEY`. `services/selection/`, `docs/decisions/selection.md`. |
| `GET /scraper/stats` | Every extraction attempt this process (and, via `lake/stats/scraper_requests.json`, previous ones) made, per domain, by outcome and purpose. Recorded in `ExtractorService` into the shared `request_stats`; strategies report *why* through `attempt()`. Behind `STORAGE_API_KEY` when set. |
| `GET /scraper/articles` | Articles stored in the lake, per domain: raw records, unique URLs, how many arrived with a title / author / date, and how many went on to processed / exploitation / publishable. Read from the lake (`services/scraper/article_stats.py`), no second counter; since 2026-12-01 again only when a record's file stamp moved (`ArticleStatsCache`), because the page asks every 10 s. Behind `STORAGE_API_KEY` when set. |
| `GET /scraper/freshness` | How long articles take to reach us after they are published, per source: published -> first seen by ingestion -> fetched -> publishable, in hours, between precise times only (the feed item's time, else the page's `article:published_time`); date-only articles in days, apart; negative lags counted, not averaged. Joins the lake with `services/scraper/sightings.py` (when ingestion first saw each URL, `lake/stats/sightings.json`). `services/freshness.py`. Behind `STORAGE_API_KEY`. |
| `POST /scraper/probe` + `GET /scraper/probe` | Is each source up: its feed, its topic section pages (`strategies/topic_pages.py`, also discovery's last step) and a sample of real extractions (purpose `probe`), plus one SearXNG query per language reporting which engines answered. Background thread, 409 while one runs; last report in `lake/stats/source_probe.json`. `services/scraper/source_probe.py`, `docs/decisions/scraping.md`. Behind `STORAGE_API_KEY` when set. |
| `GET /storage/*` | Read the lake. Behind `STORAGE_API_KEY` when set. |
| `GET /lake/integrity` | Whether the lake holds together, read-only: every record's id, parent, body hash, and each served verdict against its report (`services/lake_integrity.py`; `docs/decisions/storage.md`). Opens every record: asked for, never polled. Also `./scripts/check.sh lake`. Behind `STORAGE_API_KEY`. |
| `GET /trace?q=` | One article's journey (`services/trace.py`), from a URL, a job id, a draft/story id or a reader id, all resolved to the reader id (host + path): the rounds that listed it, its jobs (`JobStore.find`: memory, then the journal's first lines), each lake run found from the **manifest** (`DataLakeRepository.manifest()`, which carries `source_url`) with only the matched raw and exploitation records opened, the reader's decision and the drafts. 422 for anything else, or a claim job. Behind `STORAGE_API_KEY`. Backs the frontend's `/trace`. |
| `POST /imports/wordpress` + `GET /imports/wordpress[/snapshot]` | A WordPress export (the `.xml`, as the body) into the lake and the graph **without a fact-check**, so every comparison after it works on the same articles: `?statuses=` (`publish` by default, the site as it is), `limit`, `verify=true` for the checked run on the same file later. Each post is enriched, with no admission since 2026-12-10 (it was recorded and decided nothing; a verified run asks the duplicate check); its exploitation record is never publishable; it is never remembered in Qdrant (it would be evidence for itself when verified later). Since 2026-11-20 a post's closing list of sources is cut from its text and kept as `source_list`, its photos are `images` (the featured one the article's `image_url`, into the graph), and an unverified import keeps its entities (`unchecked_entities`); `scripts/wordpress_images.py` downloads the photos. The posts as read, their results and a summary in `data/imports/<id>/`. Background thread in this process (it needs the Qdrant the app holds locked), 409 while one runs. `services/imports/`, `AnalysisService.analyze_news`, `scripts/import_wordpress.py`. Behind `STORAGE_API_KEY`. |
| `POST /imports/site` + `GET /imports/site` | The app in step with what the site publishes (2026-12-01, `services/imports/site_sync.py`, called by `scripts/update_app.py`). The body is **every** published post as `wordpress_site.read_site` reads them (it refuses anything less than the whole list). Each is `new`, `moved` (another address is another story: the category is in it), `changed` (its title, words or date, compared without WordPress's punctuation: its own modified date called 185 of 187 posts modified when 35 had a new title), `missing` from the graph, `kept` (fact-checked: never replaced unless `replaceChecked`) or `same`. Only the first four are brought in, like an export's posts (unchecked, never evidence, with their names), and one counts **only when the graph took it**, since that write is fail-soft. `data/imports/site/site.json` (`SITE_PATH`) is what the app shows with `MAP_SITE_ONLY`, each post with its text and list of sources since 2026-12-02 (served by `GET /map/articles/{id}/text`, the site's own posts only): a post taken down leaves it first; nothing is deleted from the lake or the graph. `dry=true` only plans; 409 while one runs or when over 5 posts and 10% are gone (`allowRemovals`), 422 for a list it cannot use, 503 without Neo4j. With `MAP_SITE_ONLY` and no list, `/map/*` answers 503, never every story. Behind `STORAGE_API_KEY`. |
| `POST /imports/news` + `GET /imports/news` | The news the pipeline proposes, into the database (2026-12-02, `services/imports/news_sync.py`, called by `scripts/update_news.py` and the discovery flow: `scripts/update_news.py`, step 8 of `scripts/update_app.py`). For each topic group (all five by default) a round as `/discover` makes one (`create_round`, marked `preset: "news"`), the AI's choice of it (`start_ai_selection`, polled, so a person's is waited for), then up to `perGroup` of its picks fetched (2, the most the AI proposes from one group: `AI_PICKS_PER_TOPIC`, the author's rule of 10 Nov) with the extraction cascade and brought in as the site's posts are: enriched, unchecked, never publishable, never evidence, with their names, counted only when the graph took it. A pick the lake or the graph holds by host and path is `stored`, never fetched or written (a graph node is MERGEd by URL: writing it again would replace a verdict); one an analysis is queued or running for is `analysing` (`JobStore.in_flight`); the graph is asked again just before the write. Each run in `data/imports/news/<id>.json`. 409 while one runs, 422 for an unknown group, 503 without Neo4j. The app does not show them with `MAP_SITE_ONLY`. Behind `STORAGE_API_KEY`. |
| `GET /healthz` | For an uptime monitor: inference, SearXNG, the LLM (serving `LLM_MODEL`) and Neo4j, asked at once, 3 s each. 200, or 503 naming what failed and how, never the error text - it is unauthenticated. `services/health.py`. |
| `GET /metrics` | Prometheus text: runs by outcome, time per stage (paired by `claimIndex`, not between consecutive events), verdicts, web searches by `results`/`empty`/`unavailable`. In-memory, from the job runner's `on_phase`. `services/run_metrics.py`. |
| `GET /graph/schema`, `/graph/presets`, `/graph/articles`, `/graph/related` + `POST /graph/query`, `/graph/sync` | The Neo4j graph: the schema with live counts, related articles (the read use-case), a read-only Cypher console (READ transaction, 10 s, 500 rows; `LOAD CSV` and admin procedures refused) and the backfill. 503 with the fix when Neo4j is down. Behind `STORAGE_API_KEY` when set. `src/services/graph/`, `docs/decisions/graph.md`. |
| `GET /evaluation/summary` | Everything the frontend's `/evaluation` page shows, read from `data/evaluation/` on every call: the labelled facts and their counts (verdict × topic group against the target, language, claim type, tier, human vs AI-labelled), the claim selector's precision from the daily batches in `queue/`, and each harness report's `metrics.json` passed through as written. Read-only; a broken file is listed, never fatal. Imports nothing from `labeller/` (its topic groups are held to the labeller's by a test). `services/evaluation_summary.py`. Behind `STORAGE_API_KEY` when set. |
| `GET /reader/articles` + `GET /reader/articles/{id}` | The reader view: publishable articles only (the newest run of each, keyed by host and path so a re-analysis keeps its link), filtered by topic and language, with facet counts and how many articles the lake holds at all; one article's claims, verdicts, sources and why each was trusted. Read from the lake through `services/reader/index.py`, which re-reads only records whose file stamp moved. Never a scraped body or the article's own. **Open on purpose**, even with `STORAGE_API_KEY` set: it is what the public page shows anyone. The Positive edition's only (`reader_edition`, also on `/reader/stories`): `edition=devastating` takes the key, and an article of another edition than the one asked for is a 404. |
| `POST /drafts` | The writer (`src/api/draft_routes.py`, `services/writer/`): a new article from a published one (`articleId` or `articleUrl`, else 404), in `es`/`en` (Catalan no longer offered since 2026-11-10; stored `ca` drafts still load), following the editor's `instructions`. 202 with the draft `busy: "generating"`; in the background (`DraftStore.run_in_background`) the analysed article's body and evidence pages are read from the processed layer, related news is found in the Qdrant corpus and through SearXNG (`!news` and general, DuckDuckGo fallback) and fetched through the extraction cascade, the sources are saved (`[1]` the analysed article, then related, then evidence), and one closed-world `complete_json` call writes title, subtitle, body and metadata, checked without a model by `draft_checks.py`. Per-draft tunables are `WriterThresholds`, not `PipelineThresholds`. Behind `STORAGE_API_KEY`. `docs/decisions/writing.md`, "Writing". |
| `POST /drafts/{id}/rewrite` + `GET /writing/targets` | The rewrite stage (`src/api/rewrite_routes.py`, `services/writer/rewriter.py`): the draft's current text rewritten by the writer's model (`ArticleWriter.complete`) under the writer's `CLOSED_WORLD_RULES` plus four of its own, guided by the metrics of its review below their targets (`RewriteTargets`, a pair of its own beside `WriterThresholds`, sent as `targets` under the metric keys; a metric whose summary is `UNAVAILABLE_SUMMARY` is neither met nor unmet). 202 busy `"rewriting"`; 409 busy, published, or with no review of the current text. Kept only past the writer's repairs and the review's proposal checks (`draft_reviewer.py`), with the sources: no source dropped, no citation moved, a new one only where its source's excerpt says it, no figure from nowhere, the same language; else nothing is saved and `error` says why. A kept one is a `"rewritten"` revision, reviewed at once, kept even if it scores worse; approved goes back to draft. `maxRounds` 1 (cap 3) while a target is unmet. `GET /writing/targets` (not `/drafts/targets`: shadowed by `GET /drafts/{draft_id}`) gives the defaults and the bounds. Behind `STORAGE_API_KEY`. `docs/decisions/writing.md`, "Rewriting". |
| `GET/POST /drafts/{id}/packages`, `GET .../packages/{pid}[/zip\|/files/{path}]`, `POST .../packages/{pid}/wordpress` | Ready-to-post packages of an approved or published draft (`src/api/package_routes.py`, `services/packages/`): WordPress `post.json`/`post.xml`, an Instagram carousel (1080x1350), story frames and TikTok photos (1080x1920, text inside the safe margins), captions, a video only with `ffmpeg`; a manifest per package under `PACKAGES_PATH`, a zip on download. The one network call is sending the post to `WORDPRESS_URL` as a draft, asked for and only with its keys. Instagram and TikTok are posted by hand. Behind `STORAGE_API_KEY`. `docs/decisions/writing.md`, "Packages". |
| `POST /drafts/{id}/check` | The draft's own fact-check of its current text (`services/writer/draft_fact_check.py`, 2026-11-17): each cited sentence against its cited sources' excerpts, by MiniCheck (`inference/` `/grounding`, Spanish read in English translation). 202 busy `"checking"`. Also runs after writing, at the start of a review, and before a rewrite's review; cleared by any change of text. **Approval needs it** (409 without one, or when it could not reach its model); unsupported sentences are listed, not blocking. Behind `STORAGE_API_KEY`. |
| `POST /drafts/{id}/restore` | `{revision: n}`, 0-based: an earlier revision's text and the review of that text back as a new `"restored"` revision (the model that wrote the text; not `"edited"`, which the published page discloses as a person's edit), so nothing is lost. Synchronous; approved goes back to draft; 409 busy, published or already current, 422 for no such revision. Behind `STORAGE_API_KEY`. |
| `GET/POST /publishing/enrichment` | The newsroom's own story enriched after it is published (2026-12-10, `services/publishing/enrichment.py`): publishing on the web channel starts it in the background, fail-soft, over the published snapshot, through `analyze_news(published_story=True)` - the lake's three layers under its public address (`PUBLIC_SITE_URL` + `/reader/stories/<id>`), enriched with its names, no admission, no check (`fact_check_skipped: "published"`, `written_from` the analysed article's URL), never remembered in Qdrant, never publishable as an analysed article; in its edition's graph as `Article {kind: 'story'}` `-[:WRITTEN_FROM]->` the article it rests on, `withdrawn_at` once unpublished. Without `PUBLIC_SITE_URL` nothing is enriched and `GET` says why; `GET` lists every published story and whether the lake has it; `POST` (202; `stories`, `again`) enriches the missing ones, 409 while one runs or without the address. Behind `STORAGE_API_KEY`. `docs/decisions/writing.md`, "Enriched after publication". |
| `/photos/*` | AI photos for an article (`src/api/photo_routes.py`, `services/photos/`, `docs/decisions/photos.md`): `POST /photos/sessions` (`text`, or a `draftId` whose title, subtitle and body without `[n]` are read) answers 202 while one LLM call (`PhotoPromptWriter`, Groq first, the article's first 6,000 characters) writes the prompt under the fixed rules (`preprompt.py`: the JSON, nothing the article does not state, no real person's likeness, no words saying a part of the frame is for text) and the current pre-prompt (`GET/PUT /photos/preprompt`, versions by the text's hash in `preprompts.json`); `POST .../prompt` asks again, `PUT .../prompt` keeps a person's edit as a prompt of its own; `POST .../photos` (model from `painter.MODELS` - `sd35-large` by default, `sd35-large-turbo`, `sd35-medium`, `flux-dev`, `flux-schnell` - GPU from `painter.GPUS`, aspect, steps within the model's range, guidance, none for the distilled ones, seed, 1-4) paints one at a time through `ModalPainter` (Modal's Python client with `MODAL_TOKEN_ID`/`MODAL_TOKEN_SECRET`, set in `.env_global` and copied by `scripts/init_env.sh`; the deployed `Painter` class of `inspiring-news-photos` by name, `with_options(gpu=)`, spawned and cancelled past `PHOTO_TIMEOUT`; "not deployed" says to run `./scripts/photos.sh deploy`; 422 naming the settings when unset; `tests/services/photos/test_photo_app_agrees.py` holds the model table to `imagegen/photo_app.py`'s), each photo recording its prompt, pre-prompt, model, GPU, device, seed, GPU seconds and cost at that GPU's price; `PUT .../photos/{pid}/judgement` (use / almost / reject, `reasons.py`, note) works while a later photo paints; `GET .../image`; `GET /photos/summary` (per pre-prompt, per prompt origin, the reasons by part, the cost and the measured seconds per step-megapixel per model and GPU); `GET /photos/dataset?format=jsonl|csv`. `PhotoStore` under `PHOTOS_PATH`, like `DraftStore` (one lock, atomic writes, busy released on restart). Behind `STORAGE_API_KEY`. |

All of these accept per-run `thresholds` overrides —
`docs/decisions/thresholds.md`.

**The edition** (`positive` | `devastating`, `src/config/editions.py`,
`docs/decisions/editions.md`) travels per call: `thresholds.edition` on an
analysis (labels, and no fact-check in the Devastating one; the tone gate
until 2026-12-10),
`edition` on `POST /ingest/rounds` (recorded; its queue analyses every pick
in it), `?edition=` on `GET /ingest/sources`, `GET /reader/articles` and
every `/graph/*` route (two Neo4j databases), and `edition` on `POST
/drafts` (else the article's, told by its topic label; the writer's, the
review's and the rewrite's voice). A source is an edition's by naming its
groups (`groups` / `devastating_groups`, `NewsSource.in_edition`).

## Storage

Three layers under `settings.LAKE_PATH`, one write per stage as that
stage completes. `docs/decisions/storage.md`.

Then the graph: `AnalysisService._store_graph` writes the article, its
entities, topics, claims, verdicts and evidence into Neo4j in one
transaction, fail-soft (`graph_storing` / `graph_stored` /
`graph_failed`). `AnalysisService.graph` has no default, like `lake`.
`src/services/graph/schema.py` declares every label and relationship;
`docs/decisions/graph.md`.

## Security

`src/services/scraper/url_guard.py` decides whether the server may fetch
a URL: http/https only, DNS resolved rather than trusted, private /
loopback / link-local / reserved addresses denied, infrastructure ports
blocked, redirects followed manually so each hop is re-checked. Disable
only for offline tests (`URL_GUARD_ENABLED=false`).

`STORAGE_API_KEY`, sent as `X-API-Key`, is the API key. Named for
`/storage/*`, the first thing it guarded; since 2026-10-02 it is required
by **every endpoint except `/healthz`, `/metrics` and polling a job by
id** - analyses, `/enrich` and `/verify-claim` (minutes of CPU, a
headless browser, other people's servers) included. A new route is
closed unless `tests/api/test_api_key.py::OPEN_ENDPOINTS` says, with a
reason, that it may be open. The frontend's server routes send it on every
call, so the browser never holds it. Unset leaves everything open — fine
on localhost, `src/main.py` warns at startup so it is never a silent
choice, and `docker-compose.prod.yml` refuses to start without it.
`docs/decisions/deployment.md`, "The front door".

## Layout

- `src/models/` — subpackages by domain: `core/`, `nlp/`, `scraper/`,
  `admission/`, `fact_checker/`, `corrector/`, `storage/`. No `__init__.py` anywhere.
- `src/container.py` — lazy singletons behind an `RLock`. Read
  `docs/decisions/incidents.md` before changing it; both the laziness
  and the reentrancy are load-bearing.
- `data/sources/*.yaml` — adding a source is a YAML file, not code.
- Two things called "raw" and "processed": the legacy `data/raw` and
  `data/processed` (bare JSON, no lineage, written ad hoc by
  `LocalRepository`) are **not** the lake's layers.

## Tests

`tests/` mirrors `src/` by subsystem. `tests/factories.py` builds
populated models; `tests/services/fact_checker/fakes.py` fakes every
external dependency; Qdrant tests use a temporary on-disk database
(`conftest.py::repository`).

`conftest.py::pinned_settings` pins every setting to its declared default
for the whole suite, so nothing depends on `.env` or the environment.

`tests/test_invariants.py` enforces the root `CLAUDE.md` invariants.

`tests/test_gold_set_integrity.py` reads the committed custom set: ids, labels,
the frozen split, altered facts beside their sources and carrying the AI marker
or, once reviewed, a complete `labelReview`.

`tests/test_fake_contracts.py` asserts every shared fake accepts what the
real collaborator accepts — five fakes drifted at once when thresholds
became per-call, each found by a `TypeError` days later.

`conftest.py::require_inference` skips any test needing a real model
when `inference/` isn't reachable. Real
*model* behaviour is tested in `inference/tests/` now; what these still
cover is backend correctly using a real inference service
(`TopicClassifier`'s semantic ranking, `EMBEDDING_DIMENSION` agreement,
the full pipeline handoff). Adapter behaviour itself — right endpoint,
right arguments, degrade-vs-raise — is tested with stubs and needs
nothing running (`tests/processors/nlp/test_entities.py`,
`test_sentiment.py`, `test_embeddings.py`,
`tests/services/test_inference_client.py`).

`tests/database/test_neo4j_live.py` carries the `neo4j` marker, excluded
by default like `slow`, and **fails** when Neo4j is down:
`./scripts/check.sh graph`. The graph's writer, reader, sync and routes
are covered in the default run against `tests/services/graph/
fake_graph_client.py`.
`tests/processors/nlp/test_pipeline.py` skips when `data/raw` is empty —
it enriches whatever real article sorts first there, so it can only
assert what holds for *any* article. Assertions about a specific
article belong in `tests/test_real_pipeline_integration.py`, which uses
committed input. `tests/test_full_pipeline_integration.py` is the one
test of the whole `analyze()` from a URL: every real stage, with only
SearXNG, the page fetches (`FakeFetcher`) and the LLM faked; it skips
without `inference/`. `tests/processors/nlp/test_all_news.py` carries the
`slow` marker (the whole corpus through the full stack) and runs via
`./scripts/check.sh slow` — which now also needs `inference/` up.
