# The custom set's test half, in one sitting: results (3 Dec 2026)

The rules were written before the first claim (`protocol.md`). Code `de0e749`
with step 24's uncommitted files, which the harness does not import; thresholds
`479d8a495974`, the train half's of 30 Nov. Three claims of A were run alone
first, to check the setup, and the rest followed: A from 13:06 to 14:26, B to
14:38, C to 15:01, and D to 17:54. The laptop was in use the whole time (load 18 to
27 on 14 cores), so its seconds are not a benchmark.

## In short

- **The pipeline does not beat always answering TRUE here either.** 46 of the 70
  claims are labelled TRUE (65.7%). The pipeline got **41 (58.6% [47.1, 70.0])**,
  7.1 points under it [-15.7, +1.4].
- **Its search is worth a lot to this model.** With no evidence the same 3B gets
  24 right (34.3%): **-24.3 points [-38.6, -10.0]**. Alone, it calls 24 of the 46
  TRUE claims FALSE.
- **The annotator's own pages make it no more accurate** (40 right, -1.4
  [-14.3, +11.4]) **but more careful**: 12 confidently wrong answers instead of
  24, and right 75.0% of the times it commits against 63.1% (+11.9 [+0.5, +23.7]).
- **It rarely catches an altered claim**: 3 of 15 with its own search, and 3 of 15
  on the annotator's pages.
- **The larger reader is the better one by the rule** (D, the 9B on A's evidence):
  **48 right (68.6% [57.1, 78.6])** against 41, and 15 confidently wrong against 24.
  What it adds is altered claims, **11 of 15 against 3**; on the natural ones it is
  level (37 against 38). The accuracy difference still includes 0 (+10.0
  [-1.4, +21.4]).
- **It is the only one above always answering TRUE**, by 2 claims, which cannot be
  told from chance (+2.9 points [-11.4, +17.1]).
- **Nothing is adopted, and nothing was tuned on it.**

## The search (A)

| | |
|---|---|
| Claims finished | 70 of 70 on the first pass; the retry had nothing to do |
| Claims whose search failed | 0 (the rule allowed 7): the run stands |
| Model never reached, errors, invalid answers | 0 |
| **Queries that failed** | **12 of 210, in 11 claims** (10 of them the refutation query) |
| Sources given to the model | 1 to 5 a claim: 5 for 55 claims, 4 for 11, 3 for 1, 2 for 2, 1 for 1 |
| Reference link among the candidates / ranked / cited | 29.0% / 11.6% / 10.1% (69 claims with links) |
| Reference domain among the candidates / ranked / cited | 46.4% / 29.0% / 24.6% |

- **Every failed query was answered about something else** (its best result held
  0 to 33% of the query's words), and the DuckDuckGo fallback was challenged as a
  bot or did not connect. fact028 lost two of its three queries.
- **Two engines again**: among the saved sources, 197 name Yahoo and 163 Yandex,
  and six name any other.
- The figures are the train half's of 30 Nov, within a few points.

## Three evidence conditions, the same model and switches

`llama3.2:3b-bench` on the 70 claims. Intervals are 95% bootstrap intervals over
claims (10,000 resamples, seed 2026).

| | Always TRUE | B, no evidence | A, its own search | C, the annotator's pages |
|---|---|---|---|---|
| Run | | `d29f25af0031` | `ed5a1c8a3c37` | `e7eba4235bec` |
| Right of 70 | 46 | 24 | 41 | 40 |
| Accuracy | 65.7% | 34.3% [22.9, 45.7] | 58.6% [47.1, 70.0] | 57.1% [45.7, 68.6] |
| Macro-F1 | | 0.158 [0.108, 0.205] | 0.198 [0.149, 0.251] | 0.268 [0.192, 0.343] |
| Kappa against the labels | 0 | 0.039 [-0.084, 0.166] | 0.077 [-0.080, 0.249] | 0.256 [0.107, 0.411] |
| Accuracy when it answers | 65.7% | 40.7% [28.3, 53.4] | 63.1% [51.5, 74.6] | 75.0% [62.0, 87.0] |
| Confidently wrong | 24 | 35 | 24 | **12** |
| Answered TRUE / FALSE / UNVERIFIED | 70 / 0 / 0 | 20 / 39 / 11 | 55 / 10 / 5 | 41 / 7 / 22 |
| Natural claims right (of 55) | 46 | 15 | 38 | 37 |
| Altered claims right (of 15) | 0 | 9 | 3 | 3 |
| TRUE claims called FALSE (of 46) | 0 | 24 | 4 | 2 |
| Median seconds a claim | | 17.9 | 126.8 | 37.3 |

### Paired with A

| | B − A | C − A |
|---|---|---|
| Accuracy | **-24.3 pts [-38.6, -10.0]** | -1.4 pts [-14.3, +11.4] |
| Only A right / only this one right | 24 / 7 | 11 / 10 |
| Accuracy when it answers | **-22.4 pts [-38.3, -5.8]** | **+11.9 pts [+0.5, +23.7]** |
| Claims given a definite verdict | -8.6 pts [-18.6, +1.4] | **-24.3 pts [-35.7, -12.9]** |
| Kappa | -0.038 [-0.201, +0.133] | +0.178 [-0.042, +0.385] |
| Macro-F1 | -0.041 [-0.101, +0.021] | +0.069 [-0.019, +0.155] |

In bold, the intervals that exclude 0. There are ten, with no correction for
testing that many, so one just clear of 0 (+0.5) is weak evidence.

- **B's nine altered claims are not skill.** It answered FALSE to 39 of 70 claims.
- **C had no page at all for 12 claims**: none of their links could be read that
  day, and a claim with nothing to read is UNVERIFIED. They count as C's mistakes
  unless that is their label. On the 58 claims it could read it got 37 right.
- **Three of A's answers came from no model**: the rule that one changed detail in
  a copied sentence is FALSE. One caught an altered claim (fact160), one
  answered FALSE to a MISLEADING claim (fact001), and one was wrong: it read
  "patient" against "took place" as a changed detail in a TRUE claim (fact095).

## D, the 9B on A's evidence

`qwen3.5:9b-bench`, thinking off, replaying A (`2018eb3b7d8f`). It read the same
sources in the same order for all 70 claims (checked claim by claim). No call
failed and no answer was invalid.

| | A, `llama3.2:3b-bench` | D, `qwen3.5:9b-bench` | D − A, paired |
|---|---|---|---|
| Right of 70 | 41 | **48** | 5 only A / 12 only D |
| Accuracy | 58.6% [47.1, 70.0] | 68.6% [57.1, 78.6] | +10.0 pts [-1.4, +21.4] |
| Macro-F1 | 0.198 [0.149, 0.251] | 0.352 [0.264, 0.434] | **+0.154 [+0.061, +0.243]** |
| Kappa against the labels | 0.077 [-0.080, 0.249] | 0.411 [0.221, 0.590] | **+0.334 [+0.126, +0.535]** |
| Accuracy when it answers | 63.1% [51.5, 74.6] | 75.4% [64.1, 85.9] | **+12.3 pts [+2.1, +22.8]** |
| Confidently wrong | 24 | **15** | **-12.9 pts [-22.9, -2.9]** |
| Answered TRUE / FALSE / UNVERIFIED | 55 / 10 / 5 | 43 / 18 / 9 | |
| Natural claims right (of 55) | 38 | 37 | |
| Altered claims right (of 15) | 3 | **11** | |
| TRUE claims called FALSE (of 46) | 4 | 5 | |
| Median model call | 10.8 s | 27.5 s | |

**By the rule of 22 Oct it is better**: its accuracy is at least A's and its
confidently wrong answers are fewer. On this CPU that decides no default: a claim's
model time doubles (60 s to 125 s at the median). It says which reader to prefer
where there is a faster endpoint.

## What it says

1. **The reader is the limit, more than the search.** On the same sources a larger
   model gets 7 more claims right; the annotator's pages give the small one none.
2. **The 3B's accuracy is mostly the labels' shape.** It answers TRUE to 55 of 70
   where 46 are TRUE, and its kappa cannot be told from 0. The 9B's can.
3. **Asking about one source at a time does not stop a capable model catching a
   changed detail.** That was V5's question: the 9B catches 11 of the 15 and calls
   5 TRUE claims FALSE, where the 3B catches 3 and calls 4.
4. **Nobody should read 68.6% as how often the system is right on real news**, for
   the reasons below.

## What it cannot say

- **This half has been read before**, on 19, 20 and 22 Oct, and the per-source
  verifier was adopted partly on it. Its figures do not compare with those runs:
  the search, the engines, the independence check and the web all changed.
- **No label is reviewed**: 35 of the 55 natural claims here are the AI pass's.
- **Every FALSE claim is an altered one**, a real sentence with a detail changed.
  D's whole gain is on those 15, so it overstates what a reader would see.
- **No date cutoff applies.** 31 claims of A and 33 of D cite a source newer than
  the claim. Without them A is right on 51.3% of 39 and D on 64.9% of 37: different
  claims, so the two do not compare.
- **It is one search, on one day, mostly from two engines.** The same pipeline
  searched twice has differed by 6 to 9 points on the train half.
- **The harness searches less than the app does**: its claims carry no figures.

## How it differs from the plan

It does not. The four runs, their order and their settings are the protocol's, and A
was searched once.

Reports: `data/evaluation/reports/manual-test/`, in `llama3.2-3b-bench/`
(`ed5a1c8a3c37` A, `d29f25af0031` B, `e7eba4235bec` C) and
`qwen3.5-9b-bench/2018eb3b7d8f/` (D). The runs and their evidence are in
`data/evaluation/runs/`, which is not in git: they exist only on this machine.
