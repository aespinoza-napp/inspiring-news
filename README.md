# Inspiring News

[![check](https://github.com/aespinoza-napp/inspiring-news/actions/workflows/check.yml/badge.svg)](https://github.com/aespinoza-napp/inspiring-news/actions/workflows/check.yml)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)

**An AI newsroom that finds constructive news, fact-checks every claim
against the open web, and writes new articles from the verified sources.
It is built so that the evidence behind each verdict is always shown, and
it is measured against people at every step where a person makes the same
decision.**

Built by Adria Espinoza as a Master's thesis in Data Science (FIB,
Universitat Politècnica de Catalunya), 2026. The pipeline is the
artefact; the evaluation is the contribution.

---

## At a glance

| | |
|---|---|
| **What it does** | Reads 33 news sources in English and Spanish (37 configured; four only rate evidence), picks the stories worth publishing on chosen topics, checks the claims each one rests on against live web evidence, and writes, reviews and publishes new articles in Catalan, Spanish or English, with a person approving every one |
| **How it decides** | A cautious pipeline: no evidence, or a verdict that cites none, is forced to `UNVERIFIED`; a source that does not address the claim is cut before the model sees it; every verdict names its sources and quotes them |
| **How it is measured** | A hand-built validation set of 139 facts with a frozen train/test split, a resumable evaluation harness with bootstrap confidence intervals, run-to-run consistency, an oracle-evidence condition, and response time for every stage |
| **Engineering** | Python/FastAPI back end, a separate model server, Next.js front end, Docker Compose for development and production, Terraform for Google Cloud. 1,800+ automated tests and CI on every push |
| **Status** | Built end to end; measured on a published benchmark (AVeriTeC) and on its own data. Thesis due December 2026 |

## How it works

Inspiring News runs as **two flows** that meet in the same data lake and
knowledge graph: one finds and checks the news, the other follows what
inspiringnews.ai has already published.

### 1. The discovery flow: finding and checking the news

```mermaid
flowchart LR
    A[33 sources<br/>RSS, sitemaps,<br/>section pages] --> B[Discover<br/>by topic group]
    B --> C[Rank and select<br/>up to 20<br/>person or AI]
    C --> D[Extract<br/>cheapest first]
    D --> E[Enrich<br/>entities, topics,<br/>sentiment, claims]
    E --> F{Already<br/>stored?}
    F -- a duplicate --> H
    F -- new --> G[Fact-check<br/>each anchor claim]
    G --> H[(Data lake<br/>+ Neo4j graph)]
    H --> I[Write, review,<br/>rewrite a new article]
    I --> J[Person approves]
    J --> K[Published<br/>verdicts and sources shown]
```

What is checked is what was chosen: a person or the AI picks at most twenty
stories from a ranked list on `/discover`, and the only gate after that is
whether the same story is already stored. (Until 10 December 2026 the
pipeline also judged each pick's topic and tone again; those gates turned
the editor's picks away and were removed:
[`backend/src/services/admission/README.md`](backend/src/services/admission/README.md).)
The same modules also bring in **the news the pipeline proposes**: a round
per topic group, the AI's picks downloaded and enriched into the lake and the
graph, not fact-checked, for a person to send to a full check later
(`./scripts/update_news.sh`).

**Fact-checking one claim**, the core of the project:

1. **Three web queries, not one**: who and what, what is asserted, and a
   search for refutations, fused by reciprocal rank with matches from the
   system's own article corpus (SearXNG and Qdrant).
2. **A funnel**: at most eight pages read, ranked by embedding similarity,
   shared terms, recency and the source's reliability. A **pertinence gate**
   cuts any source that does not address the claim.
3. **A verdict from a language model** (`TRUE`, `PARTIALLY_TRUE`,
   `MISLEADING`, `FALSE`, `UNVERIFIED`), citing sources by number with a
   stance and a quote for each. A quote that is not in the source is
   dropped.
4. **Confidence recalibration**, the guardrail against a small model
   bluffing: no evidence, or a definitive verdict resting on no cited
   source, becomes `UNVERIFIED`, with the model's own answer kept beside it.

**Writing**, after an article is verified: related coverage is gathered,
a draft is written in a closed world (only the numbered sources, a
citation on every factual sentence, no claim the fact-checks rejected),
reviewed on nine metrics checked against the sources, rewritten towards
targets, and published only after a person approves it, with the AI's
part disclosed on the page.

### 2. The published flow: what inspiringnews.ai has published

```mermaid
flowchart LR
    S[inspiringnews.ai<br/>published posts] --> R[Read every post<br/>WordPress API]
    R --> P[Photos<br/>light WebP copies]
    P --> N[Enrich<br/>topics, names,<br/>embeddings]
    N --> L[(Data lake<br/>+ Neo4j graph)]
    L --> U[Inspiring News Universe,<br/>mobile prototype]
    U --> W[The universe<br/>on the site]
```

The site is the publication, and the readers' apps show exactly what it
publishes (`MAP_SITE_ONLY`). After each publication its posts are read
through the WordPress API: what is new or changed is enriched into the lake
and the graph, what was taken down leaves the app, and the universe is sent
back to the site. A post is **not admitted or fact-checked again** - it is
published already, and its story was checked before it was written
(`./scripts/update_site.sh`). A story published from the app is enriched
the same way once it is public (with `PUBLIC_SITE_URL` set), and linked in the
graph to the article it was written from.

## What has been measured

On the custom validation set (139 facts: 109 natural claims and 30
synthetic false ones made by changing one figure, date, name or relation
of a true claim), split 50/50 by article and frozen before any run:

| Result | Value |
|---|---|
| Verifier accuracy, test half (70 claims), 19 October | 52.9% [41.4, 64.3] |
| The same half searched again on 3 December, today's verifier | 58.6% [47.1, 70.0]; always answering TRUE gets 65.7% |
| ... with no evidence / on the annotator's own pages | 34.3% [22.9, 45.7] / 57.1% [45.7, 68.6] |
| ... the same sources read by a 9B model | 68.6% [57.1, 78.6] |
| Agreement with gold on the 55 natural claims | Cohen's κ −0.013: the small verifier is no better than chance there |
| Synthetic false claims caught | 12 of 15 |
| Same claims run twice, hours apart | 13 of 14 verdicts the same (κ 0.84); on the whole train half, 87% (κ 0.76) |
| What better retrieval could add | +10.1 points [−2.9, +24.6] with the annotator's own evidence pages (train half) |
| A claim's response time, CPU only | 73 s at the median, three quarters of it the language model |

Three models were compared for each role, with a decision rule written
before any result: `llama3.2:3b` stays the fact-checker, since a newer
4B model read the same evidence 20 points worse. A 9B model was as
accurate and far more careful, at three times the time. `qwen3.5:4b`
writes; `qwen3.5:9b` reviews, finding all ten planted defects in test
drafts against five for the 3B.

These numbers are reported as they came out, intervals included. 108 of
the 139 gold labels were proposed by an AI, and the hand review of them
was cut on 17 November 2026, so read every figure above as provisional.
Evaluation has been on a published benchmark, AVeriTeC, since 5 November
("Status and what is next", below). The full method and results are in
[`docs/decisions/evaluation.md`](docs/decisions/evaluation.md).

## Engineering highlights

- **Models in their own service.** Entity extraction (GLiNER), sentiment
  (XLM-RoBERTa) and embeddings (bge-m3) run in `inference/`, reached over
  HTTP, so the API container stays small. An invariant test fails the build
  if the back end imports a model library again.
- **Reproducible evaluation.** Every run is keyed by its dataset hash, model,
  thresholds, weights and harness version, and records the commit it ran on. It writes one fsynced line per
  claim, so a crash resumes where it stopped. Every metric carries a seeded
  bootstrap interval, and paired comparisons are tested to give exactly zero
  for a run against itself.
- **Per-run thresholds, never frozen at import.** Every tunable can be
  overridden for one request. A test suite of invariants enforces the rules
  that broke once, each with the incident behind it written down.
- **Concurrency without wrong answers.** Claims are checked in parallel
  under per-service ceilings, and results always come back in input order,
  because the model cites evidence by number.
- **Security.** An SSRF guard on every server-side fetch, an API key on
  every endpoint but the public reader, health checks and job polling,
  and, in the production configuration, Caddy with HTTPS and a password
  in front of the site.
- **Observability and deployment.** `/healthz` and Prometheus `/metrics`,
  a job journal that survives restarts, and production compose files with
  memory caps. One language model in memory at a time, swapped on demand,
  so three roles fit a 16 GB machine. Terraform for Google Cloud is checked
  against a local emulator; it has not yet been applied to a real project.
- **Decisions recorded.** Each subsystem has a record of why it is built
  the way it is, in [`docs/decisions/`](docs/decisions/).

## Tech stack

| Area | Tools |
|---|---|
| Back end | Python 3.12, FastAPI, Pydantic, uv |
| NLP and models | GLiNER, XLM-RoBERTa sentiment, BAAI bge-m3 embeddings, yake; LLMs via Ollama (llama3.2, Qwen3.5) or any OpenAI-compatible endpoint |
| Retrieval and storage | SearXNG metasearch, Qdrant vector store, Neo4j graph, a three-layer JSON data lake |
| Scraping | Trafilatura, BeautifulSoup, Playwright (Chromium) as the last resort |
| Front end | Next.js 14 (App Router), TypeScript, hand-written CSS, no UI library; the universe in Astro 7 + three.js |
| Infrastructure | Docker Compose (development, production, Google Cloud layer), Terraform, Caddy, GitHub Actions |
| Evaluation | A custom harness: bootstrap intervals, Cohen's κ, paired comparisons, stage attribution |

## Repository map

| Path | What is there |
|---|---|
| [`backend/`](backend/) | The pipeline, the job API, storage, the evaluation harness (`src/evaluation/`) |
| [`inference/`](inference/) | The model server: entities, sentiment, embeddings |
| [`frontend/`](frontend/) | The newsroom (Discover, Analyze, Live, Write, Reader), the readers' map, Today, For you and Account pages, and the lab tools per stage |
| [`universe/`](universe/) | **Inspiring News Universe**, the readers' 3D news universe (Astro + three.js); how to run it is in [`universe/README.md`](universe/README.md) |
| [`mobile/`](mobile/) | A clickable prototype of the readers' mobile app; what it shows and what the app still needs is in [`mobile/README.md`](mobile/README.md) |
| [`docker/`](docker/), [`deploy/gcp/`](deploy/gcp/) | Compose stacks and the Google Cloud Terraform |
| [`scripts/`](scripts/) | `check.sh` (the definition of done), `dev.sh` (start everything), `update_site.sh` and `update_news.sh` (the two flows; `update_app.sh` runs both), `init_env.sh` (settings from `.env_global`), `photos.sh` (the photos' Modal app), `stack.sh` (what to run per activity), model trials |
| [`docs/decisions/`](docs/decisions/) | Why each part is the way it is |
| [`docs/roadmap.md`](docs/roadmap.md) | The plan and its verified status, task by task |
| [`docs/final_document/`](docs/final_document/) | The thesis (LaTeX and PDF) |

## Requirements

What has to be on the machine before anything runs:

| Need | Version | Used for |
|---|---|---|
| Docker with Compose v2 | Docker Desktop, or Engine + the `compose` plugin | SearXNG, inference, Neo4j and the API (`docker/docker-compose.yml`) |
| [Ollama](https://ollama.com) | any recent | The LLM, on the host: `ollama pull llama3.2:3b` once |
| Node.js + npm | 22 (what `docker/frontend.Dockerfile` builds with) | The frontend dev server |
| bash, curl | any | `scripts/*.sh`; on Windows, Git Bash or WSL |
| Python + [uv](https://docs.astral.sh/uv/) | Python 3.12+ | Only to run the backend or the tests outside Docker (`./scripts/check.sh`) |

Optional: `make` (a thin wrapper over the scripts); Playwright with
Chromium, for the last step of the extraction cascade outside Docker
(the image already has it); Terraform, only for `deploy/gcp/`.

Machine: **16 GB of RAM** is the measured floor for the whole stack with
one model loaded (`docs/decisions/deployment.md`) - `scripts/stack.sh`
keeps one model in memory at a time and refuses to load one that does
not fit. Leave about **40 GB of disk** for the images, the Docker build
cache (21 GB measured, `docker/README.md`) and the models; no GPU needed.

## Running it

The settings shared by several components - the secrets, the API key,
the LLM, where the frontend finds the backend - live in one file,
`.env_global`. One command creates it, generates the secrets, and writes
those values into `backend/.env` and `frontend/.env.local` (creating
them from their examples first):

```bash
./scripts/init_env.sh         # or `make init`; rerun after editing .env_global
```

Everything else (thresholds, weights) keeps its own default in
`backend/.env-example`; edit `backend/.env` for those - the script only
touches the shared keys.

Then start everything - it runs `init_env.sh` itself, so on a fresh
clone this alone is enough:

```bash
cd frontend && npm install && cd ..   # once
./scripts/dev.sh              # a menu: Enter starts Docker + the frontend
```

`./scripts/dev.sh status`, `logs [service]`, `restart [service]` and
`stop` do what they say. To run only what one activity needs, with
one model loaded:

```bash
./scripts/stack.sh analyse    # SearXNG, inference, Neo4j and the API
```

The first start downloads the models into a Docker volume and can take
several minutes. The frontend is at `http://localhost:3000`, the API
documentation at `http://localhost:8000/docs`, and `/healthz` says which
dependency is down. To run the pieces without Docker, see
[`backend/CLAUDE.md`](backend/CLAUDE.md) and
[`docker/README.md`](docker/README.md).

```bash
./scripts/check.sh            # every test suite and the frontend typecheck
./scripts/check.sh fast       # the invariants only, in seconds
```

### After each publication

Each flow has its own command, and one runs both:

```bash
./scripts/update_app.sh              # both flows, one after the other (make update-app)
./scripts/update_app.sh --dry-run    # only say what it would do
./scripts/update_site.sh             # the published flow alone (make update-site)
./scripts/update_news.sh             # the discovery flow alone (make update-news)
```

The app shows only what inspiringnews.ai publishes (`MAP_SITE_ONLY=true`).
**The published flow** reads the site's published posts, starts what it
needs, and downloads their photos. It brings in what is new or changed
(topics, names and embeddings, not fact-checked), takes down what is no longer
published, rebuilds the mobile prototype, checks that the app shows exactly
what the site publishes, and sends the universe to the site. With nothing new
it takes seconds, and whatever failed is tried again the next time. **The
discovery flow** then reads every topic group's sources, lets the AI choose
and stores its picks, unchecked; the app does not show them.

It needs `WORDPRESS_URL` in `backend/.env` (set in `.env-example`). Published
posts are public, so it needs no password. To sign in anyway, add
`WORDPRESS_USER` and `WORDPRESS_APP_PASSWORD`: an application password from
WordPress (Users > Profile > Application Passwords), never your login's own.

### Inspiring News Universe

The readers' 3D universe is its own app in [`universe/`](universe/). It shows
the articles inspiringnews.ai publishes, with their photos, as of the last
update above. With the Docker stack running:

```bash
cd universe && npm ci && cd ..        # once
python3 scripts/preview_universe.py   # then open http://127.0.0.1:4321/
```

The settings, and made-up stories for performance work, are in
[`universe/README.md`](universe/README.md).

## Status and what is next

Built and working: discovery and selection (a person's five picks
recorded against the AI's five from the same list), the fact-checking
pipeline, the graph, the writing and publishing flow (each draft checked
against its own sources before it can be approved), the public reader,
Inspiring News Universe, the evaluation harness, and the production
configuration.

Measured since 5 November 2026 on a published benchmark, AVeriTeC's dev
split, with no evidence from the claim's day on. On 40 balanced claims:

- on the same fixed evidence, a hosted `gpt-oss-120b` got 18 right
  against 10 for `llama3.2:3b` (+20 points [+5, +35]), the only verifier
  better than the 3B; the 3B is level with always answering Refuted;
- searching the web, the "checkable" query plan got 15 right against the
  plain search's 11 (+10 points [0, +22.5]).

The hand-labelled custom set is frozen as it stood on 17 November 2026:
the hand review of its AI-proposed labels and the blind re-label were cut.

Next, until December 2026:

- the runs that need days apart: discovery and trend rounds over five
  days, source health over four weeks;
- more blind selection rounds, the editor against the AI, and iterating on
  the AI's choice from what users and journalists decide;
- tuning on the custom set's train half (its test half was run on
  3 December, under three evidence conditions);
- a native speaker's read of the Spanish and Catalan reader, five readers
  trying it, and a screen-reader check;
- the universe in production, a final bug pass, smoke and load tests;
- the thesis: a draft to the director around 10 December, submitted by
  31 December.

The task-by-task status, with what is verified and what is not, is in
[`docs/roadmap.md`](docs/roadmap.md).

## License

[Apache 2.0](LICENSE).
