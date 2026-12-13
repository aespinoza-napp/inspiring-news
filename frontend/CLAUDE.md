# Frontend

Loaded when working under `frontend/`. Nothing here needs the backend's
fact-checking history — that is the point of the split.

```bash
npm install
npm run dev      # http://localhost:3000
npm run build
npx tsc --noEmit # or ./scripts/check.sh frontend from the repo root
```

`npm run lint` is not configured (it drops into the ESLint setup prompt).
The typecheck is the gate.

## In production

A container from `docker/frontend.Dockerfile` (`docker-compose.prod.yml`),
which ships the **standalone output** - keep `output: "standalone"` in
`next.config.js`, or the image's `COPY .next/standalone` fails. It reads
`BACKEND_URL` and `STORAGE_API_KEY` at request time; nothing is baked in
at build, which works only because every route that calls the backend is
dynamic (`next build` lists them as ƒ). A new GET route with no request
argument and no `cache: "no-store"` would be prerendered at build time,
against a backend that is not there.

On Google Cloud the whole site sits behind Caddy's password (user
`editor`) and HTTPS, because these routes attach the API key to
everything they forward: an open frontend is the backend with the key in
it (`docs/decisions/deployment.md`, "The front door"). A page meant for
the public needs an exemption there, decided on purpose.

## Shape

Thirteen pages, one per nav link (the reader has an article page too),
in two nav groups (`components/NavLinks.tsx`): the **newsroom** - Discover,
Analyze, Live, Reader, the path an article takes - and the **lab**, the
tools for looking inside one stage at a time. The newsroom pages but the
public reader carry `components/FlowSteps.tsx`, the same five steps on
each (Write, `/drafts`, between Follow and Read -
`docs/decisions/writing.md`), so they read as one flow. Every one talks to the backend **only** through the server-side route
handlers in `src/app/api/`, which keeps `BACKEND_URL`
off the client. See `.env.local.example` — it is `http://127.0.0.1:8000`,
not `localhost`, because Node can resolve `localhost` to the IPv6
loopback first and fail to reach uvicorn's IPv4-only default.

| Page | What it does |
|---|---|
| `/discover` | The newsroom's first step (`docs/decisions/selection.md`). Pick 1-3 of the five topic groups (`GET /api/ingest/sources` gives the groups, their topics and source counts); under them, **What comes first**, a "Positive impact ↔ Topic relevance" range (`EmphasisControl`, step 0.05) starting at the catalogue's `topicEmphasis` (the backend's default, 0.6): disabled until a group is picked, it says what it weighs; sent as `topicEmphasis` (null at the default, so the round records that the default was used); a reopened round puts it back where the round was asked; moved with a round open, Refresh is what re-ranks, and the page says so. Untick sources; **Find articles** (`POST /api/ingest/rounds`, `listed` from the catalogue's `listed`) lists the best 20 candidates, ranked by the backend, with feed title, summary, source, language, date and a rank line (place, score, and its parts: story, topic, source on-mission, rating), and a note of the weights and the emphasis the round was ordered at (or that it had no topic to weigh); a story several outlets carry says so on its best-ranked version, and the others (`sameStoryAs`, ranked after every distinct story) point back to it; **Show N more** (`POST .../more`) brings the next into view, up to `maxListed` (40). One toolbar, `position: sticky` so it stays in view while the list scrolls: **Refresh** (a new round with the open round's groups, sources and per-source count, at the control's emphasis; asks first if anything is ticked), **Let the AI choose** (`POST .../ai-selection`, then the round is re-read every 2 s while it runs - rescheduled only behind `cancelled`, like `useAnalysisJob`; its picks arrive ticked with a score and reason each, sorted best first, ties in rank order, and stay editable), the count, **Analyse** (`POST .../queue`) to send them as jobs; the page then links to Live and Reader and says who chose. The round id is written to `?round=` (`replaceState`), so a reload resumes; recent rounds can be reopened (each listed with the emphasis it was ordered at), and rounds from before the ranking show no rank line. Candidate links go through `lib/links.ts` `safeHref`. **You against the AI** (2026-11-24, `docs/decisions/selection.md`): tick at most `compared` (5, from the catalogue), say why under each with the catalogue's `pickReasons` as buttons that can be on together (`ReasonChips`, `aria-pressed`, a ✓ when on; read-only once recorded or sent) and a note if you like, **Record my picks (blind)** (`POST .../person-selection`, before the AI; blind is the backend's call), then **Now let the AI choose its 5**; its picks no longer replace your ticks, and the comparison panel (both, only you, only the AI, with photos, its score and reason, your reasons and note; precision, recall, kappa; for each of your reasons, how many of those picks the AI chose too) appears with the round. Analyse sends the reasons and notes too. **Analyse is disabled while the AI reads the list** (the backend answers 409 too). Each candidate shows its feed's picture (`image`, from its link, `referrerPolicy="no-referrer"`, hidden if it fails), or the copy kept with the round for a compared pick. Recent rounds has a "You vs AI" column. **Not for us** (2026-11-24) on every candidate not chosen: the catalogue's `rejectReasons` as buttons, "Never from <site>" and Undo (`RejectedMark`, `POST .../reject`); the candidate stays in the list, dimmed and untickable; a note above the list says how the round was ordered with what the person taught it (`round.feedback`), a rank line says when a story leans to what was marked, and "What you taught the ranking" at the end lists every mark and blocked site with Take back / Unblock (`app/api/ingest/feedback/[[...path]]/route.ts`: `GET` and `POST forget` only). All through `app/api/ingest/rounds/[[...path]]/route.ts`, which forwards only the round endpoints it names, and a kept photo (`GET <id>/photos/<name>`, the names photos.py gives) as binary. Checked by `scripts/e2e.py` ("Discover: you against the AI") |
| `/` (`app/page.tsx`) | Paste article URLs; each gets a `JobCard` driven by `lib/useAnalysisJob.ts`. Shows the top topics as a dot plot on the real similarity scale with the run's match threshold (`TopicFit`); picking one shows *that topic's own keywords* beside it (`TopicKeywords`, both in `TopicPanel`), not the article's yake keywords. Below: sentiment as one negative/neutral/positive bar (`SentimentBar`), and the quality dimensions grouped by their weight in the positive-impact score (`ImpactProfile`; the score's meter against the run's minimum only for a result from before 2026-12-10, when admission's tone gate was removed). Claims appear as rows the moment they are selected and each fills in with its own verdict as it finishes — it folds events with `lib/liveTrace.ts`, the same fold `/live` uses, rather than matching the phase literals a second time |
| `/reader`, `/reader/[id]` | The reader view, for a reader rather than an operator: published articles only (`GET /api/reader/articles`), filtered by topic and language (written to the URL with `replaceState`, like `/graph`'s tab) and paged; an empty feed says whether the lake holds nothing or nothing passed. An article (`/api/reader/articles/[id]`, the id stable across re-analyses) shows each claim's verdict and confidence, its sources and why each was trusted. A claim whose search or model failed reads **Not checked**, never as its stored UNVERIFIED, and is counted apart from the verdicts; an article none of whose claims was judged shows NOT_CHECKED. Shapes and helpers in `lib/reader.ts`, components in `components/reader/`; the source ratings reuse `LiveTrace`'s `Rating` and `.trace-*` classes. No article body and no scraped page reach it: the stored lead and a link. **In Catalan, Spanish or English** (`lib/readerText.ts`, one dictionary per language behind the `ReaderText` interface, so a string missing from one language fails the typecheck; no i18n library): `?lang=` when the reader chose (`components/reader/LanguageSwitch.tsx`, kept in the URL beside the filters by `lib/useReaderLang.ts`), else the article's own language, else the browser's, else English; `<html lang>` follows while the page is open. Only the page around the content is translated: headlines, claims, the model's explanation and sources stay as written, each marked with its `lang` where known. Topic names are translated by the classifier's display name; an unknown one shows as sent |
| `/reader/stories/[id]` | A published article of the newsroom's own (`docs/decisions/writing.md`, "Publishing"): the snapshot taken when a person published it, never the draft. **The one page rendered on the server**, so its text and `generateMetadata`'s title, description and Open Graph tags are in the HTML, and a taken-down story answers a real 404 (`not-found.tsx`). It reads `GET /reader/stories/{id}` itself in `loadStory.ts` - server-side, with the proxies' `headers()` and `no-store`, and `export const dynamic = "force-dynamic"` - since a server component has no use for its own proxy; a failure shows a plain message, never the backend's address. The page around the story is in `?lang=`, else the story's language, else the request's Accept-Language (the 404 too); dates through `readerText`'s `dateIn`, in UTC with an explicit locale, so a server's own locale never leaks into the page. The body through `components/drafts/ArticleBody.tsx`, each source as `#source-<n>`, the fact-checks with `VerdictBadge`, a link to `/reader/<sourceArticleId>`, and the AI disclosure (which models wrote it, whether a person edited it) before the text. `/reader` lists the published ones above the feed (`components/reader/StoryList.tsx`, `GET /api/reader/stories`), absent while there are none. Shapes in `lib/stories.ts`. No operator control on either: approving, publishing and unpublishing are `PublishPanel` on `/drafts/[id]` |
| `/reader/feed.xml`, `/reader/sitemap.xml` | Route handlers, not pages: the RSS 2.0 feed (stories and checked articles in one list, newest first, 50; `?lang=` words the channel and the verdict lines) and the sitemap (the reader, the guide, every story and checked article, each with its `?lang=` alternates). Under `/reader/` because Caddy serves nothing else without the password. Both read the backend's open reader endpoints server-side through `lib/publicSite.ts`, which also gives `/reader/[id]/layout.tsx` the article for its metadata (the page itself is a client component and cannot export any) and `app/reader/layout.tsx` advertises the feed. Absolute links from `PUBLIC_SITE_URL`, else the forwarded host. Untested beyond the typecheck and a stub run: there is no frontend test runner |
| `/universe`, `/robots.txt` | Route handlers, public in Caddy's `@reader` (2026-12-01). `/universe` is the menu's link to the readers' universe, which is another site: a 307 to `UNIVERSE_ADDRESS`, read on each click because the pages are prerendered, and never from the request (a 404 when the deployment serves none, port 4321 when unset). In the menu it is a plain `<a>`, not `next/link`, which would prefetch the redirect. `/robots.txt` allows the shared public pages and what they load, disallows the rest, and names the sitemap. |
| `/reader/guide` | How to read the verdicts: the five, Not checked, the article's worst-claim-wins verdict, what a confidence is and is not, the sources, and why no accuracy is published yet. Server-rendered, its language from `?lang=` else Accept-Language. Every badge on the reader's pages links to its section (`VerdictBadge`'s `guide`, anchors `#true` ... `#not-checked`); the operator pages' badges do not link |
| `/live` | A second screen: every job the backend is running or ran recently, from any client. Per claim: the SearXNG queries, every source found and the engines behind it, the rating each received, and the verdict — filling in as events arrive. `lib/useLiveJobs.ts` polls `GET /api/jobs`; `lib/liveTrace.ts` folds events into that view. `?job=<id>` opens that run first and outlined; a run the list no longer holds (a restart, eviction) is fetched by id from the journal and pinned on top |
| `/drafts` | The writing flow's start (`docs/decisions/writing.md`): the drafts, newest first, and `NewDraftForm` - an analysed article from the reader's 50 newest published ones (`GET /api/reader/articles`) or by URL, prefilled from `?url=` (Analyze and Live link here for a run that passed, via `components/drafts/WriteArticleLink.tsx`) or `?from=<reader id>`; the language (`LANGUAGES`, Catalan by default); the editor's indications (4,000 characters). `POST /api/drafts` answers 202 with the draft still being written, then `router.push` to it. Behind the site password, like everything but `/reader` |
| `/drafts/[id]` | One draft, polled every 2 s while `busy`, one component per stage taking `DraftStageProps`. The writer's is `DraftEditor`: title, subtitle and body through `ArticleBody` (`[n]` links `#source-n`); the sources (shown as soon as they are saved, before the model answers) with origin, outlet, rating and what the writer saw; the fact-checks with `VerdictBadge` (a `NOT_CHECKED` one reads "Not checked"); metadata; history; a person's edit (`PUT content`), never while `busy` or published. Between the editor and the review, `DraftCheckPanel` (2026-11-17): the draft's own fact-check - how many cited sentences their sources support, the unsupported ones with their support, the ones citing nothing - and **Check the draft** (`POST check`); approval needs it. Between the review and publishing, `RewritePanel` (`docs/decisions/writing.md`, "Rewriting"): each review metric's score against its target (the defaults from `GET /api/writing/targets`, its own proxy since `/drafts/targets` is shadowed by `GET /drafts/{draft_id}`; editable for the next rewrite, not saved) as met, below or **not scored** - a metric the reviewer could not score counts neither way and is drawn dashed, without a bar; what a rewrite would address; optional instructions; rounds; **Rewrite** (`POST rewrite`, 202 busy, then the page polls), "Review first" with no review of the current text, emphasised when a target is unmet; the history newest first with each revision's reason, model and headline scores, and **Restore** (`POST restore`) for every earlier text. Nothing runs while `busy` or published. Every draft call goes through `lib/drafts.ts` `draftsApi` and the one proxy, `app/api/drafts/[[...path]]/route.ts`. Below `PublishPanel`, `PackagePanel` (2026-11-10): build a ready-to-post package of an approved or published draft (WordPress, Instagram carousel, stories, TikTok), its thumbnails, captions to copy, steps, a zip, and "Send to WordPress as a draft" when the site's keys are set; through its own proxy, `app/api/packages/[[...path]]/route.ts`, which names the paths it forwards and relays files as binary. Shapes in `lib/packages.ts` |
| `/photos` | An article's opening photo by AI (`docs/decisions/photos.md`), in the Newsroom group after Drafts: **Pre-prompt** (a fold: the brief, saved as a version, back to the built-in one, the saved versions, and the fixed rules read-only); **A new photo** from a draft (`GET /api/drafts`) or pasted text, with indications; the open session (`?session=`, `replaceState`, polled every 2 s while `busy`, rescheduled only behind `cancelled`): `PromptPanel` (what the photo shows, why, what was left out, alt text, who wrote it; the prompt editable - "Keep my edit" adds it beside the model's - and "Write it again"), `PaintControls` (model - SD 3.5 Large, Large Turbo, Medium, FLUX.1 [dev], [schnell], from the config, each with its note and licence - GPU with its price an hour, shape, steps and guidance from the model's defaults (no guidance for the distilled ones), seed, 1-4 photos, which prompt; the estimate from the seconds per step-megapixel measured for that model on that GPU), `PhotoCard`s (the image with "AI-generated illustration" on it, what made it, Use it / Almost / Reject, reasons grouped by the part they blame, a note; judging works while the next photo paints); `PhotoSummaryPanel` (verdicts per pre-prompt and per who wrote the prompt, the reasons, the cost, the dataset as CSV/JSONL); recent articles. Components in `components/photos/` with their own CSS module; shapes in `lib/photos.ts`; one proxy, `app/api/photos/[[...path]]/route.ts`, naming every path and relaying images and the dataset as they came |
| `/trace` | One article's journey through every stage (2026-11-03): `?q=` takes any id a page shows - the URL, a job id, a draft or story id, a reader id - and `GET /api/trace` (backend `GET /trace`, `src/services/trace.py`) answers with the rounds that listed it (place, the AI's score and reason, who sent it on, its job), its jobs (memory and journal), each lake run (raw → processed → exploitation record ids, parents, code revision, models, overrides, outcome), the reader's decision and the drafts and stories written from it. Five stage tiles, each linking to the page that shows that stage in full; "Analyse again" / "Enrichment only" only **prefill** `/?url=` and `/enrich?url=`, never start a run. Without `?q=`, the recently analysed articles to pick from. Each run's every threshold is behind a fold (`Lineage.thresholds`, from 3 Nov on). Before anything is traced, **Check the lake's integrity** (`GET /api/lake/integrity`, asked for, never on load: it opens every record). Shapes in `lib/trace.ts`. **Everywhere else links in**: `components/TraceLink.tsx` on Analyze's and Live's job cards, Discover's "Sent to analysis" list (beside each pick's `/live?job=`), `/drafts/[id]` and Graph's related articles; and the header's `components/QuickJump.tsx` ("/" focuses it), hidden on `/reader` like the link itself, because `/trace` is behind the password. Checked by `scripts/e2e.py` ("Trace") |
| `/claim` | One claim → verdict, evidence, sources rejected, and the LLM's pre-recalibration answer |
| `/enrich` | URL and/or text → what was extracted (title, author, date, body, each tagged typed-in / extracted / missing), then topics, keywords, entities, claims, sentiment, quality, embedding shape |
| `/corrector` | Text → the 7 corrector metrics |
| `/scraper` | A **source health panel** (`components/SourceProbePanel.tsx`: starts `POST /api/scraper/probe`, polls `GET` every 2s only while it runs; up / degraded / down per source, feed vs topic-page links, a sample of extractions, and a banner when SearXNG's engines are down). A card pointing to `/discover`, where ingestion now starts (the one-shot ingest panel is gone). Then every page fetch the backend has made, per domain: requests, success rate, why the rest failed (too short / no content / HTTP error / timeout / connection / blocked), last request and last failure. Below that, the articles actually stored in the lake per domain (scraped vs unique, title/author/date coverage, what became of them) and a per-day chart (`components/DailyBars.tsx`). Then **Time to reception** (`components/FreshnessSection.tsx`, `GET /api/scraper/freshness`, loaded once and on Refresh, not polled): per source, the median hours from publication to first seen, to fetched and to the reader. Polls `GET /api/scraper/stats` and `/api/scraper/articles` every 10s, `cache: "no-store"` like the job routes |
| `/sources` | A health check of every source YAML, disabled ones included: discovery (links found, via feed or homepage, or why none), then 1-5 sample articles each run through the real extraction cascade - outcome, strategy, title / author / date (a missing one shown as **missing**), body length, time. Verdict per source: working / partial / broken; a Re-check button per source. Nothing is stored or analysed. `POST /api/sources/check`, behind the storage key |
| `/graph` | The Neo4j graph, three tabs (`?tab=schema|explore|related`). **Schema**: the declared labels and relationships drawn with live counts (`components/graph/SchemaDiagram.tsx`, hand-placed), click one for its properties and a "query these" jump. **Explore**: a read-only Cypher console with presets from the backend, `$params` as inputs, results as a table or a node-link canvas (`GraphCanvas.tsx`, over the dependency-free `lib/forceLayout.ts`); click a node for its properties, expand its neighbours in place. **Related articles** (`?article=<url>`): what connects one article to the others, with each weight shown. A Sync button (`POST /api/graph/sync`) and a link to Neo4j Browser. All through `app/api/graph/[...path]/route.ts`, which forwards **only** the six known paths - a catch-all that forwarded anything would be an open proxy with the storage key attached |
| `/evaluation` | What the evaluation has produced, read from `backend/data/evaluation/` on every refresh (`GET /api/evaluation`, behind the storage key). The hand-labelled set against its 150-fact target, the verdict × topic-group balance (`components/evaluation/BalanceMatrix.tsx`), its make-up by language, claim type, evidence tier and annotator (AI-labelled facts apart until a person checks them), the claim selector's precision per daily batch and per skip reason, the harness's model runs with 95% intervals, the median seconds a claim took (`responseTime`, else the older `usage.unitLatency`; the 90th percentile in its title) and the confusion matrix (`RunsPanel.tsx` reads `metrics.json` defensively: an unknown key shows "–"), and every fact, filterable. Charts use one hue; verdict colours only on the badges. Shapes in `lib/evaluation.ts`, not `types.ts` |

**The Following dock** (`components/FollowingDock.tsx`, in `app/layout.tsx`;
2026-11-03): the articles this browser sent to analysis - Discover's queue
and every Analyze job card call `lib/following.ts` `follow()` - in the
corner of every operator page, each with its live phase
(`CURRENT_PHASE_LABELS`), then its outcome (on the reader + verdict,
withheld, rejected at admission, failed, gone), and its `/live?job=` and
Trace links. Kept in localStorage (a per-viewer convenience, every access
guarded; `useFollowing` is null until read, so loading is never mistaken
for a new follow, which would pop it open on every page). **Only running
jobs are polled** (`GET /api/jobs/batch`, every 3 s, rescheduled behind
`cancelled`); a finished one is summarised once and never asked again,
since its full record is hundreds of KB. Hidden, and not polling, on
`/reader`. `scripts/e2e.py` checks it follows a job across pages, and the
existing "leaving the page mid-poll" check still holds with it mounted.

**The edition** (`docs/decisions/editions.md`): the header's Positive /
Devastating switch (`components/EditionSwitch.tsx`) sets `lib/edition.tsx`'s
context, kept in localStorage and on `<html data-edition>` (globals.css
turns the accent crimson). `/discover` asks for that edition's catalogue
and makes rounds in it (a round opened by link switches the page to its
own), `/` sends `thresholds.edition` with the edition at submit time,
`/drafts` lists and writes that edition's drafts, `/reader` shows its
feed - the Devastating one through `/api/newsroom/reader/`, behind the site
password, since the public proxies never forward an edition (`readerApi` and
`readerHref` in `lib/reader.ts`; never fetch or link a reader article without
them where the edition can be Devastating) - and `/graph` shows, queries and syncs that edition's own Neo4j
(`?edition=` through the graph proxy, its Browser link on 7475 for the
Devastating one). Wait for `ready` before reading it: until then it is only
the default. On `/discover`, "Articles per source" starts at 1
(`DEFAULT_PER_SOURCE`) and goes back to 1 when the edition changes; a
reopened round shows its own. The switch's buttons reset the global
`button` rule's `margin-top` and fill - inheriting them put both options
on the pill's floor.

`lib/types.ts` mirrors the backend's response shapes exactly — keep it in
sync when a backend response changes.

## Two things that must not be removed

Both are real incidents; `docs/decisions/incidents.md` has the detail.

1. **`src/app/api/jobs/[jobId]/route.ts` must keep `cache: "no-store"`.**
   Next.js 14 caches server-side `fetch()` GETs by default, so every
   1-second poll after the first was served a stale response. The UI sat
   on the first phase forever while the backend had already finished.
2. **In `useAnalysisJob.ts`, the `setInterval` after the first
   `await pollOnce(...)` must stay guarded by `cancelled`.** Otherwise a
   cleanup firing while that poll is in flight leaks an interval nothing
   will ever clear.

The first is covered since 2026-10-20 by `./scripts/check.sh e2e`
(`scripts/e2e.py`): it polls `/api/jobs/<id>` twice against a stub
backend and fails when the second answer is the first one cached -
checked by taking `no-store` out, which it caught. The second is too,
since later the same day: the script drives headless Chrome over the
DevTools protocol, starts a job on `/`, has the stub hold its first poll
for three seconds, navigates to `/reader` meanwhile, and fails if any poll
arrives after leaving. Taking the `if (cancelled) return;` before
`setInterval` out made it fail (4 polls after leaving, one a second).
Bulk mode is checked the same way: `useBatchAnalysisJobs` has the same guard, and taking it out failed the check too.

The same two rules apply to the Live screen: `app/api/jobs/route.ts`'s GET
is `cache: "no-store"`, and `useLiveJobs` reschedules its timer only behind
`cancelled`.

## Per-claim events interleave

The backend fact-checks an article's claims **concurrently**, so one
claim can be judged while another is still searching. Anything reading
`PhaseEvent[]` has to be order-insensitive per claim. Two things from the
backend make that workable, and both must keep being used:

- **`claims_selected` carries the whole claim set** (`claims: [{index,
  text, anchorScore}]`) before any claim has been checked. Create the
  rows from it. Rows created from whichever per-claim event arrived first
  reshuffle themselves as the run progresses.
- **Every per-claim event carries `claimIndex`** as well as `claim`.
  `liveTrace.ts` reads the index first and falls back to the text,
  because runs replayed out of the journal may predate the index.

See `docs/decisions/concurrency.md`.

## PhaseStepper

`components/PhaseStepper.tsx` renders the job's phase events as six
stages: Fetch → Enrich → Validate → Fact-check → Store → Done. It matches
backend phase names as **string literals**, so a renamed phase silently
breaks a stage. The Store stage tracks staged writes: `storing` /
`stored_layer` fire per layer (four writes in a clean run — raw,
processed, processed again with the report, exploitation) and the final
`stored` event carries the editorial outcome.

It works from the *set* of phases seen and counts `claim_checked` events,
which is why concurrent claims did not break it. Its one ordered read is
the status line: while claims are in flight that becomes "checking N
claims, M done", because there the last event belongs to whichever claim
emitted most recently and describes nothing.

## The Live screen

`lib/liveTrace.ts` is a pure fold from `PhaseEvent[]` to a per-claim trace.
It matches phase names as string literals against the backend, like
`PhaseStepper`, and is deliberately tolerant: a missing field leaves a gap
rather than throwing, because the events also come out of the journal and a
viewer that crashes on one odd event shows nothing for a run still going.

Source URLs come from web search results, so `components/LiveTrace.tsx`
only turns `http(s)` URLs into links (`safeHref`, `lib/links.ts` - one rule
for LiveTrace, the source health panel, the graph and Discover). Keep it
that way.
`reliabilityKnown: false` is rendered as "unrated" — it is the default for
an unrated domain, not a rating.

## What a claim is checked as

`components/ClaimFocus.tsx` (2026-11-03), above each claim's search on
`/live`: the kind (a fact, reported speech, an opinion), who is speaking,
the statement that was searched and judged, the sentence made
self-contained and the questions that would settle it - from the
`claim_restated` event, folded into `ClaimTrace.restatement` by
`lib/liveTrace.ts`. Without a restatement it says the sentence was checked
as written and how to turn restating on. On `/` the claim row adds
"Checked as: ..." when it differs from the sentence, and the form has a
per-run checkbox that sends `thresholds.claim_restatement` - per run
rather than `backend/.env`, because the evaluation harness reads `.env`.
The reader shows `checkedAs` ("What was checked:", and for reported
speech that the fact in the quote was checked, not whether it was said) in
all three languages (`readerText`'s `checkedAs` / `checkedAsQuote`).
Checked by `scripts/e2e.py` ("What a claim is checked as").

**`scripts/e2e.py` builds into `.next-e2e`** (`next.config.js` `distDir`
from `NEXT_DIST_DIR`): building into `.next` while `npm run dev` served
from it made every dev page answer 500 until the dev server was restarted.

## Where the time went

`components/TimingBreakdown.tsx` (2026-10-22): an article's stages
(fetch, enrich, admission, claim selection, fact-check, store) as one
bar from the events' `at` times, and per checked claim a collapsible
"Time" block - search, pages, ranking, waiting for the model, the model
- with each query's seconds, results and route, each page's seconds and
outcome, and the model's tokens. On `/live` (inside `LiveTrace`) and on
`/` (each job card, claims matched to the fold by their text). The
numbers come from `lib/liveTrace.ts`'s `timing` fields, which read the
backend's event fields (`backend/CLAUDE.md`) and fall back to event
timestamps, so a run from before they existed still shows its totals.

## The graph page

Node colours are fixed per label in `lib/graphStyle.ts` (the `--series-*`
slots; `Verdict` nodes take the verdict colours), shared by the schema
diagram and the result canvas so one colour means one kind of thing.
Evidence URLs came from web search: `graphStyle.safeHref` only links
`http(s)`, like `LiveTrace`. The tabs are hidden with the `hidden`
attribute rather than unmounted, so a result survives switching tabs;
`.graph-wide[hidden]` must keep its `display: none !important`. The tab
is written to the URL in `switchTab`, not an effect - in dev, Strict
Mode's double effect put `tab=schema` back before it was read.

## Design system

A single hand-written `src/app/globals.css`: CSS variables, light/dark
via `prefers-color-scheme`, `prefers-reduced-motion` respected. **No UI
library, no Tailwind**, and no dependencies beyond `next`/`react`/
`react-dom`. Keep it that way unless there is a real reason not to.

## Known gap

Per-run thresholds are plumbed but unreachable: `useAnalysisJob` accepts
`ThresholdOverrides` and no page passes any, and `StorageInfo` /
`ResolvedThresholds` are declared and never rendered. The backend feature
is complete; the UI for it does not exist.
