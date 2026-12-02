# Last chat - 2 Dec 2026: the pipeline's news into the database, a story's words, how it connects

You asked for a preset that takes the news the pipeline proposes, downloads
them from the web, enriches them and puts them in the knowledge graph; that
the news app show the text; and, if there was a better way to show how
stories connect, to build it. Asked what you meant, you answered:

- **What the database holds is never changed**, and each run takes only what
  is new.
- **The app shows only what it shows now**, the site's posts: the news stay in
  the database.
- **Enriched only, not fact-checked.**

Committed on `dev` as `70759c5`, with this note in the commit after it.
**Not pushed.**

### The news, in one command

`./scripts/update_news.sh` (or `make update-news`), and step 7 of
`./scripts/update_app.sh` (`--no-news` skips it). Backend: `POST` and `GET
/imports/news`, `backend/src/services/imports/news_sync.py`. For each of the
five topic groups:

1. a round, as `/discover` makes one, marked `preset: "news"`, so it is listed
   there and its picks can still be sent to a full check;
2. the AI's choice of it (Groq first), waiting for a person's own selection if
   one is running;
3. up to 2 of its picks downloaded, enriched, and written to the lake and the
   graph: unchecked, never publishable, never evidence.

**Never written over:**
- an article the lake or the graph holds, by host and path, also under the
  address its page gives;
- an article a full check is queued or running for (`JobStore.in_flight`);
- the graph is asked again just before each write.

**At most 2 a group, 10 a run.** That is your rule of 10 Nov
(`ai_selector.AI_PICKS_PER_TOPIC`). I had set 4, and every round gave 2.

Each run is kept in the backend's `data/imports/news/<id>.json`.

### In the app (the universe)

- **A site post's own text:**
  - `site.json` now keeps each post's text and its list of sources;
  - `GET /map/articles/{id}/text` serves them, for the site's posts only;
  - the panel shows the opening, the rest on a click, and the sources as links.
- **How it connects** (`universe/src/scripts/web.ts`). The panel opens on a
  diagram: the story, the names it shares, and the stories those names reach.
  - Under it, a list that says why: "both name Brasil, Colombia and UNICEF".
  - A rare name counts for more than a common one (España is in 42 posts).
  - Outlets a story only cites are left out (the BBC, The Guardian, the
    site's own name).
  - Hovering a name highlights its lines. Clicking opens a story, or a name's
    stories.
  - A name's panel says what it is "named together with".
- **The 3D network leaves out the same outlets:** organisations went from 53
  names to 33.

### Runs and checks

- **First run:** 9 articles brought in, 1 failed.
- **Second run, health only:** 1 more brought in. The failure repeated: a Good
  News Network page answers a reader without its cookies with a redirect to
  itself. It is retried on every run while the AI keeps choosing it.
- **The app still shows exactly the 206 posts.** The new articles are in the
  graph, marked unchecked (`fact_check_skipped: "import"`).
- **`./scripts/check.sh`:** 3,178 backend tests, 37 of `inference/`, 49 of
  livecheck, and the frontend and universe typechecks. 21 were skipped, as
  always here: they need `inference/` on the host.
- **`./scripts/check.sh graph`:** 7 tests against the real Neo4j.
- **`./scripts/check.sh universe-e2e`:** 13 checks, 4 of them new, for the
  diagram and the text.

### Written down

- `docs/decisions/news-map.md`: "The news the pipeline proposes, a story's
  words, and how it connects".
- `docs/decisions/storage.md` ("Imports"), `backend/CLAUDE.md`, `CLAUDE.md`,
  and the roadmap's 2 Dec line.

### Still yours to decide

- **More than 2 news a group** needs your 10 Nov rule changed.
- **A post you edit on the site** is still updated in the graph by
  `update_app.sh`; fact-checked posts are kept. Say if that should stop too.
- **The mobile prototype** shows no text yet.
