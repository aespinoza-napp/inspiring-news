# CLAUDE.md

Guidance for Claude Code (claude.ai/code) working in this repository.

This file is injected into **every session**, so it holds only what is
needed on every session: how to navigate, what must not be broken, and
what is not true. Subsystem detail and the history behind each rule live
in `docs/decisions/`, linked below — read those when you open that area.

## Verify with one command

```bash
./scripts/check.sh           # backend + inference tests + frontend typecheck
./scripts/check.sh fast      # invariants only, seconds, no models loaded
./scripts/check.sh inference # the real models, in their own service
./scripts/check.sh slow      # the whole data/raw corpus, minutes
./scripts/check.sh graph     # the graph against a real Neo4j; fails if it is down
./scripts/check.sh gcp       # deploy/gcp/ applied to Floci (local GCP emulator); Docker only
./scripts/check.sh livecheck # the live-conversation listener, no models
./scripts/check.sh e2e       # built frontend in headless Chrome, stub backend
./scripts/check.sh universe-e2e # built universe in headless Chrome, synthetic stories
./scripts/check.sh lake      # the lake's lineage holds together (read-only)
```

`make check` / `make fast` / `make slow` do the same. Use these rather
than composing your own: the frontend is typechecked from a different
directory, and the slow tests are excluded by a registered `slow` marker
(`addopts` in `pyproject.toml`) rather than by a path flag nobody
remembers. **`./scripts/check.sh` is the definition of "done".**

Backend tests that need a real model skip when `inference/` isn't
running (`backend/tests/conftest.py::require_inference`) — `check.sh`
does not start it. To actually exercise those, bring it up first:
`docker compose up inference`, or `cd inference && uv run uvicorn
src.main:app --port 8001`.

## Repository layout

- `backend/` — Python/FastAPI scraping, enrichment and fact-checking
  pipeline. See `backend/CLAUDE.md`.
- `inference/` — model server owning GLiNER, the sentiment classifier
  and the embedding model. Backend reaches it over HTTP; it knows
  nothing about topics, thresholds or scoring. See `inference/README.md`.
- `frontend/` — Next.js 14 (App Router + TypeScript) UI. See
  `frontend/CLAUDE.md`.
- `universe/` — Inspiring News Universe, the readers' 3D news universe, a
  separate Astro + three.js app over the backend's `/map` and `/account` routes
  (`docs/decisions/news-map.md`, "The universe";
  `python scripts/preview_universe.py` to look at it, against the Docker
  backend; `--synthetic` for made-up stories). Since 2026-11-23 the map reads
  **every article of the positive graph** by default (`MAP_SOURCE=graph`,
  `MAP_GRAPH_SOURCE_ID` empty): the WordPress import and every analysis, each
  with the verdict the graph recorded ("Reading from the graph", "The whole
  graph"); `MAP_SOURCE=lake` is the published articles' map. `MAP_IMAGES_DIR`
  serves the import's downloaded photos ("Photos, and names without the sources").
  **Since 2026-12-01 the app shows only what the site publishes** (`MAP_SITE_ONLY`
  in `.env`, the author's choice for now): `./scripts/update_app.sh` after each
  publication does everything ("Only the site's posts, and one command"), and
  since 2026-12-02 also brings the news the pipeline proposes into the lake and
  the graph, unchecked and not shown (`--no-news` skips it). **Two flows since
  2026-12-10**, each with its own command: the published one
  (`./scripts/update_site.sh`: what inspiringnews.ai published, into the app)
  and the discovery one (`./scripts/update_news.sh`); `update_app.sh` runs both. A site post's panel
  shows its first paragraph and a link to the post, and every story a web of the names it shares ("The news the
  pipeline proposes, a story's words, and how it connects"). **Since 2026-12-14** the universe is laid out by
  the site's own sections (`site_layout.py`, "Buenas de la semana" in the centre), in the reader's language
  (es/en), with no verdict, no For you and no account, and the last month for the last week ("The site's own
  universe").
- `mobile/` — the readers' mobile app: **only a clickable prototype** (30 Nov 2026,
  `mobile/prototype/`), static, with real stories and a demonstration sign-in; no
  backend behind it. Its photos and its stories' words are not in git (public
  repository): `./scripts/update_app.sh` builds them and its stories from the
  site's posts (`build_stories.py`). Since 2 Dec a story can be listened to
  (Escuchar: the phone's own voice, the Web Speech API), and since that evening it wears the brand (`#effd2d`, the wordmark, the "In" icon), its map is a tree of what stories share, and the voice says a Resumen of the latest and explains the map. `check.py` tests it in Chrome and is not in
  `check.sh`. See `mobile/README.md`.
- `docker/` — compose (Neo4j, SearXNG, inference, backend) and the three
  Dockerfiles; `docker-compose.prod.yml` (+ Ollama, + the frontend) and
  `docker-compose.gcp.yml` (+ Caddy: `/healthz`, and the site over HTTPS
  behind a password) layer on top.
- `deploy/gcp/` — Terraform for the Google Cloud VM, its secrets,
  network, snapshots and alerts; `vm/bootstrap.sh` is what the VM runs
  on boot. Checked against Floci by `./scripts/check.sh gcp`.
- **No labeller since 2026-11-17.** The hand-labelled custom set is
  frozen as it stood: one file per fact in `backend/data/evaluation/manual/`,
  its joined file, `split.json` and the daily batches in `queue/`, all
  read as they are. The tool that wrote them (`labeller/`) and the
  backend's `/labelling/batch` were removed; the last commit with them is
  `0f31dc6`. New evaluation is on published sets
  (`docs/decisions/evaluation.md`, "One benchmark for every approach").
- `livecheck/` — listens to a conversation playing on this machine: words,
  who asks and who answers, whether it was answered, whether it is true, a
  report. Its own venv; reaches the fact-checker over `POST /verify-claim`.
  See `livecheck/README.md`.
- `imagegen/` — Stable Diffusion 3.5 (Large by default, Large Turbo, Medium)
  and FLUX.1 ([dev], [schnell]) on Modal, quantised (NF4) to fit 24 GB, scaled
  to zero: the opening photo of an article for `/photos`. Set up from
  `.env_global` (Modal token, Hugging Face token - every model is gated there -
  GPU, model) and deployed by `./scripts/photos.sh deploy`; the backend calls
  the class by name with the `modal` client, the GPU and model chosen per
  photo. **Never deployed from here**: checked by importing it with `modal`
  1.6.4, the backend against fakes. See `imagegen/README.md`.
- `docs/decisions/` — why things are the way they are.

## Navigation

| Looking for | Go to |
|---|---|
| The plan, and what is actually done | `docs/roadmap.md` |
| Claude Code in this repo: the skills (`/verify`, `/debug-verdict`, `/fact-check-change`, `/iterate-fact-check`, `/audit`, `/commit`, `/write-constructive-article`, `/write-devastating-article`) and hooks | `.claude/skills/`, `.claude/hooks/` |
| The thesis defence: likely questions, the structural gaps, what to do next | `docs/thesis-defense-brief.md` (3 Nov), `docs/audit-2026-10-28.md` |
| One article's journey across every stage (round → job → lake → reader → draft) | `/trace` (`frontend/CLAUDE.md`), `GET /trace`, `backend/src/services/trace.py` |
| Bringing the app up to date after a publication, in one command: the site's published posts by its API, what is new or changed into the lake and the graph, what was taken down out of the app, the photos, the prototype (the published flow alone: `./scripts/update_site.sh`) | `./scripts/update_app.sh` (`--dry-run` to look), `scripts/update_app.py`, `scripts/update_site.py`, `backend/src/services/imports/site_sync.py`, `wordpress_site.py`, `POST /imports/site`, `docs/decisions/news-map.md` ("Only the site's posts, and one command") |
| The news the pipeline proposes into the database in one command: a discovery round per topic group, the AI's picks downloaded, enriched (unchecked) into the lake and the graph, never over an article already there or one being checked; not shown in the app | `./scripts/update_news.sh` (the discovery flow, step 8 of `update_app.sh`), `scripts/update_news.py`, `backend/src/services/imports/news_sync.py`, `POST /imports/news`, `docs/decisions/news-map.md` ("The news the pipeline proposes") |
| Bringing in a WordPress export unverified, to compare on the same articles (lake + graph, not the reader); its list of sources cut from the text, its photos kept and downloaded | `scripts/import_wordpress.py`, `scripts/wordpress_images.py` (then `optimize_map_photos.py`, WebP), `backend/src/services/imports/`, `POST /imports/wordpress`, `docs/decisions/storage.md` ("Imports") |
| Pipeline stages, entry points, container | `backend/CLAUDE.md` |
| What decides whether an article is checked at all: since 2026-12-10 the selection on /discover and admission's duplicate check alone (its topic and tone gates removed) | `backend/src/services/admission/README.md` |
| Why the models live in their own service | `docs/decisions/inference.md` |
| Per-run thresholds, how overrides resolve | `docs/decisions/thresholds.md` |
| The three storage layers and lineage; checking they hold together | `docs/decisions/storage.md`, `./scripts/check.sh lake` |
| Whether a source says anything of its own (copies, a changed detail); what counts as one outlet | `backend/src/services/fact_checker/independence.py`, `outlets.py`, `docs/fact-checking-changes.md` (11) |
| How claims run in parallel; the resource ceilings | `docs/decisions/concurrency.md` |
| What is searched for; why a source is cut | `docs/decisions/retrieval.md` |
| Why a given rule exists; what broke before | `docs/decisions/incidents.md` |
| The extraction cascade and what it counts | `docs/decisions/scraping.md` |
| Discovering by topic group; ranking the candidates; choosing up to 20 to analyse (person or AI) | `docs/decisions/selection.md` |
| Every judgement made on /discover (sent, recorded, not for us, why) as one dataset in the lake, `lake/judgements/` | `backend/src/services/selection/judgements.py`, `GET /ingest/judgements/dataset`, `docs/decisions/selection.md` ("Every judgement, one dataset in the lake") |
| Experiments on discovery, selection, admission and the topic classifier | `docs/experiments.md` |
| The Neo4j graph: schema, write path, console | `docs/decisions/graph.md` |
| Pages, polling hook, API proxies | `frontend/CLAUDE.md` |
| Running the stack | `docker/README.md` |
| Production, Google Cloud, sizing, `/healthz` and `/metrics`; the first deploy (`stack = "lite"`: the universe and /discover, Groq as the LLM, the seed) and what each stack costs | `docs/decisions/deployment.md`, `docker/docker-compose.lite.yml`, `scripts/gcp_seed.sh` |
| Asking up to three questions before searching (`query_plan: questions`, off); a search cache for comparing plans on train; AVeriTeC's web runs without the scholarly engines | `backend/src/services/fact_checker/questions.py`, `backend/data/evaluation/experiments/averitec/questions-rule.md`, `docs/fact-checking-changes.md` (14) |
| The benchmark since 5 Nov 2026: AVeriTeC, how it is scored, the gate on evidence from after the claim, the results | `docs/decisions/evaluation.md` ("AVeriTeC"), `backend/data/evaluation/experiments/averitec/protocol.md`, `backend/src/services/fact_checker/retrieval/temporal.py` |
| The evaluation harness: research questions, record format, metrics, stage attribution | `docs/decisions/evaluation.md` |
| The custom set's frozen train/test split; the second look and its tuning loop; run-to-run consistency | `docs/decisions/evaluation.md`, `backend/data/evaluation/split.json` |
| What to run for an activity without running out of memory; one model in Ollama at a time | `scripts/stack.sh`, `docs/decisions/deployment.md` ("Models in memory") |
| Which model verifies, writes and reviews, how each was chosen, and what each costs in time | `docs/decisions/evaluation.md` ("Choosing the models"), `scripts/try_reviewer_model.py` |
| Every change ever made to fact-checking, by date, with a summary | `docs/fact-checking-changes.md` |
| Where a claim's seconds go; the speed switches, the claim deadline, the 22 Oct contest | `docs/decisions/performance.md` ("The 20-second fact-check"), `backend/data/evaluation/experiments/speed/` |
| The topic group from a classifier trained on MN-DS (hand-labelled IPTC news topics, English + its Spanish translation): the rule, the run, the switch (`topic_group_classifier`); not adopted on 17 Nov (30 of 56 right against the embedding classifier's 46) | `docs/experiments.md` ("topics_iptc"), `backend/data/evaluation/experiments/topics_iptc/`, `scripts/train_iptc_topics.py`, `backend/src/processors/nlp/iptc_topics.py` |
| MiniCheck as a verifier (`verifier_answer: minicheck`, `inference/` `/grounding`); why absent support is UNVERIFIED (Glockner et al. 2022); the four measures every approach is compared on (hit rate, time, resources, self-hosting) | `docs/decisions/evaluation.md` ("MiniCheck", "One benchmark for every approach"), `inference/src/grounding.py` |
| Why the verifier asks one source at a time; comparing verifiers on one run's evidence (`--replay`) | `docs/decisions/evaluation.md` ("The verifier's FALSE", "Replay"), `backend/data/evaluation/experiments/verifier/` |
| What goes wrong in each part (what to look for, queries, search results, ranking, verification), found by checking claims by hand against the pipeline | `docs/troubleshooting/fact-checking/`, `backend/data/evaluation/experiments/claude-search/` |
| An agent per part of fact-checking against Claude's blind checks on 20 train claims: one experiment file per part and batch; what to search for a claim | `scripts/troubleshoot.sh`, `backend/src/evaluation/troubleshoot.py`, `docs/troubleshooting/fact-checking/README.md` ("Running it"), `/what-to-search`, `/troubleshoot-fact-check` |
| An agent iterating on fact-checking (thresholds, prompts, search, model) by a fixed rule, train half only | `/iterate-fact-check`, `cli iterate`, `backend/src/evaluation/iterate.py`, `docs/decisions/evaluation.md` ("The iteration loop") |
| Writing an article from an analysed one: drafts, review, rewriting, publishing; the readers (15-30) and the five parts, and the two writing skills, one per edition (`/write-constructive-article`, `/write-devastating-article`) | `docs/decisions/writing.md` ("Readers and parts"), `.claude/skills/write-*-article/`, `scripts/check_article.py` |
| A published story enriched after publication (lake, graph, never Qdrant or the reader's articles), linked `WRITTEN_FROM` its analysed article; nothing without `PUBLIC_SITE_URL` | `backend/src/services/publishing/enrichment.py`, `GET/POST /publishing/enrichment`, `docs/decisions/writing.md` ("Enriched after publication") |
| Ready-to-post packages: WordPress post files (sent as a draft only with the site's keys), Instagram carousel, stories, TikTok photos; posted by hand | `docs/decisions/writing.md` ("Packages"), `backend/src/services/packages/` |
| An article's opening photo by AI: an LLM writes the FLUX prompt under an editable pre-prompt, SD 3.5 or FLUX.1 paints it on the Modal GPU chosen per photo, a person judges each photo (use / almost / reject, reasons naming the prompt or the image); verdicts per pre-prompt version, cost per photo and GPU | `docs/decisions/photos.md`, `imagegen/`, `scripts/photos.sh`, `.env_global.example`, `backend/src/services/photos/`, `frontend/src/app/photos/` |
| Trending: the signals (Google Trends, r/UpliftingNews...), the lens on /discover, the checked positive angle, the TikTok embed; why TikTok is never scraped | `docs/decisions/trends.md` |
| Where the time goes; what made it faster; the model's hardware, threads and the dev laptop's integrated GPU | `docs/decisions/performance.md`, `scripts/bench_ollama.py`, `scripts/ollama_igpu.sh` |
| Laya: typed decisions in `inference/` (`/decisions`), what was fine-tuned, what was adopted (nothing yet) | `docs/decisions/laya.md`, `backend/data/evaluation/experiments/laya/` |
| The readers' app: the news map, search, Today, accounts; its layout, renderer, threat model and budget; For you as a PageRank from the reader's own stories (`walk.py`, measured by `experiments for-you`); how a story connects (the web of names it shares, `universe/src/scripts/web.ts`) and a site post's own text | `docs/decisions/news-map.md` ("For you walks the news", "how it connects"), `backend/data/evaluation/experiments/for_you/` |
| Ready-to-paste `/goal` prompts for the harness, CI and the integration test | `docs/goals.md` |
| The two editions (Positive / Devastating): what the switch changes, its sources, and why the Devastating one is not fact-checked | `docs/decisions/editions.md`, `backend/src/config/editions.py` |

## Invariants

Broken rules cost more than absent ones, so most of these are enforced by
`backend/tests/test_invariants.py` — that file is the authority, this
list is the summary. When one fails, either change the code or change
the declared exception, deliberately.

1. **Never write `MIN_X = settings.MIN_X` in a class body.** It is
   evaluated once at import and freezes for the life of the process.
   Thresholds are passed **per call** (`admit(article, thresholds)`,
   `process(text, threshold)`, `run(article, thresholds=...)`), because
   the components are long-lived singletons shared by every request.
   `None` always means "use the defaults". *Declared exception:* the
   ranking and confidence **weights**, which are environment-only —
   each group must sum to 1.0, or `Settings` refuses to start
   (`WEIGHT_GROUPS`). Tests see them pinned via `tests/frozen_settings.py`.
2. **Every per-run tunable lives in `src/config/thresholds.py`.** A
   value read straight from `settings` cannot be overridden for one run.
3. **Bump `AnalysisCache.SCHEMA_VERSION` whenever `analyze()` changes
   response shape,** and record the new key set in
   `ANALYZE_RESPONSE_SHAPE`. A hit never rewrites its entry, and with
   `ANALYSIS_CACHE_TTL_HOURS` at 0 the cache never expires, so a stale
   shape would be served forever (a week, at the default TTL).
4. **No test module calls its own test function at module level.** That
   runs during *collection*; it has already taken the whole suite down
   once.
5. **No test asserts against a threshold read from `settings`.** `.env`
   is not in git. `conftest.py`'s `pinned_settings` pins every setting to
   its declared default; pass thresholds explicitly instead.
6. **Don't add a pipeline stage without calling `on_phase` for it,** with
   a string literal — the frontend's `PhaseStepper` matches literals.
7. **No `__init__.py` anywhere in `src/`** — it is a namespace package
   throughout, and the Docker image imports it from the working
   directory rather than installing it.
8. **Both `en` and `es` keep complete lexicons.** Adding a source in a
   third language fails the suite rather than silently scoring it as
   English.
9. **No test saves through a `LocalRepository` over `data/raw` or
   `data/processed`.** Both hold committed sample files; saving there
   rewrites tracked data on every run. Read from them freely; write to
   `tmp_path`.
10. **Every shared fake in `tests/services/fact_checker/fakes.py` has a contract
    entry** in `tests/test_fake_contracts.py`, so a fake cannot drift
    out of signature with the collaborator it stands in for.
11. **Results of a fan-out come back in input order.** Use
    `bounded_map`, not a bare `ThreadPoolExecutor`: an evidence list in
    completion order re-points every LLM citation at a different source,
    which is a wrong answer rather than a crash. *Enforced by*
    `tests/services/test_concurrency.py`.
12. **Concurrency ceilings are `settings`, never `PipelineThresholds`.**
    They cap how hard this process leans on SearXNG, `inference/`, the
    LLM and other people's web servers, all shared by every concurrent
    run - a per-request override lets one caller raise the load everyone
    else is subject to. Same standing as `ANALYSIS_MAX_CONCURRENCY`;
    listed in `NON_THRESHOLD_SETTINGS`.
13. **`backend/src/` never imports `torch`, `transformers`, `gliner` or
    `sentence_transformers`.** Those models live in `inference/` and are
    reached over HTTP. Re-adding a local import silently puts ~2GB of
    wheels and a model load back into the API container — the exact
    thing the split removed.

## Known dead / known broken

The code invites several confident wrong conclusions. It is cheaper to
write them down than to have each be rediscovered.

- **An article is checked twice since 2026-11-17, and its entities wait.**
  Fetch -> fact-check -> entities only if it checked out -> draft (with them) ->
  the draft checked against its own sources by MiniCheck -> review -> publish;
  approval needs the draft's check. `docs/decisions/writing.md`, "Checked twice".
  The response's `entities` is empty for an article that did not check out -
  except an unverified WordPress import, which keeps them (2026-11-20,
  `unchecked_entities`: the graph joins its posts by them).
- **Ingestion runs only when someone asks.** `/discover` (`POST
  /ingest/rounds`) reads the sources of up to three topic groups and
  lists candidates best first, twenty shown (forty on request); a person
  or the AI picks at most twenty, and only those become analysis jobs. `POST /ingest` still queues everything it
  finds (optionally scoped to groups). Nothing runs on a timer. Two
  configured feed URLs (National Geographic, SINC) return 404 and no
  replacement feed exists: they are discovered from topic section pages
  instead. CNN's feed stopped in 2024 and WHO's in February 2026: they are
  read from CNN's news sitemap and WHO's news API (`news_sitemap_url`,
  `json_feed`; `docs/decisions/scraping.md`). EFE (403) and Reuters (401) refused every request from
  2026-09-23 to 2026-10-06 and are disabled (`enabled: false`): still
  rated as evidence, never ingested. So is France 24 Español since
  2026-10-29 (a live feed no group's keywords match), and RTVE, whose
  feed stopped in June 2022, is listed for Culture only, the one group
  its section pages answer. Spanish feeds are keyword-filtered
  only when a run is scoped to some groups (`TOPIC_KEYWORDS_ES`, titles
  only); asked for every topic they are not pre-filtered at all
  (`docs/decisions/selection.md`, `docs/decisions/scraping.md`).
- **TikTok is never read, and trends are free by rule.** Its trend listing
  needs a signed session and its terms forbid scraping. The Trending lens
  reads public feeds with no key (`backend/data/trends/`), and TikTok
  reaches it only as a hashtag or link a person types, shown through
  oEmbed's player after a click. Reddit and oEmbed limit readers without a
  key: a signal or a caption can come back empty, and the round says so.
  No paid API is used. `docs/decisions/trends.md`.
- **The headless browser is optional and usually absent locally.**
  `playwright` is the `browser` extra; `./scripts/check.sh` never
  installs it, and without it (or without `playwright install chromium`)
  the last step of the extraction cascade reports `unavailable` and the
  cascade keeps the previous step's answer. The Docker image installs
  both. `docs/decisions/scraping.md`.
- **The graph is written by the pipeline and the sync.** Every finished
  analysis lands in Neo4j (fail-soft, after the lake). The frozen
  hand-labelled facts only get there through `POST /graph/sync` (the Sync
  button on `/graph`). The lake is the record, the graph a view that
  sync rebuilds. `docs/decisions/graph.md`.
- **`TopicPrediction.probability` carries no signal.** It is a softmax
  over raw cosine similarities across 23 topics, so it comes back
  near-uniform (0.049 top vs 0.044 bottom). Use `confidence`.
- **The containers run full analyses; Google Cloud has never been
  applied.** Since 2026-10-01 a whole analysis has run inside the dev
  stack and inside the production one (`docker-compose.prod.yml`, LLM on
  CPU in its own container). `deploy/gcp/` has only ever been applied to
  Floci, which runs no guest: the VM's boot is unverified
  (`docs/decisions/deployment.md`). `inference`'s port 8001 is not
  published to the host, so backend tests on the host still skip the
  model tests unless a local `inference/` runs.
- **The dev LLM limits are wrong for a CPU.** `LLM_MAX_CONCURRENCY=2`
  and `LLM_TIMEOUT=30` assume the laptop's GPU; on a CPU they turned 3 of
  4 verdicts into "LLM provider was unreachable". The production file
  overrides both. Running Ollama CPU-only locally needs the same. On
  2026-10-22 the dev machine's `backend/.env` named `llama3.1` (the 8B)
  as the verifier with these limits; it now has `llama3.2:3b`, 1 call,
  180 s, but the laptop's had 2 calls and 60 s on 2026-12-01 - check
  yours before reading any time or verdict from the app.
- **The app may not run the thorough pipeline.** `FACT_CHECK_PROFILE` in
  `backend/.env` (`thorough` | `fast` | `fast_snippets`) chooses the
  defaults every run takes, the evaluation harness's included; the
  harness warns when it is not `thorough`, and
  `--thresholds data/evaluation/thresholds/thorough.json` runs the
  pipeline as it was on 22 Oct morning. `docs/decisions/performance.md`.
- **The verifier asks one source at a time since 2026-10-22**
  (`VERIFIER_ANSWER=per_source`, the default; `full` is the old single
  call). Adopted by a rule written before the runs, on the same evidence
  as the old one: natural claims 49 -> 67% on the test half, confidently
  wrong 47 -> 29% - and claims with one altered detail 60 -> 13%. It
  rarely catches a changed figure. Every report before 22 Oct afternoon,
  and `thorough.json`, is the list verifier. Never compare two verifiers
  across two searched runs: replay one (`cli run --replay`).
- **A copy of the article is not evidence, and one changed detail is FALSE**
  (2026-11-03, `evidence_independence`, on by default, `false` in
  `thorough.json`; `fact_checker/independence.py`). Every report before it
  counted pages repeating the claim's sentence as outlets confirming it.
  Compare across it by replay only. Its gain on altered claims overstates the
  real world: they were made by changing a detail of a real sentence.
- **Every custom-set figure predates the benchmark** (2026-11-05), except the train
  half's of 30 Nov and the test half's of 3 Dec, the only full searches since the 3 Nov
  fix and the 23 Nov engines: no model beat always answering TRUE by an interval above 0
  (`experiments/custom-searched/results.md`, `experiments/test-half/results.md`).
  Evaluation is on
  AVeriTeC's dev split now, with no evidence from the claim's day on, and neither its
  figures nor the custom set's compare with the other's. The custom set could read
  pages written after its claims, and still can; the app too, having no cutoff to
  apply. `docs/decisions/evaluation.md`, "AVeriTeC".
- **AVeriTeC's web runs leave out the scholarly engines since 2026-11-06**
  (`search_science_engines: drop` in `averitec_web*.json`); the app keeps them. On
  10 train claims it halved a claim's time with no detectable change in accuracy.
  `docs/fact-checking-changes.md` (14).
- **The search changed on 2026-11-03** (engines, SearXNG 2026.11.2, and an
  answer whose best result holds under 35% of the query's words now counts
  as failed): searched runs either side are not comparable. **And again on
  2026-11-23**: Yandex and PrivacyWall in; Google, Yep, Brave, Startpage and
  Mojeek out, all refusing this machine (`research/search-engines/`,
  `docs/fact-checking-changes.md` (19)). Until that morning the Docker stack had
  run from a deleted worktree, with 2026.9.8 and the pre-3 Nov list: check
  `docker inspect` (`com.docker.compose.project.working_dir`) before trusting a run.
- **The Devastating edition is not fact-checked, by request.** Since
  2026-10-30 an admitted article of that edition is stored and published
  with no claim selection, search or model (`fact_check_skipped`); its
  reader page says **Not checked**, and since 2026-12-03 only an operator sees
  it: the public reader, its RSS and the lake's map are the Positive edition's. Its stories rest on its sources
  (`devastating_groups` in the YAMLs), and the writer still states only
  what those articles say. Its analyses go into a second Neo4j
  (`NEO4J_DEVASTATING_URI`), never the positive graph.
  `docs/decisions/editions.md`.
- **Harness claims carry no figures** (found 2026-11-04). `ClaimService.build_claim`
  (`/verify-claim`, every `cli run`) leaves `Claim.facts` empty, so the anchor
  query's quoted figures, which the app's article pipeline fills, are missing
  from every harness search: the harness measures a weaker search than the app
  runs. `query_plan: checkable` reads them from the sentence; the default
  `sentence` keeps it as it was. `docs/troubleshooting/fact-checking/02-queries.md`.
- **The app asks Groq first since 2026-11-25** (`GROQ_API_KEY` in `backend/.env`;
  `src/services/llms.py`): `openai/gpt-oss-120b` (the reviewer `qwen/qwen3.8-27b`,
  `GROQ_MODELS`), and the local model when Groq is unreachable, refuses or is capped. The API
  process only: the harness, experiments and scripts ask the model they name. Records name the
  model that answered. `docs/decisions/evaluation.md`, "Groq first".
- **The Docker backend cannot reach a host Ollama bound to 127.0.0.1.**
  On Linux the systemd service binds only localhost; the container's model
  calls then all fail (`/healthz`: `llm: ConnectError`). `docker/README.md`
  has the drop-in that binds 0.0.0.0. Drafts also need the `writer` and
  `reviewer` models created and named in `backend/.env`, or they fall
  back to `llama3.2:3b`.
- **`SENTIMENT_MODEL` and `EMBEDDING_MODEL` in `backend/.env` are
  documentary.** The models load in `inference/`, from
  `inference/src/config.py`'s own defaults. Editing the backend values
  changes no model — a real trap the split introduced — only the name every
  lake record and enriched article gives as its model, so a wrong one
  mislabels them (they agreed on 2026-12-01). `EMBEDDING_DIMENSION`
  *is* still live (it sizes the Qdrant collection), which is why
  `tests/services/embeddings/test_embedding_dimension_live.py` exists.

## Concurrency

Claims are fact-checked **concurrently**; each claim's own stages stay
**sequential** (retrieval feeds ranking feeds the LLM). Read
`docs/decisions/concurrency.md` before touching any of it. The three
rules that matter everywhere:

- **A resource permit is only ever held around a leaf call.** The
  ceilings live in `src/services/concurrency.py`, applied inside the
  client that talks to each service. Acquiring one and then waiting on
  work that needs the same resource is the bounded-pool deadlock.
- **`bounded_map` returns results in input order.** Evidence indices are
  what the LLM cites by number and what `cited_evidence_indices` means;
  completion order would silently re-point every citation.
- **`on_phase` is called from several threads and is serialised for
  you** by `FactChecker._serialised`. Per-claim events interleave, and
  every one carries `claimIndex` as well as `claim`.

## Known slow / known unverified

Found by the 2026-09-21 audit; `docs/roadmap.md` tracks them under
Phase 1.

- **The article verdict is worst-claim-wins**, so one `UNVERIFIED` outweighs
  any number of `TRUE`. `overall_confidence` averages across verdicts. Since
  2026-10-20 `factCheck.foundVerdict` and the `claimsJudged` /
  `claimsUnverified` / `claimsNotChecked` counts say what the definitive
  claims found apart from how much could be checked; `overallVerdict` is
  unchanged.
- **Fixed 2026-10-20, from the same audit:** `JobStore` evicts finished jobs
  past `JOB_STORE_KEEP_FINISHED` (only journalled ones; they still answer by
  id), the analysis cache expires after `ANALYSIS_CACHE_TTL_HOURS`
  (rejections too), and the job store, the cache and the vector store match
  an article by host and path, not by the URL as typed - which assumes no
  source names its articles by query string.
- **Only the configured domains (65 YAMLs since 2026-11-10; 37 at the audit) have a real reliability rating**; every
  other domain gets the default and is flagged `reliability_known: false`.
- **The custom set's AI labels were reviewed, but not blind.**
  X-Fact's pilot (29.7%) and the custom set's test half (51-56% in October,
  58.6% on 3 Dec, 65.7% for always answering TRUE) are
  measured. 108 of the custom set's 139 labels were proposed by the AI pass and
  the author reviewed and kept every one by 2026-12-07, with the proposal in
  view (`backend/data/evaluation/label-review.md`); so are the candidates' and
  topics' AI labels. Since 2026-12-08 the files say so in `labelReview` (the
  `[AI label: ...]` marker left the notes; no label changed; the set's sha256 did)
  and Claude found all 108 consistent with their evidence, which is not an
  independent check. A person's labels, then, but no blind agreement measure.
  The pertinence gate's default threshold is still reasoned, not fitted (`docs/decisions/retrieval.md`).
- **Nothing measures whether a source is on-point about the *right*
  subject.** The pertinence gate is embedding and term arithmetic: it
  catches a page about something else, not a page about the same subject
  making a different claim.
- **Web search mostly returns nothing, and it looks like a verdict.**
  Measured 2026-09-25: 68 of 69 SearXNG queries empty, because its
  engines were rate-limited, CAPTCHA'd or timing out. A claim with no
  evidence comes back `UNVERIFIED`, indistinguishable from a real one.
  Check the "Source health" panel on `/scraper` before reading anything
  into a run's verdicts (`docs/decisions/retrieval.md`). Since
  2026-09-30 a claim whose search failed says `searchUnavailable`, and
  a failed query falls back to DuckDuckGo directly - which, the same
  day, challenged every request from this machine as a bot, so do not
  count on the fallback rescuing a run here. On 2026-10-01 every search
  in three runs answered (20-22 results), after compose's SearXNG
  healthcheck stopped sending a real search to every engine every 5
  seconds - likely a cause, not proven. `/metrics` counts empty and
  failed searches (`inspiring_web_searches_total`).
- **A claim's time, measured on the dev desktop (2026-10-22, i9-10900,
  no GPU):** 57 s at the median with the thorough defaults and the list
  verifier, 17.8 s with the `fast` profile, 14.2 s with `fast_snippets`,
  on the first ten train claims; every setup got 2-3 of 10 right, the 3B
  answering FALSE to true claims in all of them (Claude, by hand: 7). On
  all 69 train claims the fast profiles cost ~17 points (thorough 50.7%,
  fast 33.8%, snippets 33.3%), so `backend/.env` stays `thorough`. With
  the per-source verifier a thorough claim is ~44 s (the model 21 s of
  it). The app shows every search's, page's and model call's seconds
  (`TimingBreakdown`).
- **The same pipeline, searched twice, differs by 6-9 points** on the
  train half (50.7% and 44.9% three hours apart; 42.0% on 19 Oct), with
  every retrieval figure alike: the pages differ, not the recall. On
  fixed evidence the 3B is deterministic (10 of 10 replayed claims
  identical). An evidence page was a PDF's raw bytes until 22 Oct
  (`fetcher.NotAPage`).
- **The speedup is measured against a simulated network, not the live
  stack.** `scripts/bench_claim_concurrency.py` (2026-10-04): ×3.4 on one
  four-claim article with a fast model, ×1.16 with production's CPU LLM
  at one call at a time, where the model is 180 of the 184 s
  (`docs/decisions/concurrency.md`). The job journal's timestamps make a
  live before/after possible.

## Conventions

- No linter or formatter is configured (no ruff/black/mypy config) —
  don't assume one. Match the surrounding style: generous vertical
  spacing, comments that explain *why*.
- Comments record decisions and incidents, not restatements of the code.
  If a comment says "reproduced live", it happened; keep it.
