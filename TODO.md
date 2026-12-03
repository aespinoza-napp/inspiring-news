# TODO

What is left, in order, as of the evening of 3 Dec 2026. The roadmap
(`docs/roadmap.md`) has each step in full. The draft goes to the director
around **10 Dec**; the thesis is submitted on **31 Dec**.

## You, now

1. **Say "run day 4"**, then **"run day 5"** the day after (step 6, discovery and
   trends). About an hour each, labels and write-up included; Claude labels them
   blind. Three of the five days are done. Day 4 was due on 3 Dec and had not been
   run when this was written: the days are one a day, so a day later is a day
   later, not a lost one.
2. **Say yes to running the AI on the two rounds you sent on 3 Dec**
   (`4b641d4f89864071`, `ccdcfed770e341e6`). Both are blind, and the comparison
   goes from 18 rounds to 20, in the thesis too. Do not press "Let the AI choose"
   before sending a round you want counted.
3. **Rebuild the app's backend and frontend images**, so the running app has step
   24 (check `df -h /` first). Until then your Docker stack shows the old reader.
4. **Read the thesis (step 23)**, a chapter a day. On 3 Dec these changed: RQ2's
   last table (7.3), RQ3 (7.4), the discussion (7.8), the unchecked edition (8.2),
   the answers and the future work (9) and the abstract. **Compile it**: this
   laptop has no LaTeX, so only its braces, tables and references were checked.

## You, for the thesis

The gaps only you can fill (`\pending` in `docs/final_document/`):

- **The budget (chapter 3):** each role's hourly cost with its source, the laptop's
  price, then the total.
- **The dates (chapter 3):** the follow-up milestone, the delivery and the defence;
  how often you met the director.
- **The personal parts:** your own rewrite of the abstract, the final remarks, and
  the acknowledgements if you want them.
- **Two discovery rounds labelled by you**, so RQ1's ranking is measured against a
  person and not only against Claude's labels.

## You, whenever there is time

- The 603 pooled pages (step 17, 4 h): without them, RQ2 has no pooled precision or
  recall for the three ways of searching.
- The live draft (step 18).
- The app's decisions: what For you does with topics and with stories marked FALSE,
  a voice of its own for Escuchar, and "build it" for the mobile app.
- People: a native read of the Spanish and Catalan reader, five readers trying it,
  and a screen-reader check (steps 26-28).
- The test suite on Windows (step 34).

## Claude

- **On your word:** days 4 and 5, and the two rounds (above).
- **8 Dec: the third source check; 15 Dec: the fourth and last.** They must be a
  week apart, so neither can be brought forward. With the stack up, from
  `backend/`: `uv run python -m src.evaluation.experiments sources`. Then
  `docs/experiments.md`, the roadmap's "source health" box and chapter 7's
  "The sources, week by week". One is scheduled for 8 Dec at 10:17, but only
  inside the session of 3 Dec: if that is closed, ask for it.
- **After day 5:** the trends section (step 19), the experiments' tables (step 20)
  and the status of each objective (chapter 9); then the draft to the director.
- **After 10 Dec:** tuning on the train half only (step 25; the test half is not to
  be run again), then the final fixes and checks (steps 32-35).
- Checked articles in the app's one list (step 29).
- Still without a number in the thesis: admission's own time with one ingestion
  round end to end, and the map's frames a second on an idle machine.

## After the thesis: iterating on what people decide

The AI's choice of stories is compared with a person's **blind only**: the person
chooses first, and the AI never sees the choice. It is what the AI is improved
against, as journalists and users decide more. Every pick, rejection and reason is
already kept (`lake/judgements/`). One thing is changed at a time, tried on the
rounds already decided, and judged only on blind rounds decided afterwards.
`docs/decisions/selection.md`, "Iterating on what people decide".

## Done on 2 and 3 Dec

- **Step 24, the public reader shows the Positive edition only** (3 Dec), with
  its tests. An operator still reads the Devastating one, behind the site's
  password (`docs/decisions/editions.md`, "The public reader").
- **The test half, its reports and its place in chapter 7** (steps 15, 16 and 21,
  3 Dec), 70 claims: the 3B got 24 right with no evidence, **41 with its own
  search** and 40 on the annotator's pages. The 9B on the same search got **48**,
  and always answering TRUE gets 46. Nothing was adopted: the 9B doubles a claim's
  model time on this CPU (`backend/data/evaluation/experiments/test-half/`).
- **The Windows desktop's runs: dropped** (3 Dec). Its folders cannot be reached
  from here, and its two replays are out of the plan.
- **Step 10, the AI against you, on 18 blind rounds** (2 Dec): precision 0.29
  [0.17, 0.41], recall 0.42 [0.24, 0.60], kappa 0.19 [0.04, 0.34]. They are sends
  of 1 to 7 stories, not five you would publish, and in a one-group round the AI
  proposes at most 2. **The ten assisted rounds are dropped** (3 Dec): blind on
  both sides is the fair comparison. The thesis says so.
- **Step 11, admission against your choices** (2 Dec): 39 picks, over the rule's
  floors; the starting point for the tuning is (0.30, 0.25).
- **Step 29, the guide states AVeriTeC's results with their ranges** (2 Dec).

## Errors still open

- **The dev backend runs out of memory on long `/enrich` runs.** Its memory
  grew from 185 to 446 MiB in 55 calls against `mem_limit: 512m`, and with
  `restart: no` it stays down when killed (2 Dec, admission). Restart it every
  ~50 new pages until the cause is found (`docker restart docker-backend-1`).
- **A wrong figure can pass both of a draft's checks.** In the live draft of 1 Dec
  (`4b8c04b0f30acc5e`) the figure check and MiniCheck both let one through, so a
  draft is read by a person before it is published.
- **The "one changed detail is FALSE" rule can be wrong.** On the test half it read
  "patient" against "took place" as a changed detail and called a TRUE claim FALSE
  (fact095). Not to be fixed from the test half: look for the same on the train half.
- **A Good News Network page redirects to itself without its cookies**, so the
  news preset retries it on every run while the AI keeps choosing it.
- **r/UpliftingNews answers 404 and Positive News 403** (discovery, trends).
