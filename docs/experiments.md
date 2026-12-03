# Experiments for the paper: the stages before the verdict

The evaluation harness (`src/evaluation/cli.py`, `docs/decisions/evaluation.md`)
measures what the fact-checker concludes. These measure what decides which
articles reach it: discovery, the selection step, admission and the topic
classifier. One command, run from `backend/`:

```bash
uv run python -m src.evaluation.experiments <experiment> [options]
```

Each run writes `result.json` and `report.md` to
`backend/data/evaluation/experiments/<experiment>/<UTC time>/` and prints
the report. Intervals are 95% percentile bootstrap (seed fixed, 2,000
resamples); AUC is the Mann-Whitney probability that a random positive
outranks a random negative, 0.5 being a coin.

| Experiment | Needs | Answers |
|---|---|---|
| `discovery` | network | How much does scoping to topic groups save, and what does it still find? |
| `selection` | recorded rounds | How far does the editor agree with the AI's selection, and does its score separate what they chose? |
| `blind-ai` | the LLM | The same, without the editor having seen the AI's picks first |
| `admission` | the stack (`inference/`) | What do the admission thresholds admit, and how well does the positive-impact score agree with the editor? |
| `topics` | the stack (`inference/`) | How often is the topic classifier right on the labelled facts' articles? |
| `emphasis` | recorded rounds and their labels (nothing running) | How much does weighing the topic over positive impact change what a round shows first? |
| `for-you` | Neo4j and the WordPress import | Does a PageRank from a reader's own stories recommend better than direct matches? |
| `sources` | the running backend (network) | Which sources are up this week, how their articles extract, and how long they take to reach us |

## discovery

```bash
uv run python -m src.evaluation.experiments discovery \
    --group environment --group science --group culture,health --per-source 3
```

Each `--group` is one setting (several groups comma-separated); without
any, each group alone. A baseline - every source, every topic - runs first
unless `--no-baseline`. Per setting: sources read, discovery attempts (one
per strategy tried), links found, candidates (by language), sources that
found nothing, seconds, and each count relative to the baseline. Nothing
in the lake counts as stored, so the numbers are a setting's yield, not
the day's novelty. Feeds change through the day: compare settings from
the same run, and repeat on a few days for an interval.

First run, 2026-10-05, two candidates per source: Environment read 14 of
34 sources (0.41×) and 153 of 1,536 links (0.10×) in 10 s against 15 s;
Culture + Health read 23 sources (0.68×) and 596 links (0.39×).

The protocol for the paper (roadmap, "Scraping - discovery yield"): each
group alone, three pairs (Environment + Science, Culture + Health,
Society + Health) and the baseline, three candidates per source, on five
different days:

```bash
uv run python -m src.evaluation.experiments discovery --group society --group science \
    --group environment --group culture --group health --group environment,science \
    --group culture,health --group society,health
```

**Day 1, 2026-10-20 12:21 UTC** (`discovery/20261020T122152Z/`): the
baseline read 33 sources and 1,369 links for 99 candidates (en 60 / es
39). One group alone read 0.27-0.67× the sources and **0.14-0.29× the
links**; a pair 0.76-0.94× the sources and 0.40-0.50× the links.
Environment is the lopsided one: 36 candidates, 30 of them English
(Spanish feeds are filtered by title words, and few Spanish titles name
the environment); Culture leans the other way (11 en / 15 es) from 9
sources.

**Day 2, 2026-12-01 09:15 UTC** (`discovery/20261201T091530Z/`), six weeks
after day 1 and not on its sources: the list changed in between (eighteen
outlets added on 11 Nov, some others switched off), and the baseline read
**47 sources, not 33**, and 1,723 links for 138 candidates (en 90 / es 48). One group alone read 0.40-0.49× the sources and
**0.12-0.34× the links**; a pair 0.64-0.83× the sources and 0.37-0.68× the
links. Culture moved most, from 0.14× the links to 0.34× (9 sources to 23);
Environment is still lopsided (28 English candidates, 12 Spanish). Positive
News refused every request (403) and Gatopardo's feed answered 404. **Do
not pool the two days' counts or shares**: they measure two source lists.
Each day's shares of its own baseline hold for that day; an interval over
days needs the rest of them on one list.

**Day 3, 2026-12-02 14:04 UTC** (`discovery/20261202T140429Z/`), on day 2's
list: the baseline read the same **47 sources** and 1,754 links for 138
candidates (en 90 / es 48), so days 2 and 3 pool. One group alone read
0.40-0.49× the sources, as on day 2 (the same sources answer for each group),
and **0.12-0.33× the links**; a pair 0.64-0.83× the sources and 0.37-0.66× the
links. Each setting's share of the links is within 0.04 of day 2's except
Science (0.20× then, 0.24× now). Environment is lopsided again (29 English
candidates, 12 Spanish). Positive News still refused every request (403).
Days 4 and 5 are still to run, on this list.

## sources

```bash
uv run python -m src.evaluation.experiments sources [--last]
```

The weekly source health check (roadmap, "Scraping - source health and
extraction"), once a week for four weeks. It starts the running
backend's source probe (`POST /scraper/probe`, five sample articles per
source; `--last` takes the last report instead of probing again) and
joins it with `GET /scraper/freshness`: per source, up / degraded /
down, its feed and section-page links, its sample's extraction by
strategy and median time, and its time to reception from the lake; the
two SearXNG checks; and every earlier week's result lined up beside it,
source by source.

**Week 1, 2026-10-20** (`sources/20261020T122555Z/`): 30 of 33 up, 3
degraded, none down; 157 of 165 sample articles extracted (95.2%), every
one by trafilatura, the first step - the cascade's later steps saved
nothing. Degraded: **El País** (3 of 5 refused with 403, all three
politics pages, and the Docker image's headless browser did not get
past it either), National Geographic and SINC (no feed, found through
their section pages, as known). Search: 86 and 90 results; Google and
Brave suspended by their own rate limits, Bing and the science APIs
answering. Time to reception has one article behind it: the backend's
lake was emptied since the earlier measurements, so that column fills
only as rounds are analysed again.

**Second check, 2026-12-01** (`sources/20261201T091754Z/`), six weeks after the first
rather than one, so it is not "week 2" of four consecutive weeks: 57
enabled sources (33 then), 51 up, 5 degraded, **1 down**; 272 of 280
sample articles extracted (97.1%).

- **Positive News is down**: no feed and no section links. Discovery, the
  same morning, got 403 for its feed and its home page. It was up on
  20 Oct. It was not investigated further.
- **Degraded**: El País (2 of 5 samples extracted, as before), ESA and
  Gatopardo (no feed links; found through their section pages, 5 of 5
  extracted), National Geographic and SINC, as known.
- **The cascade's later steps now matter**: 259 samples by trafilatura,
  12 by the headless browser (all five of Crisis Group's and all five of
  The Atlantic's) and 1 by BeautifulSoup. On 20 Oct they saved nothing.
- **Search**: 59 results in English and 50 in Spanish, from Yahoo, Yandex
  and the scholarly engines; DuckDuckGo, PrivacyWall and PubMed did not
  answer.
- **Time to reception** has one or two articles behind each of the few
  sources that have any. It is still not a median to lean on.

## selection and blind-ai

```bash
uv run python -m src.evaluation.experiments selection
uv run python -m src.evaluation.experiments blind-ai --round <round id>
```

`selection` reads every round `/discover` recorded
(`backend/data/lake/stats/selection/`) that has both a finished AI
selection and a selection sent to analysis. Per round: precision (AI picks
the editor kept / AI picks), recall (kept / sent), Jaccard; pooled, the
AUC of the AI's score between the candidates sent and those not. Rounds
are split by mode:

- **assisted** - the editor asked the AI, saw its picks ticked, and
  edited them. Agreement is inflated: an editor anchors on a proposal.
- **blind** - the editor chose and sent first; `blind-ai --round <id>`
  then runs the AI on that round and records its picks marked `blind`.
  This is the number to report as AI-editor agreement.

The protocol for a blind round since 2026-11-24, all on `/discover`: pick
topics, find articles, tick at most five you would publish (why, with
the reason buttons under each - several at once - and a note if you
like), press **Record my picks (blind)** before anything else,
then **Now let the AI choose its 5**. Nothing has to be sent to analysis;
the round keeps both choices, the comparison and both sides' photos
(`docs/decisions/selection.md`, "The person against the AI"). Then

```bash
uv run python -m src.evaluation.experiments selection --backend http://127.0.0.1:8000
```

reads the rounds from the running backend (its lake is a Docker volume)
and writes every compared round whole into the result, so it can be
committed. A recorded choice is the editor's side wherever one exists;
older rounds still count by what was sent. Kappa is reported beside
precision, recall and Jaccard, and, per reason the editor gave, how many
of those picks the AI chose too.

The protocol before it, still read: tick your own choice without pressing
*Let the AI choose*, send it to analysis, copy the round id from the
page's URL (`?round=`), and run `blind-ai`. Every round also keeps the
AI's score and reason for each candidate, so a threshold other than 6/10
can be studied afterwards without asking the model again.

**First comparison, 2026-12-02** (`selection/20261202T155432Z/`), the
author's decision that afternoon: the rounds already sent count as the blind
ones. The app's own AI selection (`POST /ingest/rounds/{id}/ai-selection`,
`openai/gpt-oss-120b` on Groq, as on `/discover`) was run after the fact on
each of the 18 positive-edition rounds the author had sent (20 Oct - 2 Dec),
so every one is blind: the AI never ran before the choice.

| Mode | Rounds | Precision | Recall | Jaccard | Kappa | AUC of the AI's score |
|---|---|---|---|---|---|---|
| blind | 18 | 0.29 [0.17, 0.41] | 0.42 [0.24, 0.60] | 0.21 [0.11, 0.33] | 0.19 [0.04, 0.34] | 0.630 |

- Of the AI's picks, about three in ten were the author's; of the author's,
  about four in ten were the AI's. Kappa's interval is above 0, so they agree
  a little more than chance, and not much more.
- **Not the protocol's rounds of five against five.** These are sends of 1 to
  7 picks, made to analyse, not five the author would publish, and in a
  one-group round the AI proposes at most 2 (`AI_PICKS_PER_TOPIC`, 10 Nov):
  10 of the 18 rounds are one group, 8 trending (up to 5). Precision and
  recall move a lot with one pick. Six rounds share no story.
- The sent rounds are not kept whole in `result.json` (only recorded ones
  are); the per-round table is.
- **Assisted: none, and none planned** (the author, 3 Dec). Ten rounds where
  the editor sees the AI's picks first were to stand beside the blind ones. They
  would measure how far a proposal pulls an editor, not how near the AI comes to
  one, so the comparison stays blind on both sides. The code still separates a
  round chosen after the AI's picks, so one never counts as blind by accident.

**What it is for next: iterating on people's decisions.** Every pick, rejection
and reason given on `/discover` is kept as one labelled dataset
(`GET /ingest/judgements/dataset`, `docs/decisions/selection.md`, "Every
judgement, one dataset in the lake"). The AI's choice is to be improved against
it as the newsroom and its readers decide more; `docs/decisions/selection.md`,
"Iterating on what people decide", says how without spoiling the measure.

## feedback: does what a person rejects teach the ranking?

```bash
uv run python -m src.evaluation.experiments feedback
```

Needs `inference/`. The hand-labelled candidates of 6, 9 and 13 Oct
(`ranking/`, `alignment/`, `emphasis/reserve-labels.json`) the screen keeps:
one day's "not worth offering" play what a person marked not for us, its
"clearly positive" what they chose, and the rule
(`src/services/selection/feedback.py`) runs on the other days - with all
of a day, and with 3 to 40 drawn at random 200 times (seeded). Reported:
what nearness to one marked story would leave out, the AUC of the story
part with a share of the lean taken off, and what leaving out over a lean
would cost. First run 2026-11-24 (`feedback/20261124T121248Z/`); the
reading is in `docs/decisions/selection.md`, "What you reject teaches the
ranking".

## for-you: does a walk over the news beat direct matches?

```bash
uv run python -m src.evaluation.experiments for-you
```

Needs Neo4j and the WordPress import's `snapshot.jsonl` (this machine only).
The rule was written before the run: `experiments/for_you/rule.md`. Test A
saves one post and asks for the posts its editors tagged alike (nDCG@10).
Half of the queries choose among six settings and the other half report
the result. Test B follows one topic and counts the first ten in its
section of the site. `scored(walked=())` is For you as it was, so both
sides run the app's own code. The topics the map works out from those same
tags are taken out first.

Run 2026-12-01 (`for_you/20261201T152841Z/`): saved stories +0.136
[0.019, 0.261] against For you until that day, and +0.084 [0.001, 0.175]
against one step of direct connections. Followed topics −0.070
[−0.143, 0.000]. By the rule all three parts walk. The topic result is
on the line and was reported to the author. The reading is in
`docs/decisions/news-map.md`, "For you walks the news".

## admission

```bash
uv run python -m src.evaluation.experiments admission --backend http://127.0.0.1:8000 \
    --topic-min 0.30,0.35,0.40,0.45 --impact-min 0.10,0.20,0.25,0.30
uv run python -m src.evaluation.experiments admission --articles facts
```

Every candidate an editor's choice labels (`--articles rounds`, the
default) or every labelled fact's article (`--articles facts`) is sent once
through the running backend's `POST /enrich` - with the classifier's floor
at 0, so every topic's confidence comes back - and cached in
`experiments/enrich_cache.jsonl`: a re-run, or a different grid, fetches
nothing. Then every (topic minimum, impact minimum) pair is replayed
offline with the pipeline's own `PositiveImpactScorer` and the topic
filter's rule. Below today's classifier floor (0.35) the floor is lowered
with the minimum, so the question becomes what a lower floor would let
through. Duplicate detection is not replayed: it depends on what the
vector store held at the time.

**The labels (since 2026-11-25, `admission_labels`).** The rounds are the
running backend's (`--lake` reads `data/lake` instead; the Docker
backend's lake is a volume, and `data/lake` held one round against its 36).
In each round the editor's picks are the choice recorded on `/discover`
when there is one, else what was sent to analysis, read as `selection`
reads them, over the candidates shown: a pick is yes, a candidate passed
over is no. So a blind round recorded and never sent labels its candidates
too, which before 25 Nov it did not. A candidate marked **Not for us** is
no in any round, even one with no choice. Devastating-edition rounds are
left out: admission's tone gate there is the devastation score, and their
picks are the stories this score should rank lowest. A round with no
choice and no mark is not read, and its candidates are not fetched.

**Reported:** admitted and rate per pair; recall (the share of picks
admitted), picks lost, the share of the not chosen admitted, and precision
against the picks (low by construction: five of twenty); the AUC of the
positive-impact score and of the best topic's confidence, each with a 95%
bootstrap interval; and the five not chosen the impact score rates highest
beside the five chosen it rates lowest, by title, which is the gap the plan
lists (it counts upbeat words, and on 5 Oct ranked a match report above a
decarbonisation analysis).

**The starting point for the tuning, by a rule written on 25 Nov before
any run with the editor's choices** (`starting_point`, `RECALL_KEPT`).
Admission runs after the editor has chosen, so a pick it turns away is a
story lost, while a passed-over candidate it admits costs a fact-check
only when everything is queued (`POST /ingest`). The starting point is the
strictest cell that keeps the picks: of the cells admitting at least 95% of
them, the one admitting the smallest share of the not chosen, ties to the
cell nearest today's defaults (the sum of the two minimums' distances). If
no cell keeps 95%, the cell keeping the most, ties the same way, and the
report says so. None is proposed under 100 labelled candidates (the plan's
floor) or 20 picks: under twenty, one pick moves recall by more than the
5% the rule allows. It is where the tuning of week 4 starts, not a new
default.

**First run against the editor's choices, 2026-11-25**
(`admission/20261125T112628Z/`, the Docker backend rebuilt that morning).
37 rounds read: 11 Devastating and 16 with no choice left out, so 9
positive-edition rounds sent between 20 Oct and 24 Nov, 1 to 4 picks each,
none recorded on `/discover` yet, and one candidate marked not for us. 146
candidates, 137 enriched (9 pages refused: 422), **13 of them picks**:
under the rule's 20, so **no starting point is proposed yet**. What it
already shows:

- **Today's defaults (0.35, 0.3) turn away 3 of the 13 picks** (recall
  0.769) and admit 61% of the rest. No cell of the grid keeps 95%: the most
  is 12 of 13 (topic minimum 0.30, impact 0.25 or lower). The three are
  Upworthy's music stories (the songwriter of "Torn", "Korea Girl", Ella
  Fitzgerald): two under the impact minimum (0.063, 0.251), one under the
  topic minimum (0.331). The replay agrees with the live pipeline on all
  13: those three are the picks the graph holds without a verdict, and the
  other ten were fact-checked.
- **The impact score follows the editor only a little**: AUC 0.689 [0.512,
  0.855]; the best topic's confidence 0.608 [0.429, 0.774], an interval
  that includes a coin.
- **The gap runs the other way from 5 Oct.** Then the score rated a match
  report's upbeat words above a decarbonisation analysis. Here the
  not chosen it rates highest are earnest constructive reports (stroke
  recovery tracked by wrist sensors, a ranch's 55,000 acres of prairie,
  gene therapy for sight, 0.79-0.81), and the picks it rates lowest are
  light culture stories chosen for their audience. The score measures a
  register, constructive and hopeful, not what this editor picks.
- Read it as a first look: 13 picks from sends of 1 to 4, where a
  candidate passed over may only not have been needed that day. The same
  command after step 10's twenty rounds (100 picks of five from twenty)
  is the run the rule decides on; the pages enriched here are not fetched
  again.

**With 24 picks, the rule proposes a starting point, 2026-11-26**
(`admission/20261126T134657Z/`). 40 rounds read: 11 Devastating and 17 with
no choice left out, so 12 positive-edition rounds, all labelled by what was
sent (none recorded on `/discover` yet), and 5 candidates marked not for us.
190 articles enriched and labelled (8 failed), **24 of them picks**, over
both of the rule's floors.

- **Today's defaults (0.35, 0.3) lose 3 of the 24 picks** (recall 0.875) and
  admit 67% of the rest.
- **The starting point is (0.30, 0.25)**: it loses 1 (recall 0.958) and
  admits 78% of the rest. Three cells keep 95%, all at a topic minimum of
  0.30, and this is the one of the three that admits the fewest of the rest.
  It is where the tuning starts: no default changes.
- **Both scores follow the editor a little**: the impact score's AUC is
  0.661 [0.551, 0.769] and the best topic's confidence's 0.671 [0.541,
  0.792]. Neither interval includes a coin now; the second did on 25 Nov.
- The picks it rates lowest are still light culture stories, and the not
  chosen it rates highest still earnest constructive reports.
- Twenty-four picks from sends of a few each is still little, and one pick
  moves recall by 4 points. The rerun after step 10's twenty rounds is the
  one to tune from.

**With 39 picks, the same starting point, 2026-12-02**
(`admission/20261202T145425Z/`). 52 rounds read: 11 Devastating and 24 with
no choice left out (the five rounds the news preset made that morning among
them: an AI's choice is not a label). That leaves 17 positive-edition rounds,
all labelled by what was sent (still none recorded on `/discover`), and 19
candidates marked not for us. 269 articles enriched and labelled (12 failed),
**39 of them picks**: the 24 of 26 Nov plus that day's four sends (health 7,
society 3, science 3, environment 2) and one of 27 Nov.

- **Today's defaults (0.35, 0.3) lose 4 of the 39** (recall 0.897) and
  admit 65% of the rest.
- **The starting point is still (0.30, 0.25)**: it loses 1 (recall 0.974)
  and admits 77% of the rest.
- **AUC:** the impact score 0.640 [0.554, 0.725], the best topic's
  confidence 0.648 [0.551, 0.738], both a little lower than on 26 Nov and
  both still clear of a coin.
- The same gap: the picks it rates lowest are light stories (the "Torn"
  songwriter, Korea Girl, a mother's allergy-free cookies), and the not
  chosen it rates highest are earnest constructive reports.
- Still sends of a few each, not step 10's rounds of five.

**The backend ran out of memory during this run.** The first attempt
killed the dev compose's backend (`mem_limit: 512m`, `restart: no`, so it
stayed down): OOM on an Atlantic newsletter, which only the headless browser
extracts. The next 66 pages failed on the closed connection and were
recorded as errors. Those lines were taken out of `enrich_cache.jsonl` and
fetched again; the Atlantic page keeps its error, so it is not sent again.
On the retry the backend's memory rose from 185 to 446 MiB in 55 `/enrich`
calls, so it was restarted before the last 11. `/enrich` holds on to
something between calls, or the headless browser keeps growing; which one is
not known. A run of more than about 60 new pages on the dev stack needs a
restart part way.

First run, 2026-10-05, the 41 labelled facts' articles: at the defaults
(0.35, 0.3 from `.env`) 71% would be admitted; at a topic minimum of 0.40,
61% at impact 0.1 and 49% at 0.3. Four articles (10%) have no topic at the
0.35 floor and are rejected whatever the minimum.

## topics

```bash
uv run python -m src.evaluation.experiments topics --backend http://127.0.0.1:8000
```

Each labelled fact's article (its facts' most common topic is the gold
label) against the classifier: top-1 topic, gold in the top three, top-1
group, and how many have no topic at the floor - which the topic filter
rejects. A group confusion table shows where it goes wrong.

First run, 2026-10-05, 41 articles: top-1 topic 0.54 [0.37, 0.68], gold in
top 3 0.78 [0.66, 0.90], group 0.73 [0.59, 0.85], no topic at the floor
0.10 [0.02, 0.20]. Society is the weak group: 5 of its 9 articles were
classified as environment.

Second run, 2026-10-20, 58 articles (the 139 facts; 27 articles enriched
anew through the dev stack's `/enrich`, 31 from the cache):
top-1 topic 0.67 [0.55, 0.79], gold in top 3 0.88 [0.79, 0.95], group
0.83 [0.72, 0.91], no topic at the floor 0.02 [0.00, 0.05]
(`experiments/topics/20261020T093630Z/`). Every figure is up, inside
overlapping intervals; the widened keyword coverage and the whole-article
entity reading came between the two. Society is still the weak group, 5
of 9 right, its misses spread over the other four; culture loses 3 of 7
to environment. **`TOPIC_CLASSIFIER_THRESHOLD` stays at 0.35**: one
article in fifty falls under it, so lowering it would admit little and
raising it would start rejecting real articles. The gold topics are
mostly the AI labelling pass's, unchecked like its verdicts (P0.2).

## The mission screen's margin (one-off, 2026-10-06)

Not a command yet: run once, inside the backend container (it needs
`inference/`), to choose `MARGIN` in
`src/services/selection/mission_screen.py`. 527 candidates from Culture,
Society and Health rounds at 40 per source; each title and summary
embedded and compared with the 23 topics' descriptions and the seven
off-mission ones, exactly as the screen does, plus the sentiment model.

| Margin above | Left out (all 527) | Left out (484, positive outlets exempt) |
|---|---|---|
| 0.00 | 184 | - |
| 0.02 | 110 | 105 |
| 0.03 | 89 | 85 |
| 0.04 | 70 | 68 |
| 0.05 | 59 | 58 |

Read by hand: above 0.04 nearly all elections, crime, accidents, storms,
market wire items and celebrity interviews; doubtful were four National
Geographic war-history pieces and one data-centre regulation story.
Between 0.03 and 0.04 about 3 of 17 were worth keeping. Good News
Network's curated stories were the main false positives at every margin
(a prison-to-firefighter jobs law as "crime", a diaper drive as
"service"), hence `positive_editorial`. The sentiment model rated stories
of a problem being solved as negative (an endangered primate's birth
0.89, a lost theatre reborn 0.89, restoring hearing 0.62) and was not
used. Re-measure before changing `MARGIN` or any `OFF_MISSION`
description: the numbers above are for those exact texts.

**Second run, the same day**, after a Science and Society round
(11:21 UTC, 3 per source) still listed strikes, ABC's calculators, an
obituary and a drone strike: the 527 above plus that round's 80
candidates and 34 left out (titles only for those), 545 unique from
general outlets, scored under the old descriptions and two proposals.

| Descriptions | Left out above 0.04 | Notes |
|---|---|---|
| The first seven | 80 | |
| + `labour`, `markets`, `obituary` (broad); `politics` widened | 119 | `obituary` left out two SINC pieces on ageing research and the Smithsonian's identified Revolutionary War soldiers |
| `obituary` narrowed, `conflict` widened | 119 | now Unamuno and a poet's letters out, "Jeffrey Archer dies aged 86" in |
| **No `obituary`; `labour`, `markets`, wider `politics` and `conflict`** (kept) | **115** | the 36 new all strikes, union-employer disputes, protests, finance, election politics, the drone strike, an outbreak at a military academy; one back in (a TV reaction to the election call) |

Death reports by headline phrase instead: 6 of 639 titles matched, all
deaths. Politics between 0 and 0.04: 15 items, 14 party politics, hence
politics' margin of 0 (`MARGINS`). The remaining policy and social
stories from the Spanish front pages scored -0.02 to -0.07, among good
stories (a teacher's poetry prize at -0.07): no margin separates them.
Re-run live the same round with all of it: 59 left out instead of 34,
38 dropped as old instead of 7 (link dates).

## The ranking's weights (one-off, 2026-10-06)

Not a command yet either: run once to choose the weights in
`src/services/selection/ranking.py`. The labelled set, every candidate's
readings and the AI's scores are in
`backend/data/evaluation/experiments/ranking/20261006T133348Z/`
(`result.json`, `report.md`), so other weights can be tried without
embedding anything again.

The 117 unique candidates of the five rounds recorded that day (Culture;
Society three times; Science and Society), each read and labelled by
hand before any score was computed (Claude; not yet checked by a person):
22 clearly positive, 33 worth offering, 62 not worth offering. Each title
and summary embedded as the screen does; the app's own AI selection
(llama3.2:3b) run over each round with its topics, writing nowhere but a
file (72 s for all 117). AUC over the 86 today's screen keeps, 95%
bootstrap interval (2,000 resamples, seed 20261005):

| Signal | Worth offering vs not | Clearly positive vs the rest |
|---|---|---|
| **The chosen score** (story 0.6, source record 0.25, reliability 0.15) | **0.778 [0.673, 0.868]** | **0.806 [0.679, 0.916]** |
| Story and source record only (0.75, 0.25) | 0.785 [0.680, 0.876] | 0.822 [0.706, 0.923] |
| The story: nearness to `IMPACT` minus the nearest off-mission | 0.753 [0.647, 0.850] | 0.812 [0.692, 0.917] |
| the same, `IMPACT` worded as the AI selector's `DEFINITION` | 0.718 [0.599, 0.828] | 0.785 [0.660, 0.897] |
| the same, `IMPACT` in one short line | 0.777 [0.669, 0.871] | 0.839 [0.734, 0.928] |
| Source record: share of its items the screen kept | 0.684 [0.556, 0.797] | 0.664 [0.503, 0.808] |
| Source reliability rating | 0.486 [0.356, 0.605] | 0.425 [0.294, 0.566] |
| Nearest topic of the round's groups | 0.582 [0.450, 0.711] | 0.573 [0.442, 0.694] |
| Freshness (newer first) | 0.301 [0.195, 0.416] | 0.420 [0.269, 0.584] |
| The AI selection's 0-10 score (llama3.2:3b) | 0.650 [0.533, 0.759] | 0.755 [0.612, 0.881] |

Not worth offering / clearly positive among each round's first twenty,
today's screen applied, in the sources' order and ranked (the record
from the round's own screening where it had one):

| Round | Topics | Kept today | Sources' order | Ranked |
|---|---|---|---|---|
| 09:43 | Culture | 12 | 1 / 3 | 1 / 3 |
| 10:43 | Society | 15 | 4 / 5 | 4 / 5 |
| 11:19 | Society | 20 | 7 / 7 | 7 / 7 |
| 11:21 | Science, Society | 63 | 8 / 6 | **1 / 14** |
| 12:16 | Society | 30 | 15 / 3 | **6 / 8** |

Rounds of twenty or fewer show everything either way; the ranking only
orders them. Read: the story's own reading carries most of it; the
source's record adds a little; the reliability rating none (it is in on
purpose, `docs/decisions/selection.md`); freshness points the wrong way.
The wording of `IMPACT` was fixed before the measurement and kept: the
short line did better on this sample, inside the same intervals. The 3B
model behind "Let the AI choose" gave 0 to 13 stories labelled not worth
offering and 4 labelled clearly positive, and 9 or 10 to 8 of the former.

**The same round live on the new code** (Science and Society, 3 per
source, 57-66 s): 79 found, 58 left out, 40 too old. Ranked, its first
twenty held the physics Nobel 8 times, from nine outlets in two
languages. All 3,081 pairs of the 79 compared by their embeddings: the
Nobel's versions at 0.68-0.88, each within 0.75 of another; the nearest
two different stories at 0.69. Hence `SAME_STORY` = 0.75, single link
(a version near any already-placed version of a story joins it): it
grouped the eight Nobel repeats and one explainer of the medicine Nobel,
nothing else, and the first twenty became twenty different stories.

## Alignment with the mission and the groups (one-off, 2026-10-09)

Five one-group rounds (three per source) run live, then again after each
of four changes and once more an hour later; 324 candidates labelled by hand from title, summary and
link (Claude; not yet checked by a person) as clearly positive / worth
offering / not worth offering, with the groups each story belongs to and
whether it is an article at all. Everything, every reading included, is in
`backend/data/evaluation/experiments/alignment/20261009T120000Z/`
(`labelled.json`, `runs.json`, `report.md`).

The first twenty of the five rounds (100 candidates):

| Run | Not an article | Another group | Not worth offering | Clearly positive |
|---|---|---|---|---|
| before (ce61d89) | 13 | 21 | 29 | 34 |
| format rules, group fit, sitemap and JSON listings, word-aware keywords | 3 | 13 | 22 | 34 |
| + section pages' headlines, more branded and live markers | 0 | 12 | 19 | 32 |
| + a source's own sections, smaller margins for five categories | 0 | 12 | 19 | 31 |
| + The Optimist Daily, Health for two positive outlets | **0** | **13** | **17** | **34** |
| the same code an hour later (only 6 of 100 new) | 0 | 13 | 16 | 33 |

Health, the weakest round, from 5 / 5 / 10 / 3 to 0 / 2 / 3 / 4. Format
rules: 28 of the 35 non-articles caught, no article. Group fit: AUC 0.874
[0.809, 0.930] over 149 articles. The screen's margin by category: between
0.02 and 0.04, 15 of 16 market, service, labour, disaster and celebrity
candidates not worth offering (both days' labels), so those went to 0.02;
crime and war stayed. Tried and rejected: a description for lifestyle
advice (3 left out at 0.04, all but one caught already). The ranking's own
AUC, worth offering vs not, 0.752 before and 0.749 after; clearly positive
vs the rest 0.720 and 0.628 [0.514, 0.731] - to watch: real headlines
changed the story part's reading. What remains: the Spanish front pages'
politics and economy under the margins, lifestyle advice in Health.

**The topic part of the score** (same day, after a person picked
Environment and got Culture - a page bug, above - and asked that the rating
say how well a story fits the topic picked). Over the ten labelled
one-group rounds of the last two runs, the score with a fourth part, the
group fit scaled between -0.05 and 0.10, at weight w and the other three
scaled by 1-w; first twenty of each:

| w | Of another group | Worth offering, of the round's group | Clearly positive, of the round's group | Not worth offering |
|---|---|---|---|---|
| 0 | 26 | 150 | 61 | 33 |
| 0.10 | 16 | 149 | 59 | 36 |
| **0.15** | **15** | **150** | **60** | **35** |
| 0.20 | 13 | 146 | 57 | 34 |
| 0.25 | 9 | 145 | 57 | 33 |
| 0.35 | 6 | 141 | 53 | 35 |

0.15 is the largest weight that loses none of the round's own stories
worth offering. AUC for a story of the round's group against another's:
0.625 at 0, 0.724 at 0.15; for worth offering against not, 0.749 and
0.730. Live afterwards, an Environment round's first twenty were all
Environment stories but a tortoise's longevity study.

Superseded on 2026-10-13 by the person's own emphasis (next section).
That table left places unlabelled as the weight grew - 5 of its 200 at
0.15, 20 at 0.35: reserve candidates nobody had read, counted as nothing.
The next run labels them.

## emphasis: positive impact or the topic (2026-10-13)

```bash
uv run python -m src.evaluation.experiments emphasis [--emphasis 0,0.3,0.6,1]
```

The question from the person running discovery: asked for a topic, how
much should it weigh against positive impact? A round's order now takes a
topic emphasis, 0 to 1, which splits the story's 0.6 of the score between
its positive-impact reading and its fit with the groups asked for (the
source's record and reliability keep 0.25 and 0.15;
`docs/decisions/selection.md`, "Positive impact or the topic").

The command re-scores every candidate of the 2026-10-09 alignment rounds
- the runs that recorded a group fit, shown and in reserve - with
`ranking.py`'s own `score` and `ordered`, from the readings the rounds
recorded: nothing is embedded, fetched or asked of a model, so it runs
anywhere in under a minute. Stories keep the grouping each round
recorded (`sameStoryAs`; one vector per story stands in for the
embeddings rounds do not keep). Labels: the 324 of
`alignment/20261009T120000Z/labelled.json` and 60 more in
`emphasis/reserve-labels.json` - every reserve candidate those had left
out, labelled from title and link in a shuffled order, blind to any
score (Claude; not yet checked by a person). Reported per setting, and
for the weights before (0.51 / 0.15 / 0.21 / 0.13): the first twenty and
first ten of the group asked for, worth offering, clearly positive, not
worth offering, not an article; AUCs with bootstrap intervals; the topic
part saturating earlier; round by round and story by story, what the
chosen default changes. Run 2026-10-13:
`backend/data/evaluation/experiments/emphasis/20261013T075149Z/`.

Ten rounds (iter4 and the recheck, the set of the 2026-10-09 table
above), first twenty of each:

| Emphasis | Of the group | Worth offering or clearly positive | Worth offering, of the group | Clearly positive, of the group | Not worth offering | First ten: of the group |
|---|---|---|---|---|---|---|
| before | 184 | 164 | 154 | 62 | 36 | 94 |
| 0 | 174 | 167 | 150 | 61 | 33 | 89 |
| 0.3 | 187 | 162 | 154 | 61 | 38 | 94 |
| 0.5 | 192 | 155 | 150 | 53 | 45 | 98 |
| **0.6** | **194** | **152** | **150** | **53** | **48** | **100** |
| 0.7 | 194 | 140 | 139 | 46 | 60 | 100 |
| 1 | 195 | 137 | 136 | 52 | 63 | 97 |

All 25 rounds at 0.6: 478 of 500 of the group (454 before), first ten
248 of 250 (232), worth offering of the group 360 (367). The default is
0.6: the first ten all of the group asked for and the first twenty at
their plateau; higher loses stories worth offering with nothing gained.
The cost, from about 0.45, is the group's clearly positive stories (62 →
53), replaced by squarely on-topic hard news - an Ebola outbreak in
Health, AI policy in Science. Full topic marks at a fit of 0.03 instead of
0.10 gave some of those back and cost as much elsewhere; not adopted.
Re-run after changing `IMPACT`, `TOPIC_RANGE`, `GROUP_FIT` or the weights:
the numbers are for those exact values.

## topics24: a 24th topic for trends (2026-10-26, not adopted)

`uv run python -m src.evaluation.experiments topics24`
(`src/evaluation/trend_experiments.py`; needs `inference/`). The
trending lens's T3 (`docs/decisions/trends.md`): would `internet_culture`
("Internet Culture & Trends", in Culture, taking Entertainment's three
viral keywords) do harm? The rule was written before the run
(`data/evaluation/experiments/topics24/rule.md`): adopt if at most 2
labelled not-worth-offering candidates come back in, at most 2 worth
offering are newly left out, Culture's group-fit AUC falls by at most
0.02, and at most 3 stories of other groups newly fit Culture.

480 labelled candidates (117 of 6 Oct, 306 of 9 Oct, 57 of 13 Oct; labels
276/138/66, Claude's), each embedded once under the 23 topics and the 24:

| Check | Measured | Bound | Holds |
|---|---|---|---|
| Leak: back in, not worth offering | 1 | ≤ 2 | yes |
| Loss: newly left out, worth offering | 0 | ≤ 2 | yes |
| Fit: Culture group-fit AUC drop (0.9014 → 0.8785, 346 candidates) | 0.023 | ≤ 0.02 | **no** |
| Pull: other groups' stories newly fitting Culture | 13 | ≤ 3 | **no** |

**Not adopted.** The screen hardly moved (136 left out with 23 topics, 133
with 24), but the topic pulls stories by their mention of a platform, not
their subject: a new water-lily species found on Instagram, students who
saved school lunch, a hospital dog, two election polls and a phone launch
would newly fit a Culture round. Of the 23 whose nearest topic became
`internet_culture`, most were about platforms and celebrities: Meta, a
TikTok lawsuit, Zuckerberg, Celebrity Traitors, Shakira, a streamer's
fine. The definition stays in the experiment module so the run can be
repeated; `src/config/topics.py` keeps 23 topics. A narrower wording
would need a rule of its own, written before it is measured.

## topics_iptc: a topic classifier trained on MN-DS, in English and Spanish (2026-11-17, not adopted)

`cd inference && uv run python ../scripts/train_iptc_topics.py all --mnds
<train.jsonl> --cache <dir>` (MN-DS from Hugging Face's `textminr/mn-ds`;
about four hours on the dev laptop's CPU, most of it bge-m3; the cache
lives in `backend/data/cache/iptc_mnds/`, gitignored, because the first
run, in `/tmp`, was lost to a reboot). Asked for by the author: the
topics from a classifier trained on a published dataset, in both of the
app's languages. MN-DS (Petukhova & Fachada, *Data* 2023): 10,917 English
news articles, each labelled by hand with one of 17 IPTC first-level
topics; its Spanish half is the same articles translated by OPUS-MT,
since no hand-labelled bilingual set covers Environment. bge-m3 embeds
each article's title and first 80 words; logistic regression learns the
17 topics, and a table fixed before the run maps them to the five groups.
The rule (`data/evaluation/experiments/topics_iptc/rule.md`): adopt as
the group classifier if, on the app's 56 labelled articles, it gets at
least as many right as today's embedding classifier, and in neither
language more than 2 fewer.

On MN-DS's held-out fifth (2,111 articles in each language; trained on
the other 8,806 and their translations, C = 10 by 5-fold
cross-validation; `train.json`):

| | Accuracy, 17 topics | Macro-F1, 17 topics | Group accuracy |
|---|---|---|---|
| English | 0.760 | 0.765 | 0.825 |
| Spanish (translated) | 0.737 | 0.745 | 0.810 |

That is at the level of the paper's TF-IDF baseline (F1 0.774) and below
its DistilBERT (0.844), on a different split.

On the app's 56 labelled articles (`app.json`):

| | Articles | MN-DS classifier | Embedding classifier | Difference, 95% |
|---|---|---|---|---|
| All | 56 | 30 (0.54) | 46 (0.82) | −0.45 to −0.13 |
| English | 36 | 20 | 29 | −0.42 to −0.08 |
| Spanish | 20 | 10 | 17 | −0.65 to −0.05 |

**Not adopted:** it fails both conditions. The cause is the taxonomy,
not the language (Spanish is not worse than English beyond noise):

- **Research goes to science, whatever it is about.** 10 of its 26
  errors went to science and technology, 8 of them environment or health
  stories: two climate stories, data centres' batteries, a new dinosaur
  species, a brain marker years before dementia, zombie cells, breast
  cancer in Latin America, hormones and mood.
- **Constructive stories land in hard-news topics with no group.** 7 went
  to topics the table maps to none. A flood in Mozambique with no deaths
  and dengue in Florida went to disaster; Nairobi's libraries as civic
  hubs and a Roman temple went to religion.
- Each classifier got right 5 articles the other missed.

An article took 4.1 s at the median for its bge-m3 vector, on a CPU
shared with the Docker stack. The switch stays
(`topic_group_classifier: iptc`, default `embedding`), with the weights
in `backend/data/models/iptc_topics.npz` (66 KB), so the run can be
repeated. The 23 topics are unchanged. A different mapping table would
need a rule of its own, and the 56 articles cannot be both where a table
is tuned and where it is judged.

## trends: five trending rounds labelled blind (from 2026-10-26)

`uv run python -m src.evaluation.experiments trends run` (once a day),
then `trends report`. RQ1 with a second way in: does the trending lens
find constructive stories the topic rounds do not? The rule
(`data/evaluation/experiments/trends/rule.md`) was written before day 1.
Each day it makes a trending round and the day's topic rounds over all
five groups through the app's services, and writes the trending round's
first twenty to label with no scores, in a shuffled order. The report
gives precision of the first twenty, new stories (by link and by title
similarity with `inference/` up), the first twenties by signal, and the
funnel to chosen, admitted and published.

| Day | Labelled by | Worth offering | Clearly positive | New stories | Private subject |
|---|---|---|---|---|---|
| 2026-10-26 | Claude, blind | 12 of 20 | 5 | 12 | 5 |
| 2026-12-01 | Claude, blind | 5 of 20 | 0 | 5 | 4 |
| 2026-12-02 | Claude, blind | 2 of 20 | 0 | 2 | 3 |

Day 1: r/UpliftingNews 9 of its 10 worth offering; Upworthy 2 of 6; Google
Trends 1 of 4.

**Day 2 (`trends/days/2026-12-01/`, report `trends/20261201T101702Z/`) is
not day 1 again**, and the rule asks for one version of the code over the
five days:

- **r/UpliftingNews answered 404**, in the round and once more when asked
  by hand, so day 1's best signal is missing. Why is not known. Upworthy
  gave 3 of its 8 worth offering, Google Trends 2 of 8, Know Your Meme 0
  of 4.
- **The code changed in between**: a trending round keeps 20 at most
  (23 Nov), eighteen outlets were added and republishers are ranked lower
  (11 Nov), and what a person marks as not for us reorders a round (24 Nov).
- The labeller saw that the signal was missing, in the run's log, before
  labelling, but none of the round's scores.

Over the two days, 17 of the 40 were worth offering and none of the 17 was
in the same day's topic rounds (0.425 [0.25, 0.6] a day). That is past the
rule's bound of ten, which counts only over five days. No signal is
disabled either: Know Your Meme is at 100% not worth offering on 4
labelled, and the rule needs 10.

**Day 3 (`trends/days/2026-12-02/`, report `trends/20261202T140946Z/`)** ran
on day 2's code (nothing under selection, trends or the sources changed in
between). r/UpliftingNews answered 404 again. 2 of 20 were worth offering:
an 80-year-old who learned the guitar, and a non-speaking autistic boy's
first letter. Neither is clearly positive: the first is one family's video,
and the method the second credits (Spelling to Communicate) is disputed. Both
are private people's stories. Both are new, and both came
from Upworthy (2 of its 6). Google Trends gave none of its 13 (7 from the US,
6 from Spain): films leaving Netflix, college football, a corruption sentence.

- Over three days, **19 of 60** were worth offering and new, so the rule's
  bound of ten is already passed (it is judged over five days).
- **Both Google Trends signals are past the disabling line** on at least
  ten labelled: Spain 11 of 12 not worth offering, the US 11 of 13. Know
  Your Meme is at 5 of 5, short of ten.
- Nothing is decided before day 5. Two days to go
  (`docs/decisions/trends.md`, "Five trending rounds").

## Thresholds of the fact-check itself

Those belong to the harness, not here: `cli run --thresholds f.json` runs
any per-run threshold set (`docs/decisions/thresholds.md`) over a labelled
set, `--retrieval-only --label <name>` compares retrieval settings without
the LLM, and `cli report --compare` pairs two runs claim by claim.
