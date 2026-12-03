# Last chat - 3 Dec 2026: the public reader, the test half, blind rounds only

You asked for the next items of `TODO.md`: step 24 with its tests, the third
source check, the Windows desktop's runs ("if not possible just remove, maybe
just simply execute it"), the selection rounds all blind with the rest taken out
of the plan, and `TODO.md` put right. Then to commit, write it here and push.

### Step 24: the public reader shows the Positive edition only

- **Before:** a request that named no edition got both. That day one article
  nobody had fact-checked, and one story written from it, were on the public
  reader.
- **Now** `/reader`, its pages by id, the RSS and the sitemap are the Positive
  edition's. The Devastating one takes the API key (`reader_edition` in
  `backend/src/api/routes.py`), and an article of the other edition is a 404.
- **The key alone would not have closed it:** the frontend's public proxies send it
  for every visitor. They never forward an edition now; an operator's question goes
  through `frontend/src/app/api/newsroom/reader/`, behind the site's password.
- A story records its edition, the lake's map takes the Positive one, and a package
  of a Devastating story has no public link.
- `docs/decisions/editions.md`, "The public reader".

### The test half, run on this laptop

The desktop's folders cannot be reached from here, so its two replays are out of
the plan. The 70 claims were run in one sitting, by rules written first
(`backend/data/evaluation/experiments/test-half/`):

| Who answers | Right of 70 | Confidently wrong | Altered claims caught (of 15) |
|---|---|---|---|
| Always answering TRUE | 46 | 24 | 0 |
| 3B, no evidence | 24 | 35 | 9 |
| 3B, its own search (the pipeline) | 41 | 24 | 3 |
| 3B, the annotator's pages | 40 | 12 | 3 |
| 9B, the same search results | 48 | 15 | 11 |

- The search is worth 24 points to the 3B. Better pages do not make it more
  accurate, only more careful.
- The 9B reads the same pages better, and the gain is all on altered claims.
- No run beats always answering TRUE by more than chance. Nothing was adopted or
  tuned on it. Most labels are the AI's, unreviewed.

### The selection: blind only

- The ten assisted rounds are dropped. In the plan, the docs and the thesis there
  is now a loop instead: improving the AI's choice from what users and journalists
  decide, judged only on blind rounds decided after each change
  (`docs/decisions/selection.md`, "Iterating on what people decide"). Not built.
- RQ3 in the thesis is filled with your 18 blind rounds: about three in ten of the
  AI's picks were yours, kappa 0.19 [0.04, 0.34].
- **You sent two more rounds that day** (trending, 3 stories; society, 2). The AI has
  not been run on them, so they are not in those figures.

### Checks

- `./scripts/check.sh`, twice, with `inference/` running on the host so nothing
  needing a model was skipped: 3,212 backend tests, 37 of `inference/`, 49 of
  livecheck, and the frontend and universe typechecks.
- `./scripts/check.sh e2e`: every check, with new ones for the two editions.
- **Not checked:** the thesis was not compiled (no LaTeX here), and the Docker stack
  still runs the image from before step 24.

### Still to do

In `TODO.md`, in order. First: day 4 of discovery and trends, the two rounds above,
rebuilding the app's images, and reading the thesis. The third source check is due
on 8 Dec; it could not be run sooner, since the checks are a week apart.

---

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
