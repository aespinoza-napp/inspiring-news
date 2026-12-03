# manual-test · llama3.2:3b-bench · no evidence (closed book)

Run `d29f25af0031` · provider `localhost:11434` · harness v1 · thresholds `479d8a495974` · corpus `none` (0 points)

Dataset sha256 `1ea9a8b72ec3`, 70 rows; 70 run, 0 not run. Commits: `de0e7495fb9f`

Intervals: percentile 95% bootstrap over claims, 10000 resamples, seed 2026.

## Headline

| Scored claims | All | Without leak flags |
|---|---|---|
| Claims | 70 | 70 |
| Accuracy | 34.3% [22.9%, 45.7%] | 34.3% [22.9%, 45.7%] |
| Macro-F1 (gold classes) | 0.158 [0.108, 0.205] | 0.158 [0.108, 0.205] |
| Coverage (not UNVERIFIED) | 84.3% [75.7%, 92.9%] | 84.3% [75.7%, 92.9%] |
| Selective accuracy | 40.7% [28.3%, 53.4%] | 40.7% [28.3%, 53.4%] |
| Cohen's kappa vs gold | 0.039 [-0.084, 0.166] | 0.039 [-0.084, 0.166] |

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
| temporalLeak (cited source newer than the claim) | 0 | 70 | 0 |  |
| verdictLeak (a ranked source is the fact-checker's own site) | 0 | 0 | 70 |  |

Ranked but uncited sources newer than the claim: 0 over 0 claims (counted, not flagged). Invalid model output (scored as UNVERIFIED): 0.

## Per class (all scored claims)

| Class | Precision | Recall | F1 | Support | Predicted |
|---|---|---|---|---|---|
| TRUE | 75.0% | 32.6% | 0.455 | 46 | 20 |
| PARTIALLY_TRUE | n/a | 0.0% | 0.000 | 4 | 0 |
| MISLEADING | n/a | 0.0% | 0.000 | 1 | 0 |
| FALSE | 23.1% | 60.0% | 0.333 | 15 | 39 |
| UNVERIFIED | 0.0% | 0.0% | 0.000 | 4 | 11 |

Macro-F1 averages over the classes with gold support: TRUE, PARTIALLY_TRUE, MISLEADING, FALSE, UNVERIFIED.

## Confusion matrix (gold rows, predicted columns)

| gold \ predicted | TRUE | PARTIALLY_TRUE | MISLEADING | FALSE | UNVERIFIED |
|---|---|---|---|---|---|
| TRUE | 15 | 0 | 0 | 24 | 7 |
| PARTIALLY_TRUE | 1 | 0 | 0 | 2 | 1 |
| MISLEADING | 0 | 0 | 0 | 1 | 0 |
| FALSE | 3 | 0 | 0 | 9 | 3 |
| UNVERIFIED | 1 | 0 | 0 | 3 | 0 |

## By language

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| en | 47 | 31.9% [19.1%, 44.7%] | 0.187 | 78.7% | 40.5% |
| es | 23 | 39.1% [21.7%, 60.9%] | 0.214 | 95.7% | 40.9% |

## By topicGroup

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| culture | 11 | 27.3% [0.0%, 54.5%] | 0.229 | 63.6% | 42.9% |
| environment | 18 | 38.9% [16.7%, 61.1%] | 0.216 | 88.9% | 43.8% |
| health | 16 | 50.0% [25.0%, 75.0%] | 0.356 | 81.2% | 61.5% |
| science | 16 | 25.0% [6.2%, 50.0%] | 0.134 | 100.0% | 25.0% |
| society | 9 | 22.2% [0.0%, 55.6%] | 0.100 | 77.8% | 28.6% |

## By claimType

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| factual | 44 | 34.1% [20.5%, 47.7%] | 0.189 | 88.6% | 38.5% |
| interpretive | 2 | 50.0% [0.0%, 100.0%] | 0.500 | 100.0% | 50.0% |
| numerical | 24 | 33.3% [16.7%, 54.2%] | 0.200 | 75.0% | 44.4% |

## By sourceTier

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| press_release | 3 | 33.3% [0.0%, 100.0%] | 0.167 | 100.0% | 33.3% |
| primary | 37 | 37.8% [21.6%, 54.1%] | 0.158 | 86.5% | 43.8% |
| reference_media | 30 | 30.0% [13.3%, 46.7%] | 0.180 | 80.0% | 37.5% |

## By origin

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| mutated | 15 | 60.0% [33.3%, 86.7%] | 0.750 | 80.0% | 75.0% |
| natural | 55 | 27.3% [16.4%, 40.0%] | 0.119 | 85.5% | 31.9% |

## Evidence

None: each claim went to the model alone, with no evidence, no search and no pipeline (src/evaluation/closed_book.py). Its accuracy is what the model knows; the gap to a run that searched is what retrieval adds.

Said it remembered a published fact-check of the claim: 1 of 70 answered (fact135).

## Journalist effort

Over 70 scored claims (docs/decisions/evaluation.md §Journalist effort).

| | Claims | Share [95% CI] |
|---|---|---|
| Usable without re-checking (gold, definitive, a cited source with a stance, no leak flag) | 0 | 0.0% [0.0, 0.0] |
| Confidently wrong (definitive, not gold) | 35 | 50.0% [38.6, 61.4] |

Right and definitive but citing no source with a stance: 24 (not usable: a person must still look).

No effort estimate: pass `--minutes-per-fact`, a person's median minutes per fact (the labeller's `stats` printed it until it was removed on 2026-11-17).

## Response time

Seconds per stage over the 70 scored claims, from the pipeline's own events. The model's span includes waiting for the LLM permit; the call latency under Cost is the answer time alone. A response time compares only between runs made alone on the machine.

| Stage | Claims | Median | p90 | Max | Share of the time |
|---|---|---|---|---|---|
| Entities of the claim | 0 | n/a | n/a | n/a | 0.0% |
| Evidence retrieval | 0 | n/a | n/a | n/a | 0.0% |
| of which: the web search, every query | 0 | n/a | n/a | n/a | 0.0% |
| of which: the page fetches | 0 | n/a | n/a | n/a | 0.0% |
| Ranking | 0 | n/a | n/a | n/a | 0.0% |
| The model's verdict (with its wait for a permit) | 70 | 17.9 | 28.2 | 37.4 | 100.0% |
| of which: waiting for the model (another claim's call) | 0 | n/a | n/a | n/a | 0.0% |
| of which: the model's call itself | 0 | n/a | n/a | n/a | 0.0% |
| Second look, where taken | 0 | n/a | n/a | n/a | 0.0% |
| Whole claim | 70 | 17.9 | 28.2 | 37.4 |  |

## Cost, latency and tokens

|  | Value |
|---|---|
| LLM calls (failed) | 70 (0) |
| Claims the model was not asked about | 0 |
| Prompt / completion tokens | 17821 / 4673 |
| Tokens per claim asked (prompt / completion) | 254.6 / 66.8 |
| Calls with no usage reported | 0 |
| LLM call latency, median / p90 / max (s) | 8.802 / 15.041 / 22.367 |
| Claim latency, median / p90 (s) | 17.948 / 28.153 |
| Completion tokens per second | 7.0 |
| Cost | n/a (no price given, or tokens unknown) |

## Paired comparison

Baseline A: `llama3.2:3b-bench` (`ed5a1c8a3c37`, localhost:11434); candidate B: this run. Paired over the 70 claims both scored; 0 set apart on either side, 0 only in A, 0 only in B.

| Statistic | A | B | B − A | 95% CI of B − A |
|---|---|---|---|---|
| accuracy | 58.6% | 34.3% | -24.3 pts | [-38.6 pts, -10.0 pts] |
| macroF1 | 0.198 | 0.158 | -0.041 | [-0.101, +0.021] |
| coverage | 92.9% | 84.3% | -8.6 pts | [-18.6 pts, +1.4 pts] |
| selectiveAccuracy | 63.1% | 40.7% | -22.4 pts | [-38.3 pts, -5.8 pts] |
| kappa | 0.077 | 0.039 | -0.038 | [-0.201, +0.133] |

Only A right: 24; only B right: 7. An interval that excludes 0 is a difference the resampling cannot explain away.

### Retrieval: B − A

Paired over 70 claims both searched (0 only in the baseline, 0 only in the candidate).

| Metric | Pairs | Baseline | Candidate | Difference [95% CI] | Only A / only B |
|---|---|---|---|---|---|
| Reference link among candidates | 69 | 29.0% | 0.0% | -29.0 pts [-40.6 pts, -18.8 pts] | 20 / 0 |
| Reference link among ranked evidence | 69 | 11.6% | 0.0% | -11.6 pts [-20.3 pts, -4.3 pts] | 8 / 0 |
| Reference link among cited evidence | 69 | 10.1% | 0.0% | -10.1 pts [-17.4 pts, -2.9 pts] | 7 / 0 |
| Reference domain among candidates | 69 | 46.4% | 0.0% | -46.4 pts [-58.0 pts, -34.8 pts] | 32 / 0 |
| Reference domain among ranked evidence | 69 | 29.0% | 0.0% | -29.0 pts [-39.1 pts, -18.8 pts] | 20 / 0 |
| Reference domain among cited evidence | 69 | 24.6% | 0.0% | -24.6 pts [-34.8 pts, -14.5 pts] | 17 / 0 |
| Link MRR (ranked) | 69 | 7.4% | 0.0% | -7.4 pts [-13.7 pts, -2.3 pts] | 8 / 0 |
| Domain MRR (ranked) | 69 | 17.6% | 0.0% | -17.6 pts [-25.6 pts, -10.2 pts] | 20 / 0 |
| Claims with any ranked evidence | 70 | 100.0% | 0.0% | -100.0 pts [-100.0 pts, -100.0 pts] |  |
| Candidates per claim | 70 | 20.21 | 0.00 | -20.21 [-21.04, -19.34] |  |
| Ranked sources per claim | 70 | 4.67 | 0.00 | -4.67 [-4.83, -4.49] |  |
| Distinct domains among ranked | 70 | 4.67 | 0.00 | -4.67 [-4.83, -4.49] |  |
