# API routes (server-side proxy)

Thin proxies to the backend — every one just forwards the request to `BACKEND_URL` and relays the
response. Their only real job is keeping `BACKEND_URL` off the client (see `CLAUDE.md`). None of these
contain business logic; if something looks wrong in a response, the bug is almost certainly in the
backend (`backend/src/api/routes.py`), not here.

| Route | Backend endpoint | Used by |
|---|---|---|
| `analyze/route.ts` | `POST /analyze` | Not currently used by either page — the synchronous, blocks-until-done endpoint. Kept for direct API use |
| `jobs/route.ts` | `POST /analyze/jobs` | `useAnalysisJob` — starts a background job, returns `{ jobId }` immediately |
| `jobs/route.ts` (GET) | `GET /analyze/jobs` | `useLiveJobs` (the `/live` page) — every job running or recent. **Also `cache: "no-store"`.** |
| `jobs/batch/route.ts` | `POST` / `GET /analyze/jobs/batch` | `useBatchAnalysisJobs` — the Analyzer's bulk mode |
| `jobs/[jobId]/route.ts` | `GET /analyze/jobs/{jobId}` | `useAnalysisJob` — polled every second for progress. **Must keep `cache: "no-store"`** on its `fetch()` — see `CLAUDE.md`, this bit the project once already (stale cached responses made the UI look permanently stuck) |
| `correct/route.ts` | `POST /correct` | `/corrector` page |
| `ingest/route.ts`, `ingest/sources/route.ts` | `POST /ingest`, `GET /ingest/sources` | `/discover` (the groups and sources). `POST /ingest` has no page since the Scraper's ingest panel gave way to `/discover`; kept for direct use. GET is `cache: "no-store"` |
| `ingest/rounds/[[...path]]/route.ts` | `POST` / `GET /ingest/rounds`, `GET /ingest/rounds/{id}`, `POST /ingest/rounds/{id}/{ai-selection,queue,more}` | `/discover`. An allowlist like graph's: a round id must be 16 hex characters and the action one of the three. GETs are `cache: "no-store"` - a round changes while its AI selection runs |
| `scraper/freshness/route.ts` | `GET /scraper/freshness` | `/scraper` page's Time to reception panel (`components/FreshnessSection.tsx`). `cache: "no-store"`; loaded on demand, not polled - it reads the whole lake |
| `verify-claim/route.ts` | `POST /verify-claim` | `/claim` page |
| `enrich/route.ts` | `POST /enrich` | `/enrich` page |
| `graph/[...path]/route.ts` | `GET /graph/{schema,presets,articles,related}`, `POST /graph/{query,sync}` | `/graph` page. An allowlist, not a blind catch-all. GETs are `cache: "no-store"` |
| `evaluation/route.ts` | `GET /evaluation/summary` | `/evaluation` page. `cache: "no-store"`, so a fact saved in the labeller shows on the next refresh |
| `drafts/[[...path]]/route.ts` | `GET /drafts`, `GET /drafts/{id}`, `POST /drafts`, `POST /drafts/{id}/{review,accept-correction,rewrite,restore,approve,publish,unpublish}`, `PUT /drafts/{id}/content` | `/drafts`, `/drafts/[id]` (`docs/decisions/writing.md`). An allowlist like ingest/rounds': a draft id is 16 hex characters and each action is named. GETs are `cache: "no-store"` - a draft changes while it is written, reviewed or rewritten |
| `publishing/channels/route.ts` | `GET /publishing/channels` | `PublishPanel` on `/drafts/[id]`: each channel, whether it can publish, and why not. Its own route, not a `drafts/` action: the backend cannot serve it at `/drafts/channels`, where `GET /drafts/{draft_id}` answers first with a 422. Behind the site password (not under `/api/reader`). `cache: "no-store"` |
| `writing/targets/route.ts` | `GET /writing/targets` | `RewritePanel` on `/drafts/[id]`: the default target of each review metric, the rounds a rewrite may ask for and the instructions' limit (`docs/decisions/writing.md`, "Rewriting"). Its own route, not a `drafts/` action: the backend cannot serve it at `/drafts/targets`, where `GET /drafts/{draft_id}` answers first with a 422 - as with `publishing/channels`. Behind the site password (not under `/api/reader`). `cache: "no-store"` |
| `reader/stories/route.ts` | `GET /reader/stories` | The "From our newsroom" section of `/reader`: the newsroom's published articles, newest first, as cards. Public like the other reader proxies (Caddy's `@reader`), and open on the backend; forwards only `topic`, `language`, `offset`, `limit`. `cache: "no-store"` - a story is published or taken down at any moment. One story has no proxy: `/reader/stories/[id]` renders on the server and reads `GET /reader/stories/{id}` itself (`app/reader/stories/[id]/loadStory.ts`, the same `headers()` and `no-store`) |
| `reader/articles/route.ts`, `reader/articles/[id]/route.ts` | `GET /reader/articles`, `GET /reader/articles/{id}` | `/reader` and `/reader/[id]`. `cache: "no-store"` (a re-check can publish or withdraw an article). The backend leaves these open on purpose; `STORAGE_API_KEY` is still sent when set, so the page survives a deployment that gates every route. **Never forwards `edition`**: with the key it sends, the backend would answer with the Devastating edition, which the public reader does not show (`docs/decisions/editions.md`, "The public reader"). A non-JSON answer becomes a 502 rather than a crash |
| `newsroom/reader/[...path]/route.ts` | `GET /reader/articles`, `/reader/articles/{id}`, `/reader/stories`, with `edition` | The reader for an operator: `/reader`, `/reader/[id]` and `NewDraftForm` ask here when the edition is Devastating (`lib/reader.ts`, `readerApi`). Outside `/api/reader/` on purpose: Caddy serves that without the password, and this is the one that may name an edition. Any other path is a 404 |

**Every route sends the API key.** Each file has a `headers(json)` that adds `X-API-Key` from
`STORAGE_API_KEY` when the server has one, and every `fetch()` passes `headers: headers(...)`. The
backend requires the key on everything but `/healthz`, `/metrics`, polling a job by id and the
reader view (`/reader/*`) once it is set, and production always sets it; the key is sent to the open ones too, so closing them later
is a backend-only change. A new route that skips it works on a laptop with no key and answers 401
on the server. `backend/tests/api/test_api_key.py` reads these files and fails on a route that does
not follow the pattern.

All of them use `127.0.0.1`, never `localhost`, for `BACKEND_URL`'s default — see the comment in
`analyze/route.ts` for why (Node can resolve `localhost` to the IPv6 loopback first, which fails
against uvicorn's IPv4-only default).
