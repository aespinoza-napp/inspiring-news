# TODO

What is left, in order, as agreed on 2 Dec 2026. The roadmap page
(`docs/roadmap.md`, and its published copy) has each step in full. The draft
goes to the director around **10 Dec**; the thesis is submitted on **31 Dec**.

## Decided on 2 Dec

- **Step 11, admission against your choices: done.** The run of 2 Dec had 39
  picks, over the rule's floors (100 candidates, 20 picks); the starting point
  for the tuning is (0.30, 0.25). It is run again only if step 10's rounds
  come in (about 30 min, with a backend restart part way: see "Errors").
- **Step 10, the selection rounds: your sent rounds count.** You have 17 of
  20 (18 with the trending round of 2 Dec 15:12). The app's own AI selection
  was run on each after the fact, so each is a blind round (the AI never ran
  before you chose); then `experiments selection --backend
  http://127.0.0.1:8000`, committed: **blind, 18 rounds, precision 0.29
  [0.17, 0.41], recall 0.42 [0.24, 0.60], kappa 0.19 [0.04, 0.34]**
  (`selection/20261202T155432Z/`, `docs/experiments.md`). Caveats beside it:
  they are sends of 1-7, not five you would publish, and in a one-group round
  the AI proposes at most 2 (`AI_PICKS_PER_TOPIC`). The ten assisted rounds
  are still to do: **Let the AI choose** first, then record your 5, three
  groups a round.
- **Step 24: the public reader does not show the Devastating edition.** To
  build: `/reader` lists the Positive edition unless an operator asks, with a
  test.
- **Step 29: the guide states AVeriTeC's results with their ranges.** Done
  on 2 Dec in en/es/ca (`frontend/src/lib/readerText.ts`): gpt-oss-120b right
  on 18 of 40 balanced claims with the set's own evidence (45%, [30, 60])
  against 25% for always the same answer; the whole pipeline on the web only
  measured with the fallback 3B (11 to 15 of 40); 40 is small, and no version
  answers Conflicting. Left of step 29: checked articles in the app's one list,
  and a native read of the es/ca text (step 26).
- **Commit and push.** Done on 2 Dec.

## You

1. **Copy the Windows desktop's runs (step 15)**: `runs/manual-test` and
   `runs/manual-train`, into a separate folder, never over this laptop's
   `runs/` and never into git. Then say yes to the three settings (V5 on the
   22 Oct code `a4f9435`; `66034c5fea72` as the pipeline's evidence; the code's
   defaults for the joined set). Checked in under an hour, run overnight.
2. **Read the thesis (step 23)**, a chapter a day; chapter 7 and the abstract
   changed most.
3. **The ten assisted selection rounds (step 10)**, about 15 min each, three
   groups a round.
4. **Say "run day 4" on 3 Dec and "run day 5" on 4 Dec** (step 6). Looking
   over Claude's labels is optional.

Whenever there is time: the 603 pooled pages (step 17, 4 h); the live draft
(step 18); the app's decisions (For you and FALSE stories, a voice of its own
for Escuchar, "build it").

## Claude

- Step 24, as decided above, with its tests.
- 3 and 4 Dec: discovery and trends, days 4 and 5, labelled blind.
- 8 Dec: the third source check (`experiments sources`).
- After the assisted rounds: the selection report again.
- After the test half: its reports (step 16) and the results chapter (step 21).
- After day 5: the trends section (step 19) and the experiments' tables (step
  20); then the draft to the director.
- After 10 Dec: tuning on the train half (step 25); 15 Dec, the last source
  check; the final fixes and checks (steps 32-35).

## Errors still open

- **The dev backend runs out of memory on long `/enrich` runs.** Its memory
  grew from 185 to 446 MiB in 55 calls against `mem_limit: 512m`, and with
  `restart: no` it stays down when killed (2 Dec, admission). Restart it every
  ~50 new pages until the cause is found (`docker restart docker-backend-1`).
- **A Good News Network page redirects to itself without its cookies**, so the
  news preset retries it on every run while the AI keeps choosing it.
- **r/UpliftingNews answers 404 and Positive News 403** (discovery, trends).
