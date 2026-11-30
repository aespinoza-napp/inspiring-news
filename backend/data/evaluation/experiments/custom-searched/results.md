# The custom set's train half, searched again: results (30 Nov 2026)

**These figures are from after the 3 Nov search fix and the 23 Nov engines.**
They are from the train half only: the test half was not run, read or reported.
The rules were written before the first claim (`protocol.md`).

Run on 30 Nov: three claims first, to check the setup, then the other 66 from
09:03 to 09:57; the Groq replays from 09:57 to 10:46. Code `4946ccd`,
thresholds `479d8a495974`
(`data/evaluation/thresholds/code_defaults_2026-11-30.json`: every code default,
written out).

## In short

- **No model beats always answering TRUE.** 45 of the 69 claims are labelled
  TRUE, so always answering TRUE gets **65.2%** (kappa 0). The four models get
  46-54%.
- **No model's accuracy can be told apart from another's.** Every Groq model's
  paired difference from the 3B has an interval that includes 0.
- **They are wrong in different ways.** The 3B answers TRUE for 48 claims and
  catches 4 of the 15 FALSE ones. The Groq models catch 9-12, and get fewer of
  the natural claims right (23 of 54 each, against 33).
- **Nothing is adopted.** No default changes and no model is chosen.

## The search

| | |
|---|---|
| Claims finished | 69 of 69, all on the first pass; the retry had nothing to do |
| Claims whose search failed | 0 (the rule allowed 7): the run stands |
| Model never reached, errors, invalid answers | 0 |
| **Queries that failed** | **9 of 207, in 9 claims** (195 answered by SearXNG, 3 from its cache) |
| Sources given to the model | 1 to 5 a claim: 5 for 50 claims, 4 for 9, 3 for 4, 2 for 3, 1 for 3 |
| Reference link among the candidates / ranked / cited by the 3B | 29.8% / 7.5% / 6.0% (67 claims with links) |
| Reference domain among the candidates / ranked / cited by the 3B | 50.7% / 29.8% / 20.9% |

- **All nine failed queries were the refutation query**, the one that looks for
  evidence against a claim. SearXNG's answer was about something else (its best
  result held 0-33% of the query's words, under the 35% the 3 Nov rule asks
  for), and the DuckDuckGo fallback did not rescue it. The nine claims kept 1 to
  5 sources from their other two queries: fact010, fact011, fact064, fact106,
  fact123, fact124, fact144, fact154 and fact165.
- **Almost everything came from two engines.** Among the saved sources, kept or
  rejected, 195 name Yahoo and 172 Yandex (one can name both), and arXiv and
  Crossref one each. In the test search beforehand, DuckDuckGo asked for a
  CAPTCHA, PrivacyWall and arXiv answered "too many requests" and PubMed timed
  out. During the run, DuckDuckGo's direct fallback was challenged as a bot
  three times.

## The models, on the same evidence

Every model judged the same 307 sources, in the same order, for all 69 claims
(checked claim by claim). Intervals are 95% bootstrap intervals over claims
(10,000 resamples, seed 2026).

| | Always TRUE | `llama3.2:3b-bench` | `gpt-oss-120b` | `gpt-oss-20b` | `qwen3.8-27b` |
|---|---|---|---|---|---|
| Run | | `1cefe7880828` | `b5ae87e20ab4` | `751acd380dde` | `ade51b805f03` |
| Right of 69 | 45 | 37 | 33 | 32 | 35 |
| Accuracy | 65.2% | 53.6% [42.0, 65.2] | 47.8% [36.2, 59.4] | 46.4% [34.8, 58.0] | 50.7% [39.1, 62.3] |
| Macro-F1 | | 0.254 [0.185, 0.320] | 0.327 [0.250, 0.397] | 0.286 [0.217, 0.346] | 0.360 [0.263, 0.451] |
| Kappa against the labels | 0 | 0.071 [-0.090, 0.239] | 0.219 [0.070, 0.363] | 0.170 [0.027, 0.314] | 0.291 [0.165, 0.427] |
| Accuracy when it answers | 65.2% | 62.7% [50.0, 75.0] | 74.4% [61.0, 87.0] | 66.7% [53.1, 79.5] | 59.6% [46.0, 72.7] |
| Confidently wrong | 24 | 22 | **11** | 16 | 21 |
| Answered TRUE / FALSE / UNVERIFIED | 69 / 0 / 0 | 48 / 11 / 10 | 26 / 17 / 26 | 28 / 20 / 21 | 19 / 33 / 17 |
| Natural claims right (of 54) | 45 | 33 | 23 | 23 | 23 |
| Altered claims right (of 15) | 0 | 4 | 10 | 9 | 12 |
| TRUE claims called FALSE (of 45) | 0 | 4 | 4 | 7 | **16** |
| Claims citing a source newer than the claim | | 23 | 14 | 16 | 19 |

"Confidently wrong" is a definite verdict that does not match the label;
"accuracy when it answers" leaves out UNVERIFIED. **The 15 altered claims are
all the FALSE claims there are**: every natural claim is labelled TRUE (45),
UNVERIFIED (6) or PARTIALLY_TRUE (3).

### Each Groq model against the 3B, paired

| | `gpt-oss-120b` | `gpt-oss-20b` | `qwen3.8-27b` |
|---|---|---|---|
| Accuracy | -5.8 pts [-20.3, +8.7] | -7.2 pts [-21.7, +7.2] | -2.9 pts [-18.8, +13.0] |
| Only the 3B right / only this one right | 14 / 10 | 15 / 10 | 16 / 14 |
| Kappa | +0.148 [-0.025, +0.323] | +0.099 [-0.089, +0.288] | **+0.220 [+0.031, +0.409]** |
| Macro-F1 | +0.072 [-0.010, +0.158] | +0.032 [-0.053, +0.115] | +0.106 [-0.006, +0.215] |
| Claims given a definite verdict | **-23.2 pts [-36.2, -10.1]** | **-15.9 pts [-29.0, -2.9]** | -10.1 pts [-23.2, +1.4] |
| Accuracy when it answers | +11.7 pts [-2.7, +26.5] | +4.0 pts [-11.0, +18.9] | -3.1 pts [-20.5, +14.6] |

In bold, the intervals that exclude 0. There are fifteen, with no correction for
testing that many, so one just clear of 0 is weak evidence.

### Time and cost

| | `llama3.2:3b-bench` | `gpt-oss-120b` | `gpt-oss-20b` | `qwen3.8-27b` |
|---|---|---|---|---|
| Median model call | 7.2 s | 0.52 s | 0.34 s | 0.29 s |
| Model calls (failed) | 297 (1) | 325 (28) | 321 (24) | 378 (81) |
| Paid plan, per 100 claims | local | $0.059 | $0.029 | $0.204 |

- The Groq runs used the free plan; the costs are what the paid plan would
  charge, at the prices of 29 Oct. No daily limit was reached.
- Nearly all of Groq's failed calls were a minute's limit, waited out (26, 24
  and 81 waits). `gpt-oss-120b` also had one call refused with a 400 error.
- A whole claim took the 3B 94.4 s at the median, search included, two claims at
  once. The replays did not search and ran one claim at a time, so their
  whole-claim times do not compare with it.

## What it says

1. **Accuracy rewards answering TRUE here.** The 3B has the highest accuracy of
   the four and a kappa whose interval includes 0: its agreement with the labels
   cannot be told from chance. The three Groq models' kappas are above 0.
2. **`gpt-oss-120b` makes the fewest confident mistakes** (11, against 16-22).
   It also answers less often: 26 claims are UNVERIFIED.
3. **`qwen3.8-27b` has the highest kappa, and the only paired kappa difference
   from the 3B whose interval excludes 0.** It also calls 16 of the 45 TRUE
   claims FALSE, against 4-7 for the others. In a newsroom that would turn away
   good stories.
4. **How well the models catch FALSE claims is shown only on altered ones.**
   The set holds no natural FALSE claim. Altered claims were made by editing
   real sentences, so a detector of edited sentences looks better here than it
   would in the wild.

## Beside the earlier benchmarks

For context only. **None of these can be subtracted from the figures above.**

- **The last full search of this half** (29 Oct, `cc053417c0cb`, the same 3B):
  33 right, 47.8% of the 69, or 52.4% of the 63 it scored. The search fix, the
  engines, the independence check and the web have all changed since. Today's
  53.6% **does not show that the fix raised accuracy**.
- **The Groq models on this half before** (23 Nov): the first 20 claims only, on
  the 29 Oct evidence with that day's switches: 50%, 45% and 25%, in the order
  120b, 20b and qwen.
- **AVeriTeC, 26 Nov** (`experiments/verifier/averitec-balanced.md`): 40 claims,
  ten per label, on fixed evidence. The 3B got 10 right, the 120b 18, the 20b
  18 and qwen 16, with kappas of 0.000, 0.267, 0.267 and 0.200. There the 120b
  and the 20b beat the 3B on accuracy, and here they do not. One visible
  difference is the labels: balanced there, 65% TRUE here. The claims and the
  evidence differ as well, so this does not say which of them is the cause.

## What it cannot say

- **No figure is final.** 108 of the whole set's 139 labels are the AI pass's,
  and none has been reviewed.
- **No date cutoff applies.** Between 14 and 23 claims, depending on the model,
  cite a source newer than the claim. Without its own flagged claims, each
  model's accuracy is 52.2% (3B, 46 claims), 49.1% (120b, 55), 47.2% (20b, 53)
  and 52.0% (qwen, 50). Those are different claims for each model, so these four
  figures do not compare with each other.
- **It is one search, on one day, mostly from two engines.** The same pipeline
  searched twice has differed by 6-9 points on this half.
- **The harness searches less than the app does**: its claims carry no figures
  (`protocol.md`).
- **The limit on failed searches counts claims, not queries.** It does not see a
  claim that lost only its refutation query, as nine did here.

## How it differs from the plan

- `scripts/bench_groq.sh` does not pass `--corpus none`, so the replays copied
  this machine's corpus (1 article). It changed nothing: a replay takes its
  candidates from the first run, and the sources judged are identical.
- Nothing else. The first three claims, run alone, were part of the same run, as
  planned.

Reports: `data/evaluation/reports/manual-train/`, in `llama3.2-3b-bench/1cefe7880828/`,
`openai-gpt-oss-120b/b5ae87e20ab4/`, `openai-gpt-oss-20b/751acd380dde/` and
`qwen-qwen3.8-27b/ade51b805f03/`. The runs and their evidence are in
`data/evaluation/runs/`, which is not in git: they exist only on this machine.
