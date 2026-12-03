# manual-test · llama3.2:3b-bench · the annotator's evidence (oracle)

Run `e7eba4235bec` · provider `localhost:11434` · harness v1 · thresholds `479d8a495974` · corpus `none` (0 points)

Dataset sha256 `1ea9a8b72ec3`, 70 rows; 70 run, 0 not run. Commits: `de0e7495fb9f`

Intervals: percentile 95% bootstrap over claims, 10000 resamples, seed 2026.

## Headline

| Scored claims | All | Without leak flags |
|---|---|---|
| Claims | 70 | 69 |
| Accuracy | 57.1% [45.7%, 68.6%] | 56.5% [44.9%, 68.1%] |
| Macro-F1 (gold classes) | 0.268 [0.192, 0.343] | 0.267 [0.190, 0.341] |
| Coverage (not UNVERIFIED) | 68.6% [57.1%, 78.6%] | 68.1% [56.5%, 79.7%] |
| Selective accuracy | 75.0% [62.0%, 87.0%] | 74.5% [61.7%, 86.4%] |
| Cohen's kappa vs gold | 0.256 [0.107, 0.411] | 0.252 [0.107, 0.402] |

## What was set apart

Never in the error rate: each would measure an outage, not the pipeline.

| Outcome | Claims | Ids |
|---|---|---|
| error | 0 |  |
| searchUnavailable | 0 |  |
| llmUnreachable | 0 |  |
| scored | 70 |  |

| Flag | Flagged | Clear | Undetermined / n.a. | Ids |
|---|---|---|---|---|
| temporalLeak (cited source newer than the claim) | 1 | 69 | 0 | fact079 |
| verdictLeak (a ranked source is the fact-checker's own site) | 0 | 0 | 70 |  |

Ranked but uncited sources newer than the claim: 1 over 1 claims (counted, not flagged). Invalid model output (scored as UNVERIFIED): 0.

## Per class (all scored claims)

| Class | Precision | Recall | F1 | Support | Predicted |
|---|---|---|---|---|---|
| TRUE | 80.5% | 71.7% | 0.759 | 46 | 41 |
| PARTIALLY_TRUE | n/a | 0.0% | 0.000 | 4 | 0 |
| MISLEADING | n/a | 0.0% | 0.000 | 1 | 0 |
| FALSE | 42.9% | 20.0% | 0.273 | 15 | 7 |
| UNVERIFIED | 18.2% | 100.0% | 0.308 | 4 | 22 |

Macro-F1 averages over the classes with gold support: TRUE, PARTIALLY_TRUE, MISLEADING, FALSE, UNVERIFIED.

## Confusion matrix (gold rows, predicted columns)

| gold \ predicted | TRUE | PARTIALLY_TRUE | MISLEADING | FALSE | UNVERIFIED |
|---|---|---|---|---|---|
| TRUE | 33 | 0 | 0 | 2 | 11 |
| PARTIALLY_TRUE | 2 | 0 | 0 | 1 | 1 |
| MISLEADING | 0 | 0 | 0 | 1 | 0 |
| FALSE | 6 | 0 | 0 | 3 | 6 |
| UNVERIFIED | 0 | 0 | 0 | 0 | 4 |

## By language

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| en | 47 | 55.3% [40.4%, 70.2%] | 0.363 | 57.4% | 81.5% |
| es | 23 | 60.9% [39.1%, 78.3%] | 0.206 | 91.3% | 66.7% |

## By topicGroup

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| culture | 11 | 54.5% [27.3%, 81.8%] | 0.389 | 72.7% | 75.0% |
| environment | 18 | 61.1% [38.9%, 83.3%] | 0.407 | 66.7% | 75.0% |
| health | 16 | 62.5% [37.5%, 87.5%] | 0.267 | 81.2% | 76.9% |
| science | 16 | 62.5% [37.5%, 87.5%] | 0.396 | 62.5% | 90.0% |
| society | 9 | 33.3% [0.0%, 66.7%] | 0.225 | 55.6% | 40.0% |

## By claimType

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| factual | 44 | 56.8% [40.9%, 70.5%] | 0.331 | 70.5% | 74.2% |
| interpretive | 2 | 100.0% [100.0%, 100.0%] | 1.000 | 50.0% | 100.0% |
| numerical | 24 | 54.2% [33.3%, 75.0%] | 0.301 | 66.7% | 75.0% |

## By sourceTier

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| press_release | 3 | 33.3% [0.0%, 100.0%] | 0.167 | 0.0% | n/a |
| primary | 37 | 59.5% [43.2%, 75.7%] | 0.280 | 78.4% | 72.4% |
| reference_media | 30 | 56.7% [40.0%, 73.3%] | 0.274 | 63.3% | 78.9% |

## By origin

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| mutated | 15 | 20.0% [0.0%, 40.0%] | 0.333 | 60.0% | 33.3% |
| natural | 55 | 67.3% [54.5%, 80.0%] | 0.304 | 70.9% | 84.6% |

## Evidence

No search: each claim was judged on the pages at its own reference links (FactChecker.check_against), every readable one kept, no pertinence gate. A claim with no link, or none readable, reached the model with no evidence and is UNVERIFIED.

## Stage attribution

30 wrong verdict(s) among the scored claims, each given the stage that made it (docs/decisions/evaluation.md §Stage attribution): aggregation when the model's own verdict was gold, else the first of retrieval, ranking, reasoning. Claims set apart above are never attributed.

| Stage | Trace only (n=30) |
|---|---|
| retrieval | 9 (30.0%) |
| ranking | 0 (0.0%) |
| reasoning | 21 (70.0%) |
| aggregation | 0 (0.0%) |

Trace only: retrieval (fact013, fact017, fact024, fact030, fact047, fact052, fact055, fact150, fact175); reasoning (fact001, fact002, fact007, fact034, fact046, fact057, fact058, fact075, fact119, fact121, fact148, fact149, fact152, fact155, fact160, fact161, fact166, fact168, fact170, fact173, fact177).

No reference column: an oracle run's evidence is the annotator's own links, so "found the reference" holds by construction. Retrieval here means none of the claim's links could be read.

## Journalist effort

Over 70 scored claims (docs/decisions/evaluation.md §Journalist effort).

| | Claims | Share [95% CI] |
|---|---|---|
| Usable without re-checking (gold, definitive, a cited source with a stance, no leak flag) | 35 | 50.0% [38.6, 61.4] |
| Confidently wrong (definitive, not gold) | 12 | 17.1% [8.6, 25.7] |

Right and definitive but citing no source with a stance: 0 (not usable: a person must still look).

No effort estimate: pass `--minutes-per-fact`, a person's median minutes per fact (the labeller's `stats` printed it until it was removed on 2026-11-17).

## Response time

Seconds per stage over the 70 scored claims, from the pipeline's own events. The model's span includes waiting for the LLM permit; the call latency under Cost is the answer time alone. A response time compares only between runs made alone on the machine.

| Stage | Claims | Median | p90 | Max | Share of the time |
|---|---|---|---|---|---|
| Entities of the claim | 70 | 2.8 | 6.2 | 9.1 | 8.0% |
| Evidence retrieval | 0 | n/a | n/a | n/a | 0.0% |
| of which: the web search, every query | 0 | n/a | n/a | n/a | 0.0% |
| of which: the page fetches | 0 | n/a | n/a | n/a | 0.0% |
| Ranking | 0 | n/a | n/a | n/a | 0.0% |
| The model's verdict (with its wait for a permit) | 57 | 27.6 | 49.6 | 91.2 | 63.2% |
| of which: waiting for the model (another claim's call) | 0 | n/a | n/a | n/a | 0.0% |
| of which: the model's call itself | 0 | n/a | n/a | n/a | 0.0% |
| Second look, where taken | 0 | n/a | n/a | n/a | 0.0% |
| Whole claim | 70 | 37.3 | 69.7 | 121.8 |  |

## Cost, latency and tokens

|  | Value |
|---|---|
| LLM calls (failed) | 103 (0) |
| Claims the model was not asked about | 13 |
| Prompt / completion tokens | 47587 / 4235 |
| Tokens per claim asked (prompt / completion) | 834.9 / 74.3 |
| Calls with no usage reported | 0 |
| LLM call latency, median / p90 / max (s) | 12.104 / 22.325 / 48.521 |
| Claim latency, median / p90 (s) | 37.299 / 69.708 |
| Completion tokens per second | 3.1 |
| Cost | n/a (no price given, or tokens unknown) |

## Paired comparison

Baseline A: `llama3.2:3b-bench` (`ed5a1c8a3c37`, localhost:11434); candidate B: this run. Paired over the 70 claims both scored; 0 set apart on either side, 0 only in A, 0 only in B.

| Statistic | A | B | B − A | 95% CI of B − A |
|---|---|---|---|---|
| accuracy | 58.6% | 57.1% | -1.4 pts | [-14.3 pts, +11.4 pts] |
| macroF1 | 0.198 | 0.268 | +0.069 | [-0.019, +0.155] |
| coverage | 92.9% | 68.6% | -24.3 pts | [-35.7 pts, -12.9 pts] |
| selectiveAccuracy | 63.1% | 75.0% | +11.9 pts | [+0.5 pts, +23.7 pts] |
| kappa | 0.077 | 0.256 | +0.178 | [-0.042, +0.385] |

Only A right: 11; only B right: 10. An interval that excludes 0 is a difference the resampling cannot explain away.

### Retrieval: B − A

Paired over 70 claims both searched (0 only in the baseline, 0 only in the candidate).

| Metric | Pairs | Baseline | Candidate | Difference [95% CI] | Only A / only B |
|---|---|---|---|---|---|
| Reference link among candidates | 69 | 29.0% | 84.1% | +55.1 pts [+42.0 pts, +68.1 pts] | 2 / 40 |
| Reference link among ranked evidence | 69 | 11.6% | 84.1% | +72.5 pts [+60.9 pts, +84.1 pts] | 1 / 51 |
| Reference link among cited evidence | 69 | 10.1% | 76.8% | +66.7 pts [+53.6 pts, +79.7 pts] | 3 / 49 |
| Reference domain among candidates | 69 | 46.4% | 84.1% | +37.7 pts [+23.2 pts, +52.2 pts] | 5 / 31 |
| Reference domain among ranked evidence | 69 | 29.0% | 84.1% | +55.1 pts [+40.6 pts, +69.6 pts] | 4 / 42 |
| Reference domain among cited evidence | 69 | 24.6% | 76.8% | +52.2 pts [+36.2 pts, +66.7 pts] | 6 / 42 |
| Link MRR (ranked) | 69 | 7.4% | 84.1% | +76.6 pts [+66.3 pts, +86.3 pts] | 1 / 54 |
| Domain MRR (ranked) | 69 | 17.6% | 84.1% | +66.5 pts [+53.7 pts, +78.0 pts] | 4 / 52 |
| Claims with any ranked evidence | 70 | 100.0% | 82.9% | -17.1 pts [-25.7 pts, -8.6 pts] |  |
| Candidates per claim | 70 | 20.21 | 1.49 | -18.73 [-19.63, -17.80] |  |
| Ranked sources per claim | 70 | 4.67 | 1.49 | -3.19 [-3.46, -2.90] |  |
| Share cut at ranking (gate, cap) | 58 | 1.0% | 0.0% | -1.0 pts [-3.1 pts, +0.0 pts] |  |
| Distinct domains among ranked | 70 | 4.67 | 1.44 | -3.23 [-3.50, -2.94] |  |
| Ranked from rated domains | 58 | 6.6% | 7.8% | +1.1 pts [-3.7 pts, +6.6 pts] |  |
| Ranked from the internal corpus | 58 | 0.0% | 0.0% | +0.0 pts [+0.0 pts, +0.0 pts] |  |
