# The news map: the readers' app

Asked for on 2026-10-29 by the author: an app for readers where the news
feels like one enormous graph. Each article is a point, joined to its
entities and topics, and the topics sit in sections, so the whole reads
as a cloud of points. The goals are in `docs/goals.md`, "News map"
(N1-N9). Built on `feature/news-map`.

**In short.**

- Every published story is a point on a disc whose five sectors are
  the topic groups. A point's place depends on the story alone, so the
  map never shifts (N1).
- It is drawn by regl in one call (N2), searched by name, word and
  meaning (N3), read by day in Madrid's time (N4), and personalised
  through accounts kept in their own database (N5), with what a reader
  follows, saves and connects (N6).
- For you ranks the stories with parts a reader can see add up (N7);
  since 1 Dec three of them are a PageRank from the reader's own stories.
  The readers' universe has none since 14 Dec: it shows the site's own
  sections, in the reader's language ("The site's own universe").
- Its budget (N8) holds for first paint, size and picking; frames wait
  for a run on an idle machine.
- Public pages and routes: `/map`, `/today`, `/for-you`, `/account`,
  with `/api/map/*` and `/api/account/*` in front of `/map/*` and
  `/account/*`. Every one forwards only its own routes.

## The map's data (N1, 2026-10-29)

`backend/src/services/news_map/`: `layout.py` decides where an article
goes, `days.py` which day it belongs to, `index.py` keeps the map in step
with the lake. `backend/src/api/map_routes.py` serves it, open like
`/reader`.

### Where an article goes

The map is a disc of radius 1. The five topic groups are sectors of it,
in `TOPIC_GROUPS`' order, clockwise from the top. The circle is cut into
one slot per topic plus 0.6 of a slot of empty space after each group,
so a group's sector is 4 or 5 slots wide and the sections read as
sections. Each topic's anchor is its slot's centre, on one of two rings
(0.60 and 0.88), alternating around the whole circle.

An article sits at its **main topic's** anchor. A second topic within
0.05 confidence of the main one pulls it towards that topic's anchor, by
up to 0.045 when tied. Then its embedding moves it by up to 0.075 (the
cluster's radius), so similar stories sit side by side within a topic.

Three things were measured, not assumed:

- **Not a confidence-weighted mean of the anchors**, which the goal first
  said. The classifier's confidences are compressed. The first article
  read on 29 Oct had Entertainment 0.373, Sustainability 0.360 and
  Cities & Society 0.350: three topics in three groups, whose mean is
  near the centre. Every article would have ended up there, with no
  sections. The main topic decides the place, and a second one counts
  only when it ties it.
- **The pull is a distance, not a share of the way.** As a share
  (0.30 of the distance), that first article moved 0.25 from its anchor,
  past a neighbouring one (Arts), because the other anchors were across
  the disc.
- **The rings alternate around the whole circle.** Alternating within
  each group put two neighbouring groups' edge anchors on the same ring,
  0.18 apart (Food and Arts). The radii and the gap were then searched
  for the widest closest pair with a gap still visible: 0.287 apart
  (0.239 before), over the 0.24 that two clusters at full pull need. A
  test holds it. 23 topics cannot alternate around a circle, so one pair
  shares a ring: two outer anchors across a group's gap.

**The squash is tanh, not r·z/√(1+|z|²).** Drawn at 3,000 articles,
the first squash made rings and crescents: dense at the cluster's edge,
empty in its middle. Embedded by bge-m3, the 139 hand-labelled claims
gave a projection centred near 0 (mean -0.05, -0.03), spreading 0.78 a
side, with |z| at a median of 0.98 and a p90 of 1.67. That squash put
half of every cluster in its outer 30%. `tanh(|z| / 2)` puts the median
point at 0.46 of the radius and still keeps every point inside it. A
topic's own lean (a mean |z| of 0.22-0.64 across the eight largest
topics, a spread of 0.47-0.83 within each) now shifts its cloud a little
instead of flattening it against the edge. Not yet released, so
`LAYOUT_VERSION` stays 1.

An article with no vector is placed by its topics, with a deterministic
offset from its id, and says `approx: "no_vector"`. One with no known
topic goes on a ring just outside the disc (1.08), saying `"no_topic"`.

### Why positions never move

**An article's place is a function of that article and `LAYOUT_VERSION`
alone.** No corpus statistic and no fit, so a new article moves no old
one (a test). The embedding offset is a projection on a fixed random
basis seeded by the version, not a PCA of the corpus. A PCA would move
every point each time it was refitted, and needs a corpus the lake does
not have yet (2 publishable articles on 29 Oct). A unit vector's
projection on a random unit direction spreads by about 1/sqrt(1024), so
it is scaled to roughly N(0, 1) and squashed into the cluster's radius.
Changing any layout constant changes the map, so it changes
`LAYOUT_VERSION` too.

A PCA basis fitted once, saved and versioned is the natural next step
when there are a few hundred articles. It would spread similar stories
better than a random projection.

### Which day

The day is Madrid's: a reader opening "today" at 00:30 there expects what
was published after midnight there. A time with a zone is converted. A
naive time is read in its **source's** zone, from the source YAML's
`country`, not as Madrid's: on 29 Oct 11 of the 32 enabled sources were
Spanish and 20 wrote in English, from the UK, the US and Australia.
`INT` and `EU` are read as UTC. With no publication time, the time it was
checked decides.

### The index

`MapIndex` sits on `ReaderIndex.published()`, a method added for it, so
which run of an article is current and whether it is published are
decided in one place. Each published record is read once (its
exploitation record and, for the vector, the claims, the evidence URLs
and the body, its processed one) and kept until the reader drops it. An
unchanged lake costs no read (a test). The vectors stay in memory as
float32: 4 KB an article, 40 MB at 10k.

**Entities.** GLiNER's spans include "D", "J" and "universidad" as people
and companies (the first record read). A name needs two characters and a
capital to be shown. An article's entities are ranked by being named in
the title, then by mentions in the title and body, then by type (who
before what). An entity spelled several ways is shown the way most
articles spell it, ties going to more capitals. Keys are the graph's own
(`entity_key`), so the map and Neo4j name the same entity the same way.

**Related articles** use `/graph/related`'s weights: a shared claim 3.0,
a shared evidence page 1.5, a shared entity 2 / (articles naming it), a
shared topic 0.3. A test reads them out of the Cypher query, so the two
cannot drift. They are computed from the lake, so the map's links work
whether or not Neo4j is up.

### What leaves the server

| Route | What |
|---|---|
| `GET /map/articles[?day=]` | The frame (groups, topic anchors, layout version) and every published article as columns (`id`, `title`, `lang`, `day`, `src`, `g`, `t`, `e`, `v`, `x`, `y`, `approx`). Sources and entities are indices into tables in the same document |
| `GET /map/entities[?limit=]` | Entities named by more than one published article, each at the mean of its articles' places |
| `GET /map/articles/{id}/links` | Its topics with confidence, its top 5 entities with their article counts, and up to 10 related articles, each with what joins them |

Only what `/reader` shows. A test checks that no body, scraped page,
lineage, record id or embedding is in any of the three. The articles
come as columns (one list per field) rather than one object per article:
smaller, and decoded straight into typed arrays (N8). They are gzipped
once per set of articles and filter, with an ETag that changes only when
the set or the layout does, so a revisit is a 304. **At 10k synthetic
articles the payload serialises in under 200 ms and is under 1 MB
gzipped** (gzip at level 4: 21 ms against 185 ms at level 6, for 6% more
bytes, which is what had made this test flaky under load) (a test: the best of three runs, in CPU time, since the wall
clock failed it inside the full suite while the model benchmark loaded
the machine and passed it alone).

## The renderer: regl, measured against sigma.js (N2, 2026-10-29)

`frontend/src/app/map/bench` draws the same synthetic points (the real
frame's 23 anchors, 0.075 clusters) through `lib/mapRenderer.ts`, the
regl renderer the map runs, or through sigma.js 3.0.3 on graphology, along
the same 180-frame pan and zoom. Each frame is drawn synchronously and
waited for by reading a pixel back. `gl.finish` was not enough under
ANGLE: the first run timed regl's 50k points on SwiftShader at 0.2 ms.
Every run also counts the pixels its first frame lit, as proof it drew.
`scripts/bench_map_renderers.py` runs it in headless Chrome 155 on two
backends:

- **The dev laptop's integrated GPU**, through
  `--use-angle=vulkan --enable-features=Vulkan --ignore-gpu-blocklist`
  ("Intel(R) Graphics (MTL)", Mesa). Without those flags, or with
  `--disable-gpu`, headless Chrome draws in software.
- **SwiftShader**, that software path: a reader with no usable GPU.

Milliseconds per frame, median / p95, 29 Oct 14:0x, with the model
benchmark loading the CPU (load average 13-18 on 14 threads).
`backend/data/evaluation/experiments/news-map/renderers-2026-10-29.json`:

| | regl | sigma.js | an empty regl frame |
|---|---:|---:|---:|
| Intel GPU, 10k | 8.8 / 14.1 | 14.2 / 23.0 | 10.3 / 17.0 |
| Intel GPU, 50k | 10.4 / 19.9 | 15.1 / 25.7 | 8.6 / 12.7 |
| Software, 10k | 19.9 / 36.6 | 324.6 / 543.6 | 4.0 / 9.0 |
| Software, 50k | 33.5 / 61.9 | did not finish in 180 s | 3.8 / 6.6 |

First frame (setup, upload, first draw): regl 149-249 ms, sigma 352-1,763 ms.

**On the GPU an empty frame costs what a full one does.** The time is
Chrome's read-back round trip to its GPU process, and regl's points add
nothing measurable on top of it at 10k or at 50k. sigma's sit about 5 ms
above it. In software regl draws in 16 ms at 10k and 30 ms at 50k;
sigma takes 320 ms, and could not finish 50k. So **regl**: as fast where
there is a GPU, about 16x faster where there is not, and one draw call
whatever the count. It also has the smaller bundle and the plainer
model: the map is points and a few lines, not a graph to lay out, which
is what sigma is for.

This method ranks the two renderers. It does not check N8's absolute
budget, because every frame carries the read-back. N8 measures frame
intervals with normal drawing and nothing read back, on an idle machine.

Hover picking: a uniform grid of 0.01 map units over the points, built in
6-15 ms, answers a nearest-within-8-px query in under 0.1 ms at the p95
at 10k and at 50k.

**Found on the way: `./scripts/check.sh e2e` could not run on this
machine.** Every DevTools `Browser` in `scripts/e2e.py` failed with a
broken pipe. Chrome said why: "Remote debugging pipe file descriptors are
not open". `os.pipe()` gives close-on-exec descriptors, and in a fresh
process the first one is fd 3 itself, so `dup2(3, 3)` was a no-op that
left the flag set. Both ends are now copied above 10 first.

## The cloud (N2, 2026-10-29)

`/map`, public like `/reader` (Caddy's `@reader` matcher, the nav's
public list and `test_deployment_config.py`), through one proxy,
`app/api/map/[...path]`. The proxy forwards only the backend's three
`/map` routes, and `If-None-Match` both ways, so a revisit with nothing
new published is a 304. It relays the map as text, without parsing it.

- **`lib/newsMap.ts`** decodes the columns into typed arrays (positions as
  one `Float32Array`). **`lib/mapRenderer.ts`** draws them: one regl call
  for the points (round, soft-edged, sized by zoom), one for the selected
  article's lines, on demand and never on a loop. **`lib/spatialGrid.ts`**
  picks the point under the pointer, among the ones not dimmed.
- **`components/map/NewsMap.tsx`**: pan by drag, zoom by wheel (around the
  pointer) and by pinch, arrows and +/- and 0 from the keyboard, Escape
  to clear the selection, and zoom buttons. Clicking a section's or a
  topic's label flies to it. Labels are HTML, moved by style rather than
  re-rendered on every frame. A topic's label shows once its neighbours
  are 110 px apart, and entities (named by more than one article) once
  zoomed in 3x, at most 30 of them. Each group takes `--series-1..5`,
  read from CSS, so dark mode recolours the canvas too.
- **`components/map/MapView.tsx`**, which `/today` and `/for-you` reuse:
  filters for language, section and verdict that **dim** what they leave
  out rather than removing it, so the map keeps its shape. The selected
  article's panel shows its topics, its names (each shows its articles),
  and related articles with why each is related ("both name X", "the same
  claim: ..."). A list view with the same filters, 50 to a page, links
  each story to `/reader/<id>`. The filters and the selection are kept in
  the URL.

**Checked by `./scripts/check.sh e2e`**, which passed on 29 Oct after
the pipe fix: the map draws and counts its stories, the list lists them,
an unchanged map is a 304 through the proxy, the proxy forwards nothing
outside its three routes, and `/map` lays out within a 375 px screen.
**Looked at**, at 3,000 articles placed by the real layout with vectors
resampled from the real claims, in light and dark, whole and zoomed to
Science (the screenshots that found the crescents above): five sections,
one cloud per topic, and topic labels once zoomed.

Not done here, on purpose:

- **English only.** The reader is in Catalan, Spanish and English
  (`lib/readerText.ts`). The map's own strings are few, and putting them
  in that dictionary is a follow-up.
- **No entity lines on a large map.** An entity's articles are known only
  through each article's top five names. That is enough to highlight
  them, but not to draw every link.

## Search (N3, 2026-10-29)

`GET /map/search?q=&semantic=` (`backend/src/services/news_map/search.py`),
open like the rest of `/map`. It answers articles and names in one list,
each with why it matched. Three ways in, in this order:

1. **Names**, from every entity a published article names. The query
   and the names are folded (case, accents, punctuation, spaces): a
   whole-name, word-prefix or substring match scores 0.9-1.0, else
   character-trigram Jaccard at 0.35 or more. So "barca" finds "Barça"
   and "Ada Lovelase" finds "Ada Lovelace" (tests).
2. **Words**: every word of the query a prefix of a word in the title
   ("in the title"), else a topic's own name, an English keyword, or a
   Spanish stem that starts the query ("escuelas" finds Education:
   "about Education & Learning"). Both lexicons, as invariant 8 asks.
3. **Meaning**: the query embedded by `inference/` and compared with
   every published article's vector. The map index holds them in memory
   as one matrix of unit rows, so it is one product. Qdrant is not used:
   its collection holds every analysed article, published or not, and
   only the published may come back (a test with an unpublished article
   that is the nearest by construction). An article counts from a cosine
   of 0.45. That is reasoned, not fitted: two random hand-labelled
   claims average 0.34.

**Bounded**, because the third costs CPU in a service the pipeline
shares:

- At most 200 characters (422).
- Per visitor, 30 searches with meaning and 300 without per minute.
  Then a 429 with `Retry-After`.
- Cached for an hour by folded query, and keyed by the set of published
  articles, so a new article is searched for at once.
- A failed embedding is not cached, and the search still answers by
  name and word, saying `semantic: "unavailable"`.

"Per visitor" is the first address in `X-Forwarded-For`. Every request
arrives from the frontend's server, so the connection's address would
make every visitor one. Caddy sets that header from the connection, and
the map's proxy passes it on. On localhost, with no Caddy, a client could
set its own and escape the limit, which there limits nothing that
matters.

**On `/map`** (`components/map/MapSearch.tsx`): suggestions after 150 ms
of typing come from names and words only (`semantic=false`), so no
keystroke costs an embedding. Enter searches by meaning too. Arrows and
Enter move through the results. A story flies to it and opens its panel;
a name highlights its stories. The query is kept as `?q=`, and a link
with one runs it on arrival (an e2e check).

## Today (N4, 2026-10-29)

`/today`, public: the whole map with the day's stories at full colour
and the rest dimmed (`MapView`'s `emphasis`), then the day's stories by
section, each section with its count. The day is Madrid's, as the
backend dates every article (N1, "Which day"; the summer and winter
boundary tests are `test_days.py`'s). The browser asks
`Intl.DateTimeFormat` for Madrid's date, so a reader in New York at
20:00 still gets Madrid's day.

- **A day with nothing published** shows the latest earlier day that has
  stories, and says so ("Nothing was published on ... Showing ..."). It
  never shows an empty page. With no earlier day, it shows the latest
  day of all.
- **Earlier and later** go to the previous and next days *with stories*,
  not calendar days, so neither button leads to an empty page. The day
  is kept as `?day=`.
- **The cards are built from the map's own fields** (title, outlet,
  verdict, a link to `/reader/<id>`), not the reader's `ReaderCard`,
  which the goal named. That card needs the excerpt and the per-claim
  tally, which the map does not carry. They would cost a second request
  per day to `/reader/articles`, which has no day filter.

Checked by e2e: a day lists its stories by section; an empty day (5 Oct)
falls back to the latest day before it and says so; the sections'
counts add up to the day's total. `lib/today.ts` holds the logic. There
is no frontend test runner, so the e2e checks are its tests.

## Accounts (N5, 2026-10-29)

`backend/src/services/accounts/` (`store.py`, `service.py`) and
`src/api/account_routes.py`. `/account` on the frontend, through
`app/api/account/[...path]`, which forwards seven routes with one method
each, and only the session cookie. Open on the backend like `/reader`: a
reader has no key, so the session is the capability.

**Where.** One SQLite file, `settings.USERS_DB_PATH` (`data/users.db`,
on the backend's volume and in its snapshots). Standard library, WAL,
foreign keys on, numbered migrations. Not the lake, and not Neo4j:
`POST /graph/sync` rebuilds the graph from the lake, so a reader's rows
there would be wiped or would make sync protect them. A test reads the
accounts code's imports and fails on anything that reaches the lake, the
graph, the journal or `/metrics`.

**What is kept**: the username (lower case, unique), an email only if
given, an argon2id hash of the password, and per session the sha256 of
its token, its CSRF token, when it began and when it was last used. N6
adds what a reader follows. Export (`GET /account/export`, a JSON file)
returns all of it but the secrets. Delete (`POST /account/delete`, with
the password) removes every row of every table that names the user.
Both read the tables from the schema, so a table a later migration adds
is covered without being listed.

### Threat model

| Threat | What stops it |
|---|---|
| The database is copied | Passwords as argon2id (64 MiB, 3 passes); session tokens as sha256, so a copy opens no session; no email unless given |
| A password guessed online | 5 failures in 15 minutes per username **and** per client, then a 429 with `Retry-After`. 10 characters minimum |
| Whether a username exists, read from the timing | An unknown name is checked against a dummy hash: the same argon2 work and the same message as a wrong password (a test counts the hashes) |
| Hashing as a denial of service (64 MiB each) | At most `ACCOUNT_HASH_CONCURRENCY` (2) at once; registrations limited to 5 an hour per client |
| A forged state change from another site | Signed in: the session's CSRF token in `X-CSRF-Token`, compared in constant time. Signing in or registering: `X-Requested-With` must be set, which a cross-site form cannot do, and the backend allows no CORS. The cookie is `SameSite=Lax` besides |
| The session cookie stolen by a script | `HttpOnly`: page scripts cannot read it (checked in Chrome) |
| The cookie sent in clear | `Secure`, unless `ACCOUNT_COOKIE_SECURE` is turned off for plain-HTTP development |
| A session left open | Ends after 30 idle days, at sign-out, and at a password change (every other session) |
| A shared cache keeping someone's answer | `Cache-Control: no-store` on every `/account` answer, errors included (a route class: an error raised in a dependency is a new response) |
| A password in a log | Never logged; a test runs the flow and searches the logs and the database file for it; the real flow's backend log had it 0 times |
| One visitor's limit spent by another | "Per client" is the first `X-Forwarded-For` address, which Caddy sets from the connection |

**Not covered, on purpose:**

- No email confirmation or password reset by mail: no free mail service
  is configured, and the page says so. A forgotten password is a new
  account.
- No account lockout beyond the rate limit: a lock would let a stranger
  shut anyone out.
- The limits are in memory and per process. A restart forgets them,
  which gives an attacker at most one more window.

**Checked in a real browser on 29 Oct**: the worktree's backend with a
scratch database, the built frontend in front of it, and Chrome. Register
answered 201. The cookie arrived as `in_session` with `HttpOnly`,
`Secure` and `SameSite=Lax`, and `document.cookie` did not show it. The
reader was still signed in after a reload. Sign-out without the token
was 403 and with it 204, then `/me` was 401. The proxy answered 404 to
`/api/account/users`. Chrome kept the `Secure` cookie over
`http://127.0.0.1`.

**On the dependency**: `argon2-cffi` 25.1.0 (June 2025). It brings cffi
and pycparser, whose newest release (3.12) was a week old. `[tool.uv]`
constrains pycparser to 3.0 (January 2026).

## Interests and a reader's own connections (N6, 2026-10-29)

`backend/src/services/accounts/reader_data.py`, migration 2 of the
accounts' store: `interests`, `saved` and `connections`. All of it lives
in `users.db` and nowhere else.

- **Follow** a section, a topic or a name: from the article panel on the
  map (each topic and name is a toggle), or from the chooser on
  `/for-you`. What is followed must exist when it is added: a group or
  topic from `topics.py`, a name some published story mentions (refused
  otherwise, a test). The chooser's set replaces the whole list at once
  (`interests/set`). Whatever no longer exists is skipped, so a choice
  made last week still imports.
- **Signed out**, interests are kept in `localStorage`, every access in
  `try/catch`, so a private window or blocked storage only means they
  last one visit. After signing in, `/account` offers them once: keep
  them in the account (merged), or let them go. Either way the browser's
  copy is cleared.
- **Save** a story (published at the time; kept even if later withdrawn:
  it is the reader's) and **connect** one story to another, or to a
  name, with a note of up to 280 characters. A connection is drawn
  **dashed** on that reader's map only (a second regl line command whose
  fragment shader skips by screen distance, so the dashes stay even at
  every zoom), listed on `/account` and in the panel, and removable.
  Limits: 200 interests, 1,000 saved, 500 connections.
- **Never shared**: a test connects two stories with nothing in common
  and checks that neither the map's related articles nor another
  reader's list shows it. Export and delete cover the three tables
  without naming them, because they read every table with a `user_id`
  from the schema (N5).
- Ordered by `rowid`, not `created_at`: chosen in the same second, two
  interests came back sorted by kind instead of in the order chosen.

## For you (N7, 2026-10-29)

`POST /map/for-you` (`backend/src/services/news_map/for_you.py`, weights
in `backend/src/config/for_you.py`): the published stories ranked for
the profile it is sent. **It stores nothing.** A signed-in reader's page
sends what their account keeps; a signed-out reader's sends what their
browser keeps. Limited to 60 a minute per visitor.

**Since 2026-12-01 the first three parts are walks over the news**
("For you walks the news", at the end). The table is what each part
matches directly, which is all they did until then and is still where
each walk starts. The weights, freshness, variety and "not interested"
are as below.

Each story's score is four parts in [0, 1], weighted. The weights sum to
1 (a test), so the parts shown add up to the score (a test):

| Part | Weight | Value |
|---|---:|---|
| topic | 0.35 | its confidence in a followed topic, full at 0.5; 0.5 for a followed section |
| entity | 0.25 | 2 / (stories naming it) per followed name, as `/graph/related` counts one; capped at 1 |
| nearness | 0.20 | bge-m3 cosine to the mean of the saved stories, from 0.35 (two random claims average 0.34) to full at 0.80 |
| freshness | 0.20 | halves every 3 days, by Madrid's day |

**Reasoned, not fitted**: there is no labelled set of what readers
wanted. Each card says why it is there ("you follow Climate Action",
"close to stories you saved") and shows its parts as a bar and a sum.

- **Variety.** In the first ten, at most 7 from a topic the reader
  follows and 3 from any other. Of two stories from one outlet within an
  hour, only the better one is kept. What the caps hold back comes right
  after the first ten.
  - *The goal contradicted itself here*: "at most 3 of the first 10 from
    one topic" and "a Climate follower's top 10 is mostly Climate"
    cannot both hold for someone who follows only Climate. The split
    cap is the resolution: mostly what you follow, but not only. Tests
    hold both halves.
- **Not interested** hides the story and multiplies, for this reader
  alone, the weight of the part that counted most for it by 0.8, never
  below 0.25. The weights are then renormalised, so they still sum to 1.
  Signed in, this is kept in the account (migration 3: `hidden`,
  `feed_factors`, covered by export and delete); signed out, in the
  browser.
- A saved or hidden story is never offered (a test).
- **Cold start**: a reader who follows nothing gets the newest stories,
  and the answer says `coldStart`. The page asks for at least three
  interests first.

Checked by e2e: a first visit shows the chooser, and a signed-out reader
whose interests are in `localStorage` gets ranked stories with their
reasons.

## The rendering budget (N8, 2026-10-29)

`scripts/bench_news_map.py`. For each of 2k, 10k and 50k stories it
builds a synthetic map with the real layout (`scripts/news_map_fixture.py`,
deterministic, titles as long as real ones), serves it from the e2e stub
backend to the built frontend, and opens `/map` in headless Chrome on the
Intel GPU. It measures what a reader meets:

- first paint, cold and warm: navigation to the first frame with stories,
  from the `news-map:first-frame` mark the map sets;
- the bytes over the wire (Resource Timing);
- `requestAnimationFrame` intervals while the map is zoomed and moved
  every frame for 4 s, with normal drawing and nothing read back;
- each hover's pick, which the map records when the page sets
  `window.__newsMapPerf`.

It writes the numbers with the load average to
`experiments/news-map/rendering-<date>.json`, and exits 1 when 2k or 10k
is over budget.

**Not in `check.sh e2e`, as the goal said it would be.** A wall-clock
budget in a check fails on any loaded or GPU-less machine: N1's own
timing test did exactly that on 29 Oct, and was fixed by finding the
slack (gzip) rather than by loosening it. e2e keeps the functional
checks.

**The frame budget is dropped frames, not a p95 of 16.7 ms.**
`requestAnimationFrame` fires every 16.67 ms with some jitter (16.8 at
the p95 with nothing dropped), and a dropped frame shows as 33 ms. So:
no interval over 25 ms at 10k, and under 5% at 50k (30 fps or better).

### Measured on 29 Oct, under load

The model benchmark was running (load average 14-16 on 14 threads):

| | 2k | 10k | 50k |
|---|---:|---:|---:|
| First paint, warm | 707 ms | **373 ms** | 499 ms |
| First paint, cold | 1,723 ms | 1,192 ms | 1,435 ms |
| Over the wire | 74 KB | **354 KB** | 1.77 MB |
| Frame interval, median / p95 | 16.7 / 33.3 ms | 16.7 / 16.8 ms | 16.7 / 16.7 ms |
| Frames dropped | 7.2% | 3.9% | 0.8% |
| Hover pick, p95 | 0.1 ms | 0.1 ms | 0.1 ms |

- **The payload was the one real fault, now fixed.** The first run sent
  10k stories as 2.09 MB: Node's `fetch` in the proxy undoes the
  backend's gzip, and Next.js does not compress a route handler's
  answer. The proxy now gzips (level 4) when the browser accepts it: 354
  KB, 6x smaller.
- **First paint and picking are far inside budget**, at every size.
- **Frames: not settled.** The drops fall as the map grows (7.2% at 2k,
  0.8% at 50k), which is the machine, not the drawing: the GPU draws 50k
  points as fast as 2k (N2's spike). The budget needs a run on an idle
  machine, after the benchmark.

### Techniques, kept or not

| Technique | Status |
|---|---|
| Positions as typed arrays | kept: decoded once into one `Float32Array` |
| One draw call for every point | kept (N2: no cost above the read-back floor at 50k) |
| A uniform grid for picking | kept: 0.1 ms p95 at 50k |
| Labels by level of detail | kept: topics once 110 px apart, at most 30 names past 3x |
| Lines only for the selection | kept |
| Gzip at level 4, ETag and 304 | kept; the proxy's gzip was this goal's finding |
| Decoding in a Web Worker | **not adopted**: warm first paint is 373 ms at 10k and 499 ms at 50k, parse included, so there is nothing to win yet |
| Loading by day, today first | **not adopted**, for the same reason: 1.77 MB at 50k arrives inside budget |

## The universe: the map as its own 3D app (2026-10-29)

Named **Inspiring News Universe** since 2026-11-20 (the author); "The News
Universe" before.

**On the site since 2026-12-10, built and checked, not yet installed there:**
built static and kept as files by a WordPress plugin, its data exported from
the backend's answers, search and For you answered in the browser
(`universe/src/scripts/offline.ts`, the backend's own code ported and held to
its answers), updated after each publication by a free GitHub run or by
`update_app.sh` (step 7, the published flow's last). Accounts are not in it. `docs/decisions/
deployment.md`, "The universe on the site"; `wordpress/README.md`.

Asked for by the author after seeing `/map`: keep the distribution, but
make it feel like a metaverse. That means 3D, in motion, and a separate
app with an interface of its own; they suggested Astro. Built as
`universe/`, beside `frontend/`.

- **Astro 7 for the shell, three.js for the space.** Astro builds a
  static site: one page, its interface and one script. Astro does not
  make anything look futuristic. The 3D does: glow (bloom), depth,
  motion, and glass panels over deep space. Astro 7.3.8 (8 Oct; 7.x since
  June) and three.js 0.186.1, both MIT, pinned.
- **The same distribution, in depth.** x and y are the map's, exactly:
  layout 2 adds `z` and moves nothing. Two seeds had followed the layout
  version, the projection's basis and the offset of a story with no
  vector. Both are fixed now (tests). `z` is a third direction of the
  story's meaning, at right angles to the two that give x and y,
  squashed like them into ±0.12. A topic is a 3D cloud, the disc a
  galaxy, and depth still depends on the story alone.
- **Motion.**
  - Always: the galaxy turns slowly (it stops while you steer it and
    resumes 8 s after), and stars twinkle and drift, each with a phase
    taken from its id.
  - When something changes (a section, Today, For you, a name): every
    star eases towards its new brightness and height. In focus it rises
    and glows, more the fewer they are (Today's 180 among 5,000 were
    faint at the universe's brightness). The rest sink and fade.
  - Between places: the camera flies, and a story's connections are
    arcs with light flowing along them.
  - All of it stops for a reader whose system asks for reduced motion,
    or who presses M.
- **Everything is drawn in one call**: the stars are a single `Points`
  with its own shader (additive, soft core and halo) and bloom over it.
  Picking is three.js's raycaster at most every other frame. Labels are
  HTML placed each frame: sections always; topics once the camera is
  near, and only those of the section in focus.
- **The interface**, glass panels over the scene:
  - The top bar: search (names and words as you type, meaning on
    Enter), Universe / Today / For you, and the account.
  - The section legend, with each section's count, the whole view,
    motion on or off, and a list.
  - The story panel: section, verdict, topics to follow, names,
    connected stories.
  - A status line, and keys (`/` to search, H the whole view, M motion,
    L the list, Esc to close).
  - The list is the way in for a screen reader, as on `/map`. On a
    phone the camera moves back until the galaxy fits, and the legend
    becomes a row of chips.
- **The same backend.** It reads `/map/*` and `/account/*` from its own
  origin, under `/api/`. `scripts/preview_universe.py` serves the
  build that way, with the e2e stub behind it. Not `astro dev`: with no
  terminal, Astro 7 started it as a background daemon a script could not
  hold. In production Caddy will do the same: serve `universe/dist`,
  and send `/api/map` and `/api/account` to the backend.
  - *Done 2026-11-26*: that Caddy site - the universe built into the
    proxy's image (`docker/caddy.Dockerfile`), its own block of the
    Caddyfile, held by `backend/tests/test_deployment_config.py` and run in
    front of the dev stack's backend (`docs/decisions/deployment.md`, "The
    first deploy"). `./scripts/check.sh universe` (part of `all`, and a CI
    job since 2026-12-01, on Node 22: Astro 7 refuses 20) typechecks it,
    and it was looked at in screenshots on the Intel GPU: the whole
    galaxy, a flight to Science, a selected story, Today, and a phone.
  - *Done 2026-12-01*: the newsroom's menu links to it through
    `/universe`, a route that redirects to `UNIVERSE_ADDRESS` as it is
    when clicked (the pages are prerendered, so an address in the link
    would be the build's), and `./scripts/check.sh universe-e2e` checks
    the built site in headless Chrome with software WebGL
    (`scripts/e2e_universe.py`). Not in CI: that WebGL has not been tried
    on its runner.
  - *Fixed 2026-12-01: "Its checks" went nowhere.* A story's link is
    `/reader/<id>` on the universe's own site (`READER_BASE` in `ui.ts` is
    empty unless `PUBLIC_READER_BASE` is set at build time, and nothing
    sets it), which serves no reader: a 404 in production and in the
    preview. Caddy now sends `/reader/*` on to the newsroom's domain, or
    says it has none; `preview_universe.py` sends it to `NEWSROOM_URL`
    (port 3000). Tried in Caddy 2.10.2 both ways, the query string kept.
    In a Caddyfile that redirect needs its own matcher: `redir` runs
    before `respond` whatever order they are written in.

### Interconnections, and the last week (2026-10-29)

Asked for by the author: show the interconnections now, with simple
synthetic names (places, companies, people, brands); and "last week"
instead of "today", since the newsroom will publish 30-60 stories a day.

- **The synthetic names** (`scripts/news_map_fixture.py`): real cities
  and countries, and *fictional* companies, people and brands. The
  preview must not put a real person or company in a story nobody wrote.
  Each story names one to four, a place most often. Within a kind the
  popularity is Zipf, so there are hubs, as real news has: at 2,000
  stories Barcelona was in 301, Solaris Grid in 261. Stories arrive about
  45 a day, back from today.
- **The network** (`universe/`, built from the map's own payload, with
  nothing new from the backend): every name in two stories or more, at
  most 300, is a diamond in its kind's colour (places cyan, companies
  violet, people lavender, brands lime, none of them a section's colour),
  with a thread down to each story that names it.
  - **Over the topic it is about.** A name floats above its main topic's
    cluster (the topic of most of its stories), pulled towards its second
    topic as far as that one's share allows, with a height that grows
    with its stories and a small scatter fixed by its key, so names of one
    topic do not sit on each other. A name no topic has a fifth of floats
    over the centre, higher: it connects everywhere. Two layouts came
    first. Each name at the mean of its stories piled every broad name at
    the centre, labels on labels. Then a crown of rings round the rim,
    one per kind, which the author found said nothing about what a name
    is related to.
  - **In the synthetic data, names have home topics**: places several,
    a company or a person one or two, a brand one. A story names someone
    from its own topic 80% of the time and anyone otherwise, so names
    cluster round what they are about, with the exceptions real news
    has. At 3,000 stories, Nadia Rahman's were 93% Community & Social
    Impact and Barcelona's 49% Sustainability.
  - **The light divided.** Thousands of threads added together summed to
    a white ball with bloom over it. Threads are blended, not added, and
    each one's light is shared across its name's stories. With a name in
    focus, its threads are brightest where they reach a story and fade
    towards the name: added at full light, 543 threads burned the name
    white.
  - Hover a name for its card. Click it, or its label (the 14 biggest are
    labelled), to fly to it, light its threads, raise its stories, and
    list the newest 40 in the panel.
  - Each kind toggles in the legend, and the whole network switches off
    ("Connections").
- **Last week**: the seven days to today, Madrid's. When there is nothing
  in them, it shows the seven days to the newest story, and the status
  line says which. At 30-60 a day, that is 200-400 stories, enough to
  read as a picture; one day was not. The newsroom's `/today` on the
  frontend is unchanged.
- **The preview answers links and search itself** from the synthetic map
  (`scripts/preview_universe.py`, `Local`), as the backend would. The stub
  knew one story's links and one canned search.

### A sunlit island, not a galaxy (2026-10-29)

The author liked the interface but not the lights, and wanted it closer
to health, environment and good news, keeping the metaverse. So:

- **Daylight.** A soft sky, the page's own gradient behind a transparent
  canvas, and a light haze for fog. No bloom, no stars. A few round
  motes of pollen drift up.
- **A floating island** under the galaxy: a pale platform with a soft
  edge, each section a faintly tinted region, and a polar floor grid.
  That grid is what keeps it a metaverse.
- **Stories are soft shaded spheres**, lit from the upper left like seeds
  or berries in the sun, blended rather than added. The palette comes
  from nature and good news: Society coral, Science sky, Environment
  leaf, Culture sunflower, Health mint. Stories in focus grow larger and
  a touch warmer, not brighter; they breathe gently instead of
  twinkling.
- **Names** are solid diamonds with a white edge, in deeper colours that
  read on the light island. Their threads are quieter, like vines.
- **Light glass panels** with dark text and a green accent.
- **Two bugs found in the screenshots.** The section tints were mirrored
  (Society's lay under Environment): laid flat, a circle's angle already
  agrees with the map's. And every custom shader wrote three.js's linear
  colours as they were, so the sky blue came out navy. Each now ends in
  `colorspace_fragment`.

## Reading from the graph (2026-11-17)

Asked for by the author: the universe showing the 187 posts of the
WordPress import (`inspiringnews-buenasnoticias.WordPress.2026-11-03.xml`,
`source_id = wordpress:inspiringnews.ai`), read from the **positive**
graph, with their entities and no fact-check. The Devastating graph is not
read yet. The lake's map can never show them: an import is stored in the
lake but never publishable, and `MapIndex` sits on what the reader
publishes.

- **A setting, not a second app.** `MAP_SOURCE=graph` swaps `MapIndex` for
  `GraphMapIndex` (`backend/src/services/news_map/graph_source.py`), which
  reads `NEO4J_URI`'s articles of `MAP_GRAPH_SOURCE_ID` (the import by
  default) in one Cypher read. Everything after the read is the lake
  map's: `place`, `ranked_entities`, the payloads, links, search and For
  you. `MAP_SOURCE=lake` (the default until 23 Nov) is the map as it was,
  the Positive edition's articles only since 3 Dec (`editions.md`, "The
  public reader").
- **What the graph does not hold is left out, not made up.**
  - The graph keeps no embedding, so every story sits at its topic's
    anchor with the offset its id gives (`approx: "no_vector"`), and
    search answers by name and word only.
  - No verdict: the import was not checked, and the universe says "not
    checked". (Since 23 Nov a checked article shows the verdict the graph
    recorded: "The whole graph", below.)
  - No evidence pages, because a claim node is shared by every article with
    the same sentence, so its CHECKED_AGAINST pages may be another
    article's.
  - Names are ranked by the title, then by mentions in the article's claims
    (its sentences), since the graph keeps no body.
- **Read every 30 s at most**, outside the index's lock, so a request
  during a read gets the last one. If Neo4j is down before the first read,
  every `/map/*` route answers 503 naming `MAP_SOURCE=graph` (an empty map
  would read as "nothing was imported"). After that, the last read is
  served.
- **More names, and the WordPress labels (17 Nov, later the same day).**
  Asked for by the author: "watch more entities", and "use our labels but
  also take into consideration the ones provided by WordPress".
  - Every name of a story leaves the server, up to 40, not the lake map's
    five (`MapIndex.top_entities`). The universe then draws every name two
    stories share, or every name at all ("Names in: any"), up to 2,000. It
    labels 14 or 60 ("Labels: few / many"). Events are a kind of their own,
    and "Companies" now reads "Organisations", since most are institutions
    (ONU, NASA, OMS).
  - `MAP_GRAPH_LABELS` points at the research notebook's
    `wordpress-labels.json` (`research/wordpress-import/` in the main
    worktree). It holds each post's WordPress section, categories and tags,
    and the topics of ours they point to through the notebook's explicit
    mapping. Our classifier's topics still decide where a story goes. The
    20 stories it gave no topic go to their closest WordPress topic
    (`approx: "wordpress_topic"`) instead of the rim. Every story's panel
    shows its WordPress labels beside ours.
- **What it looks like, measured on the real graph on 17 Nov:**
  - 187 stories, every one placed: 167 by our topics and 20 by WordPress.
    Environment has 62, Health 43, Culture 31, Society 29 and Science 22.
  - 198 names that two stories or more share, and 2,062 in all, led by
    España (39), Barcelona (35) and Estados Unidos (29).
  - "Inspiring News" and "Fuentes" are among them, as the graph has them.
    "Fuentes" was the heading of a post's list of sources, read as a
    person's surname; since 20 Nov that list is no longer the post's text
    ("Photos, and names without the sources", below).
  - Connected stories are mostly joined by shared topics, because a post
    carries anywhere from 0 to all 23 topics and the shared names are
    mostly places.

Run it:

```bash
cd backend && MAP_SOURCE=graph \
  MAP_GRAPH_LABELS=../../inspiring-news/research/wordpress-import/data/wordpress-labels.json \
  MAP_IMAGES_DIR=../../inspiring-news/backend/data/imports/inspiringnews-buenasnoticias.WordPress.2026-11-03/images \
  uv run uvicorn src.main:app --port 8010
python scripts/preview_universe.py --backend http://127.0.0.1:8010   # http://127.0.0.1:4321/
```

## Photos, and names without the sources (2026-11-20)

Asked for by the author, four things at once: the name (Inspiring News
Universe), names that are the story's and not its sources' ("Fuentes"),
the dump keeping its photos, and the photos in the universe, "to be more
easy to imagine everything and give more context. The photography is so
important in the news and articles."

- **The import (main worktree, `services/imports/`; its
  `docs/decisions/storage.md`, "Imports").** A post's closing list of
  sources is cut from its text before anything reads it and kept beside it
  (`source_list`); its photos are kept (`images`), and the featured one is
  the graph's `Article.image_url` / `image_alt`. An unverified import keeps
  its names in spite of the rule of 17 Nov, which would have left the
  graph's posts with none. `scripts/wordpress_images.py` downloads every
  photo in three sizes (full, 768 px, 150 px) with a `manifest.json`. The
  187 posts were imported again on 20 Nov.
- **Served by the map, or linked.** With `MAP_IMAGES_DIR`, the backend
  serves the downloaded files (`GET /map/images/{name}`, open like the
  map, only a name the manifest lists and the folder holds, cached a week).
  Without it, a story shows the photo the graph links to, on the site. The
  columns carry each story's photo (`img`, the 768 px one) and its
  thumbnail (`thumb`); a story's links carry every photo of the post, its
  alt and caption (`photos`), and each related story's thumbnail.
- **Only the graph's stories.** The lake map's stories are other outlets'
  articles: their photos are theirs, and showing them on a public page is
  a decision nobody has taken. `MapArticle.image` stays None there.
- **But the graph holds other outlets' photos too** (found 25 Nov). Since
  20 Nov every analysed article carries its page's lead photo
  (`extracted.lead_image`, the graph's `Article.image_url`), and since 23
  Nov the graph map reads every analysis, not only the import. So an
  outlet's story analysed after 20 Nov shows the outlet's photo, loaded
  in the reader's browser straight from the outlet's site: on 25 Nov, 4 of
  the map's 203 stories, all Upworthy's (analysed 24 Nov). The 11 other
  outlets' stories were analysed before 20 Nov and have none. **Kept, by
  the author's decision on 25 Nov**: a story shows its outlet's photo,
  hosted where the outlet put it and never copied here, as it shows the
  outlet's name and links to its page. The lake map still shows none.
- **In the universe:**
  - The selected story's photo floats over it, larger, with a stem down
    to its seed; its connected stories' thumbnails over theirs. Near the
    island (camera under 12 units from what it looks at) the 18 stories in
    view nearest the camera show theirs as round bubbles, and a focus of 24
    stories or fewer (a name's, For you) shows every one. They follow the
    focus: a sunk story shows none. "Photos on/off" in the legend, or P.
  - The panel opens on the photo, edge to edge, with its caption; the
    post's other photos below it; any of them opens large (the original).
  - The hover card, the connected list, a name's stories, For you and the
    list all show each story's thumbnail.
  - A map with no photo at all (the lake's, the synthetic preview) hides the
    switch and shows the interface as it was.

`tests/services/news_map/test_graph_source.py` covers the read, the
placing, the ranking, the refresh, Neo4j down, the 503, every name sent,
and the WordPress labels (closest topic, links, a missing file), against
`RecordingGraphClient`.

## The whole graph, by default (2026-11-23)

Asked for by the author: "I don't want to use synthetic stories, I just
want to use the full data based on the one provided by the knowledge
graph". The universe a person opened with `python
scripts/preview_universe.py` was the e2e stub's 5,000 made-up stories
("Outlet 0", "Outlet 1"...), and a graph map needed a second backend
started by hand with three settings.

- **The graph is the default** (`MAP_SOURCE=graph`), and
  `MAP_GRAPH_SOURCE_ID` empty, its new default, reads **every** article of
  the positive graph: 200 nodes that day, 199 stories - the import's 187
  posts and 12 the pipeline analysed (The Guardian, WHO, Gavi, El Mundo,
  Positive News, an Inspiring News post checked on 17 Nov...); Gavi's two
  nodes, one URL with a `utm_` query, are one story, the later analysis
  kept. Their `source_id` is null,
  `web` or a configured source's, so no one value named them all: the read
  is `WHERE $source IS NULL OR a.source_id = $source`. The import's id
  still narrows it to the import. `MAP_SOURCE=lake` is the published map.
- **A checked article shows its verdict as the graph recorded it**
  (`Article.overall_verdict`, worst claim wins), only one of Verdict's five
  labels, since it becomes a CSS class in the universe; anything else, and
  every import post, is "not checked". The universe gained a colour for
  FALSE and MISLEADING, which the published map never showed. Of the 12,
  6 are FALSE, 4 UNVERIFIED, 1 TRUE and 1 not checked (measured on the
  stack that day), from a 3B verifier that answers FALSE to true claims
  (CLAUDE.md): a reader sees what the pipeline concluded, not a checked
  fact.
- **Photos and labels stay the import's.** The other 12 have no photo in
  the graph and no WordPress labels, so they show none: other outlets'
  photos are still a decision nobody has taken.
- **The Docker backend serves it.** `backend/.env` names the labels and the
  photos relative to `backend/`; compose mounts the research labels and the
  photos' folder read-only and points the settings at them
  (`/app/research/wordpress-import/`, `/app/data/map-images`), not all of
  `data/imports/`, which `POST /imports/wordpress` writes. A missing file or
  folder is no labels or no downloaded photos, never an error.
- **The preview reads a backend, never made-up stories by default.**
  `scripts/preview_universe.py` passes the map to `http://127.0.0.1:8000`
  (the stack's backend) unless told `--backend`, and stops with what to
  start when nothing answers. `--synthetic` is the stub, for the map's
  performance only.

## A click stays in the universe; the article goes to the web (2026-11-23)

Asked for by the author: "every time I click on something I would like to
get clicked that concept inside the universe of Inspiring News. If you
click to the article link it should be linked with the actual web in
order to be consistent."

- **Every concept is a way into the universe** (`universe/src/scripts/ui.ts`,
  `showStories`): a name, a topic, the story's section, its source, its
  verdict and each WordPress category or tag, in the story's panel or in
  the search. A click lights that concept's stories, dims the rest, moves
  the camera to them (the topic's or the section's anchor, a name's
  diamond, else where its stories are, the whole view when they are spread
  across it) and lists them in the panel, newest first. Before, only a name
  did, without a list; a topic chip only followed the topic, and the rest
  was text.
- **Following a topic for For you** moved to the small "+" beside its chip.
- **The article link is the article on the web**, where its outlet published
  it, in a new tab: "Read it on inspiringnews.ai ↗", "...theguardian.com".
  `links.url` (`index.web_address`: http(s) only, `utm_` parameters
  dropped; two of the graph's came from a Substack newsletter). The
  newsroom's `/reader/{id}` stays beside it as "Its checks" only when the
  map is the lake's (`links.readerPage`): the graph's stories are mostly
  not published, and that page would answer 404.
- **The list's titles open the story in the universe**, not the reader page.
- **The WordPress labels travel with the map** when the graph is read with
  them: `labels` (each category and tag, `n` and `k`) and each story's as
  indices in `articles.wp`, so a label's stories are found in the browser
  like a name's. 177 that day, 8 categories and 169 tags, on the 187 posts.
- **Checked in headless Chrome against the running stack:** the Guardian's
  source showed its 1 story, the topic Mental Health 57, the category
  Sociedad 52, the section Health 46, "not checked" 188; the links went to
  theguardian.com and inspiringnews.ai, `target="_blank"`, `rel="noopener
  noreferrer"`.

## Photos that wait for the reader (2026-11-23)

Asked for by the author: the page was slow to load "because of the
photos"; their use should be optimised, and showing them or not should
put "the interaction with the web" first.

- **What was measured** (headless Chrome, no cache, against the stack):
  the map's document is 210 KB and arrives in 0.4 s; the photos were the
  site's PNGs, the 768 px one 212 KB at the median and up to 702 KB, the
  thumbnail 20 KB. Eight thumbnails (230 KB) were asked for at 1.1 s, while
  the universe was still being drawn, and new ones kept coming as the
  island turned (76 in four minutes). The hover card asked for the 768 px
  photo of every story the pointer crossed. And each photo request called
  the map's refresh, so every one asked for while it read the graph (every
  30 s) waited for Neo4j.
- **Light copies.** `scripts/optimize_map_photos.py` makes WebP copies in
  the four sizes the universe shows: 150 px (3.9 KB at the median; photos
  in space, lists), 480 (17 KB; the hover card and the selected photo in
  space, and what the document's `img` column now carries), 768 (35 KB; the
  panel, by `srcset` where the screen needs it) and at most 1600 (94 KB; the
  photo opened large). `served_photo` prefers them and falls back to the
  PNGs, so a folder without them works as before.
- **The interaction first.** The photos around (`near`) wait until the
  universe is drawn and the browser idle (`whenIdle`: 0.4 s, then
  `requestIdleCallback`, at most 1.5 s more), and none is added while the
  reader drags, zooms or the camera flies (`UniverseScene.busy`, 350 ms of
  glide included); those already up stay. The photo of the story a reader
  clicked, and of its connected ones, come at once, the selected one with
  `fetchpriority="high"`, the rest `low`. The hover card shows the 480 px
  copy, and no photo at all with the photos off.
- **Off when it would cost.** The switch is remembered in this browser
  (`inspiring-news:photos`), and on a connection that asks to save data or is
  slow (`navigator.connection`: `saveData`, 2g or 3g) the photos start off.
- **The server.** A photo is looked up in the last read's manifest, never
  waiting for a new read of the graph; and a WebP is served as
  `image/webp`: the backend image's Python has no type for it, and the
  site's own ten WebP files went out as `text/plain`.
- **After** (the same measure): the universe drawn at 1.8 s; the first
  photo asked for at 3.6 s; 10 thumbnails, 45 KB, in the first 20 s; a
  pointer sweep over four stories 95 KB, where the 768 px PNGs were about
  850 KB.

## For you walks the news (2026-12-01)

Asked for by the author: For you's recommendations "like a page-rank
algorithm based on news", in the app, "the real important part".

**What it replaced, and a fault found on the way.** Every part was a direct
match, so a story one step away counted for nothing. And **saving a story
changed nothing**: "near what you saved" compares embeddings, the map has
read the graph since 23 Nov, and the graph holds none
(`article_from_graph` sets `vector=None`), so that fifth of the score was
always 0.

**The walk** (`backend/src/services/news_map/walk.py`). A PageRank that
starts again from the reader's own stories. From a story it picks one of
its connections, then one of the stories that share it. 15% of the time it
goes back to one of the reader's own (`WALK_RESTART`). A story's value is
how often the walk is on it.

- **Connections have the strengths of the map's own links** (a claim 3, an
  evidence page 1.5, a name 2, a topic 0.3 times its confidence), and each
  is **divided among the stories that share it**. On 1 Dec, 125 of the 214
  stories carried Sustainability, so sharing it says little.
- **One walk per part**: from the stories on a followed topic or section,
  from those naming a followed name, and from the saved ones. A hidden
  story starts none. A story's value is divided by the same walk started
  anywhere (`WALK_DIVIDED`), then by the best among the stories on offer,
  so a part is still in [0, 1]. Walks add up as their starts do (a test),
  so the weighted sum is one PageRank, and the parts shown still add up to
  the score. The part names are unchanged, and so are the accounts'
  "not interested" factors.
- **Where the map has embeddings** (`MAP_SOURCE=lake`), "near what you
  saved" is the average of the walk and the meaning.
- **Why a story is there.** Direct matches read as before. Then what it
  shares with a saved story ("names Estación Espacial Internacional, like
  a story you saved"). A story reached with neither says through what
  ("linked to stories you saved through Agencia Espacial Europea"). **A tie
  goes to the name the story mentions most.** The first version took
  them from a set, whose order changes with every process: after the
  backend was rebuilt the same story gave another reason. Tests now run
  it under four hash seeds, and the experiment's result is the same, byte
  for byte.
- **A topic with confidence 0 is no longer a reason.** Those come from
  the site's own labels and only place a story. They gave it "you follow
  Climate" while adding nothing to its score.
- **Cost**, on synthetic maps with five topics, seven names and 30 saved
  stories: 2 ms at 214 stories, 16 ms at 2,000 and 102 ms at 10,000. The
  first request after the map changes also builds the walk (0.35 s at
  10,000).

**Measured by a rule written before the run**
(`experiments/for_you/rule.md`; `experiments for-you`; run
`20261201T152841Z`, 214 stories):

| Test | For you until 1 Dec | Direct connections, one step | The walk | The walk minus For you until 1 Dec |
|---|---|---|---|---|
| A: one saved post, the posts editors tagged alike (nDCG@10, 42 queries) | 0.200 [0.138, 0.267] | 0.252 [0.185, 0.323] | 0.336 [0.246, 0.432] | **+0.136 [0.019, 0.261]** |
| B: one followed topic, its section of the site (precision@10, 23 readers) | 0.504 [0.417, 0.591] | not run | 0.435 [0.370, 0.500] | **−0.070 [−0.143, 0.000]** |

- **Saved stories: better**, also than one step of direct connections
  (+0.084 [0.001, 0.175], an interval that barely leaves out 0).
- **Followed topics: worse, as far as this test can tell.** 11 of the 23
  readers got fewer stories from their topic's section, 7 got more and 5
  the same. Climate fell from 7 of 10 to 2. The rule keeps direct scores
  for topics and names only when the whole interval is below 0. Its upper
  end is exactly 0 (checked in whole tenths, with no rounding), so **by the
  rule all three parts walk**, and the rule was not changed after the
  result. Whether followed topics and names go back to direct matches is
  the author's decision: `WALKED_PARTS = ("nearness",)` in
  `src/config/for_you.py`. The topics themselves are the likelier lever.
  The classifier gives a story up to all 23.
- The six settings were within 0.02 of each other on the half used to
  choose, so the choice of restart and division means little.
- **What it cannot show**: no reader was asked, the tags are one site's, and
  names were not tested on their own. `rule.md` has the rest.

**Known limits.** The names are the graph's, noise included: a place two
stories mention in passing ("Valencia") joins them, and so does the site's
own name ("Inspiring News"). **For you can put a story marked FALSE
first**: on 1 Dec it was the first for a Climate follower, before the walk
and after it, and neither the `/for-you` cards nor the universe's list
shows the verdict. Not changed: what to do with those stories is the
author's decision.

**In the mobile prototype** (`mobile/prototype/`), Para ti runs the same
walk over the connections the app draws, with the same weights. `check.py`
works out its first recommendation separately and compares.

**One list, in the app** (the author, 1 Dec, about roadmap step 29): the
newsroom's stories and the checked articles belong together in the readers'
app, not on `/reader`, which keeps its two lists. Later that day the author
narrowed it: **for now the app has only what the site publishes** (below).

## Only the site's posts, and one command (2026-12-01)

Asked for by the author: "right now I only want to use in the app the
articles published inside Inspiring News web", and after each publication
"by simply executing a command the whole pipeline of upload and extract the
news articles and everything will be done", reading the WordPress site.

```bash
./scripts/update_app.sh              # after each publication; make update-app
./scripts/update_app.sh --dry-run    # only say what it would do
```

**What it does** (`scripts/update_app.py`), in this order:

1. **Reads every published post from the site's REST API**
   (`backend/src/services/imports/wordpress_site.py`, `WORDPRESS_URL`), into
   the same `Post` an export gives, through the same reader of its text, list
   of sources and photos (`wordpress.build_post`). Published posts are
   public, so it needs no credentials; with `WORDPRESS_USER` and an
   application password in `WORDPRESS_APP_PASSWORD` it signs in. Only https,
   and no redirect is followed, since urllib would send the credentials on.
   **It refuses anything less than the whole list**, because what is missing
   from it is taken out of the app: a failed page would take out every post
   on it. A post behind a password of its own is left out.
2. **Starts Neo4j, `inference/` and the backend** when they are this
   machine's and not running. It stops nothing, and asks for neither the
   search nor the language model.
3. **Asks the backend for a plan** (`POST /imports/site?dry=true`) and prints
   it. With `--dry-run` it stops there.
4. **Downloads the photos** not yet here, and makes their WebP copies
   (`wordpress_images.download`, `optimize_map_photos.py`), before the posts,
   so that a story never shows without its own photo.
5. **Brings in what is new or changed** (`backend/src/services/imports/
   site_sync.py`, `POST /imports/site`): enriched, through admission
   (recorded, deciding nothing), into the lake and the graph, not
   fact-checked, never publishable, never evidence: an export's rules
   (`docs/decisions/storage.md`, "Imports").
6. **Rebuilds the mobile prototype** from the posts the app shows
   (`mobile/prototype/build_stories.py`, now a function this calls).
7. **Checks that the app shows exactly what the site publishes**, and exits
   0 only then, with every photo downloaded.

**What counts as changed.** WordPress's own modified date says nothing: on
1 Dec it called 185 of the 187 imported posts modified. Their words were the
same apart from how WordPress dresses them (curled quotes and dashes, and a
video's address turned into a player: 136 and 4 posts), and 35 had a new
title. So a post is compared by its title, words and date with that taken
out (`wordpress_site.plain`, `site_sync.fingerprint`). A post at a new address
is another story in the graph (the category is part of its address here; 16
had moved), so it is brought in again and its old story is never shown
again. What was brought in before is read from `site.json`, and the first
time from the lake, which holds the export's import.

**What the app shows.** `MAP_SITE_ONLY=true` (in `.env` and
`.env-example`) makes the map show only the posts in `site.json`
(`SITE_PATH`, beside the imports), each at the address its story has in the
graph, with the site's labels as they are now (`config/wordpress_labels.py`,
the notebook's mapping of 17 Nov, held to it by a test). A post taken down
leaves that list before anything new is brought in. **Nothing is deleted**:
the lake keeps every run and the graph every story. Without a list the map
answers 503 and says what to run, never every story, and a list that later
cannot be read keeps the last one.

**Safeguards.**

- A post counts as brought in only when the graph has it. The graph's write
  never fails an analysis, so without this a post could be "imported" and
  never reach the app; it is tried again the next time.
- More than 5 posts, and more than 10% of them, gone at once stops before
  anything changes (`--allow-removals`).
- A story already fact-checked is kept with its verdict and named; only
  `--replace-checked` brings it in again, with none.
- One at a time (409); Neo4j down stops it before anything changes (503).

**The first run, 1 Dec.** 206 published posts: 18 new, 16 moved, 35 changed,
136 the same, 1 fact-checked and kept. 1,120 photo files (64 MB) in 93 s, one
of which timed out; 69 posts brought in, none failed, at about 11 s each; 753
s of the laptop awake. The second run brought in nothing, fetched that photo
and took 28 s. The app then showed exactly the 206 posts, each with its
photo, and so did the prototype.

**Known limits.**

- **The one fact-checked post** is the site's own "De un selfi casual a la
  cooperación indígena...", analysed by URL on 16 Nov: the app shows it as
  FALSE, under the title it had then ("la increíble historia detrás de la
  Victoria colombiana"). Whether to bring it in again without its verdict
  (`--replace-checked`) is the author's decision.
- Nothing runs by itself: the command is run by hand after a publication.
  A timer or a WordPress webhook could run it.
- **A WebP copy can take the place of the file WordPress made.** Since
  November the site serves WebP, so the copy of a photo's 768 px size has
  the same file name as WordPress's own 768 px file and can replace it
  (`optimize_map_photos.copy_name`). Both are 768 px wide.
- A story with no topic of ours (27 of 206) is placed by the site's.

## Two flows, two commands (2026-12-10)

The author's request: the news should have "another part that would follow
the flow of the inspiring news ai already published in the web and the other
part that would use the modules of discovery". So `update_app.sh` is two flows
now, each with a command of its own:

```bash
./scripts/update_site.sh    # the published flow: inspiringnews.ai's posts into the app, steps 1-7
./scripts/update_news.sh    # the discovery flow: the news the pipeline proposes, step 8
./scripts/update_app.sh     # both, the published flow first (--no-news: the first alone)
```

**The published flow** reads every post the site publishes, brings the new and
changed into the lake and the graph (enriched, no admission, no check: the post
is published, and its story was checked before it was written), takes down
what is gone, rebuilds the prototype, checks the app agrees and sends the
universe to the site. The universe moved from after the news to the end of
this flow (step 8 became 7): it is built from the site's posts, which is what
this flow just brought in, and it no longer waits for a discovery round.
`update_site.py` is a thin command over `update_app.py`'s steps
(`options(news=False)`, `run`), so the two cannot drift; it takes none of the
news options. **The discovery flow** is the news step below, unchanged, and a
person's full check of a pick is still `/discover`.

The same day admission lost its topic and tone gates: what is checked is what
was picked, unless it is a story already stored
(`backend/src/services/admission/README.md`). Imports - the site's posts, the
news proposed, an export - ask no admission at all.

## The news the pipeline proposes, a story's words, and how it connects (2026-12-02)

Asked for by the author: "preset the pipeline for updating the app according
to the actual news proposed by the pipeline, download them from the web and
insert it to the knowledge graph", enrich them, "include the text to the news
app", and "the latest news that are not in the pipeline ... just keep right
now in the database". Asked what that meant, they answered: the news are
enriched only, **not fact-checked**; what the database holds is **never
changed** ("we assume them are not change it"), and each run takes only what
is new; and **the app shows only what it shows now**, the site's posts.
Then: "if you find another way better to show the interconnections inside
the app, do it".

```bash
./scripts/update_app.sh              # the site's posts, then the news (step 7; step 8 since 10 Dec)
./scripts/update_app.sh --no-news    # the site's posts only
./scripts/update_news.sh             # the news only; --groups, --per-group, --dry-run
```

**The news step** (`scripts/update_news.py`, `POST /imports/news`,
`backend/src/services/imports/news_sync.py`). For each of the five topic
groups in turn:

1. **A round**, as `/discover` makes one: the group's sources, read from their
   feeds and section pages, ranked best first, leaving out what the lake holds
   and what the person marked not for us. It is saved with the others and
   marked `preset: "news"`, so `/discover` lists it and its picks can still be
   sent to a full check from there.
2. **The AI's choice of it**, `start_ai_selection` and then polled: the same
   selection the page asks for, Groq first, one at a time, so a person's own on
   `/discover` is waited for, never run over.
3. **Up to `--per-group` of its picks, best first**, at most 2: the AI
   proposes no more from one topic group, the author's rule of 10 Nov for a
   short list (`ai_selector.AI_PICKS_PER_TOPIC`), so a run brings in ten at
   most. The first run asked for 4 and every round gave 2; more needs that
   rule changed. They are downloaded with the
   extraction cascade and brought in as the site's posts are: enriched,
   through admission (recorded, deciding nothing), into the lake and the
   graph, not fact-checked, never publishable, never evidence, with their
   names. One counts only when the graph took it.

**What is never written over.** A graph node is merged by its URL, so writing
an article again would replace what is there, a fact-checked one's verdict
included. A pick is therefore `stored`, and neither fetched nor written,
when the lake or the graph holds it by host and path (also under the address
its page gives); `analysing`, and left alone, when an analysis of it is queued
or running (`JobStore.in_flight`: on the first run a person was sending
articles to a full check from `/discover` at the same time); and the graph is
asked again just before the write. A full check a person starts later does
replace the unchecked node, as it should.

**The first run** (2 Dec, 15 minutes, with the laptop busy and a person
running full checks from `/discover` at the same time): five rounds of 20
candidates, the AI's choice of each by `openai/gpt-oss-120b` in about 2 s,
**9 articles brought in** (UN News twice, MIT, NASA, La Vanguardia, Good News
Network twice, Smithsonian, Muy Interesante), 12 to 34 names each, none
already in the database. **One failed**: Good News Network's page about a baby
"given weeks to live" could not be extracted. A second run, for health alone
after the backend was rebuilt, brought in one more (a $40 HIV prevention shot)
and failed on the same page again: it answers a reader without its cookies
with a redirect to its own address, a loop (`Too many redirects`), while the
site's other pages came in. It is not stored, so each run tries it again while
the AI keeps choosing it. The app still showed exactly the site's 206 posts.

**Each run is kept** in the backend's `data/imports/news/<id>.json`: its rounds,
the AI's picks and each article's line. The rounds are in
`lake/stats/selection/` like any other, and the AI's scores in the judgements
log; they are not in the judgements dataset, which holds only rounds a person
judged.

**A story's words.** The universe showed no text at all: the graph keeps no
body. Each entry of `site.json` now carries the post's text and its list of
sources, written by `POST /imports/site` (`site_sync._entry`), and
`GET /map/articles/{id}/text` serves them, open like the rest of the map,
since the site shows these posts to anyone. **Only the site's own posts**:
any other story is a 404, as another outlet's body never leaves the server
(`map_routes.py`). The text is the version the app shows: a changed post
keeps its old entry, old words included, until the new one is in the graph.
The panel shows the opening, about 70 words in whole paragraphs (a post's
first paragraph is often a four-word photo credit), the rest on a click, and
the post's sources as links. The first `update_app.sh` of 2 Dec gave all 206
posts their text.

**How it connects** (`universe/src/scripts/web.ts`). The panel listed a
story's "Connected" stories, joined mostly by a shared topic ("both about
Climate", which every Climate story is), and the universe drew a thread from
every name to every story naming it. Neither said *why* two stories belong
together. Now the panel opens on a web:

- **the story in the middle, the names it shares round it, the stories they
  reach outside**, a line for every name a story shares; a story two names
  reach sits between them. Pointing at a name lights its lines and its
  stories, and the caption says what it is; clicking a story opens it,
  clicking a name shows its stories. Every node is a button for the keyboard.
- **A rare name counts for more**: each shared name adds 1 / log2(the stories
  naming it), so two stories naming the same small foundation are closer than
  two naming España, which 42 of the 206 posts do. The 10 closest stories are
  drawn, through at most 7 names, and listed under the web with the names
  they share ("both name Brasil, Colombia and UNICEF").
- **Outlets and platforms are left out**: a story citing the BBC is not about
  the BBC (12 posts name it, The Guardian 5, the site's own name 14). The list
  is the one `mobile/prototype/build_stories.py` already used to join its
  stories (`SKIP`), with "Inspiring News". The network of names in space
  leaves them out too (`notASubject`); the search still finds them.
- **The arcs in space go to the same stories.** A story that shares no name
  (24 of the 206) keeps the backend's list, joined by a topic or a claim, and
  says so.
- **A name's panel says who it comes up with**: the names most often in the
  same stories, twice at least ("UNICEF: Brasil · 3, Barcelona · 3, Papa
  Francisco · 2..."), each a way to its own stories.

All of it is built in the browser from the map's payload, which already
carries every name of every story: nothing new is asked of the backend.
`./scripts/check.sh universe-e2e` checks the web, a click in it, the text
and a story without one.

**Known limits.**

- The AI's choice is the backend's model, Groq first; with Groq's free day
  spent it falls to the local one, minutes a round. A round whose choice
  fails is said and the others go on; the run then exits 1.
- With `MAP_SITE_ONLY=false` the news would show in the app, as "not checked".
- The web's list of outlets is fixed: a new outlet's name joins stories until
  it is added. Two spellings of one name (OMS, Organización Mundial de la
  Salud) are two names.

## The site's own universe (2026-12-14)

Asked for by the author for the app on the laptop and on the site alike,
seven things at once. What each became:

- **The site's sections, and its labels.** "The app of the universe should be
  aligned according to the topic of the actual web ... and it should have the
  same labels in the map." With `MAP_SITE_ONLY` the map is laid out by
  `news_map/site_layout.py`, not by our five groups: six equal sectors,
  Sociedad, Ciencia, Tecnología, Salud, Medio ambiente and Cultura, a post in
  the one its address names (`/salud/...`, the category WordPress files it
  under; else its first category). On 14 Dec: 43, 14, 5, 18, 26 and 27 of the
  157 posts. Each of our 23 topics is in one section and only clusters its
  posts inside it, at the anchor of the best topic their section lists (else
  the section's own, `CATEGORY_TOPICS`); the map draws the sections' names
  and no topic's (`site: true` in the document), and a story's panel shows
  the site's categories and tags rather than our topics. Equal sectors, not
  as wide as their posts: a new post would move every other one.
- **"Buenas de la semana" in the centre.** The author found it "a little
  ambiguous because it is done based on different" news: each week's five
  stories come from every section. Its 24 posts are a hub within 0.3 of the
  centre (`hub: true`), between all the sectors rather than one more of them,
  labelled in the brand's yellow.
- **No verdict.** "Since all of them are published it should not appear a
  label with no verified": the panel's verdict button, the hover card's
  verdict and the verdict as a concept are gone. The map's document still
  carries `v`, for the newsroom.
- **The last month, not the last week.** The thirty days to today, Madrid's;
  `?mode=month`.
- **The reader's language.** Spanish or English, the first of the browser's
  languages that is either, else Spanish, the site's (`universe/src/scripts/
  i18n.ts`; `?lang=es|en` chooses). Every word of the interface, the
  sections, our topics, the kinds of name, the dates and a search's reasons
  (the backend and `offline.ts` give them in English; the port must stay
  exact, so they are translated where they are shown). The stories, their
  categories and tags are the site's, in Spanish.
- **The first paragraph, then the site.** "It should only appear the first
  paragraph at most ... it should redirect to the page of the new." `GET
  /map/articles/{id}/text` sends the opening alone: the first paragraph of 12
  words or more (13 posts open with a reading time or a photo credit), how
  many words the story has, and `more`; the sources are on the site. Under
  it, "Read the whole story on inspiringnews.ai ↗". A release published to
  the site carries no more than that of any post.
- **Threads that end at a star.** "There are some edges that do not point as
  they should, they are pointing to some place that have no node." Three
  causes, all fixed in `scene.ts`: a faint line between each pair of
  sections, from near the centre to the rim (gone); every name's threads
  built once at the stories' resting places, so a story raised into focus or
  sunk out of it left its threads ending in the air, and threads still ran to
  stories faded out of view (each thread now follows its story's height and
  fades with it); and the selected story's arcs, drawn to stories out of
  focus, or to where a story the map did not show would have been (arcs now
  go only to stories on the map, which stay shown while their arc is).
- **No For you.** "There should not be for you interaction." The mode, the
  chooser, the "+" to follow a topic and the account, whose only use was
  keeping what a reader follows, are gone from the universe. The backend's
  `/map/for-you` and `/account/*` stay, for the newsroom's pages, and so does
  `offline.ts`'s port, held to the backend by `test_offline.py`; the static
  release still carries its data, unused.

The WordPress plugin is 1.1.0: a link carries `mode=month` and `lang`, never
`foryou` or `week`. It has to be uploaded again for that; the universe
itself changes with the next release. `./scripts/check.sh universe-e2e`
checks the sections, the hub, the opening and its link, the month, the
Spanish, and that no verdict, For you or account is left;
`news_map_fixture.py --site` makes synthetic stories laid out this way.

## Dressed as the site (2026-12-14)

Shown at inspiringnews.ai/universo/, the universe "seemed like another
application" (the author): a sky of pale blue and green, a green accent and the
system's fonts, under a site that is white, black and yellow. It now wears the
site's own, read from its pages (Astra + Elementor):

- **The page** white (`--sky`), the island the warm grey of the site's section
  bands (`#f6f5ef`), the haze white, the lines its slate (`#0f172a`, `#64748b`).
- **The sections' colours** are the site's badges, the colour it gives a post
  of each category (`.elementor-posts article.category-<slug>
  .elementor-post__badge`): Sociedad `#85c4ff`, Ciencia `#cfff7f`, Tecnología
  `#c4a8ff`, Salud `#ff9eb8`, Medio ambiente `#7ff0d4`, Cultura `#ffde59`,
  Buenas de la semana `#eefd2d`. A section's name on the island and in a
  story's panel is that badge, black capitals, as on the site; its region of
  the island is tinted with it. Those pastels vanish as a dot on white, so a
  story's dot and the legend's are the same hue darkened in OKLCH until it
  holds 3:1 against white (`SECTION_TAGS` and `SECTION_COLORS`, `scene.ts`).
- **The accent** the site's yellow and black (`#ffff00`, its Suscríbete
  button; `#fff79c` for what is picked), in place of the green.
- **The fonts** the site's, Bricolage Grotesque for titles and DM Sans for the
  rest: copies in `universe/src/fonts/` (SIL Open Font License, Latin only,
  140 KB), not Google's, so a reader's browser asks nobody else for them.
- **In the site's frame** (`window.self !== window.top`) the universe's own
  name and mark are hidden: the site's header is right above it.

What is the site's, not the universe's: the page's title ("Universo") and its
margins are WordPress's. Hidden and full width, the universe starts under the
site's menu (`wordpress/README.md`, "The page").
