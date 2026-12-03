# manual-test · qwen3.5:9b-bench · replayed evidence

Run `2018eb3b7d8f` · provider `localhost:11434` · harness v1 · thresholds `479d8a495974` · corpus `none` (0 points)

Dataset sha256 `1ea9a8b72ec3`, 70 rows; 70 run, 0 not run. Commits: `de0e7495fb9f`

Intervals: percentile 95% bootstrap over claims, 10000 resamples, seed 2026.

## Headline

| Scored claims | All | Without leak flags |
|---|---|---|
| Claims | 70 | 37 |
| Accuracy | 68.6% [57.1%, 80.0%] | 64.9% [48.6%, 81.1%] |
| Macro-F1 (gold classes) | 0.352 [0.264, 0.434] | 0.408 [0.282, 0.532] |
| Coverage (not UNVERIFIED) | 87.1% [78.6%, 94.3%] | 81.1% [67.6%, 91.9%] |
| Selective accuracy | 75.4% [64.1%, 85.9%] | 76.7% [60.7%, 90.6%] |
| Cohen's kappa vs gold | 0.411 [0.221, 0.590] | 0.396 [0.157, 0.627] |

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
| temporalLeak (cited source newer than the claim) | 33 | 14 | 23 | fact001, fact002, fact005, fact007, fact013, fact014, fact017, fact024, fact025, fact028, fact029, fact030, fact045, fact050, fact052, fact054, fact056, fact057, fact074, fact079, fact080, fact084, fact113, fact120, fact121, fact135, fact148, fact150, fact157, fact160, fact161, fact167, fact173 |
| verdictLeak (a ranked source is the fact-checker's own site) | 0 | 0 | 70 |  |

Ranked but uncited sources newer than the claim: 18 over 13 claims (counted, not flagged). Invalid model output (scored as UNVERIFIED): 0.

## Per class (all scored claims)

| Class | Precision | Recall | F1 | Support | Predicted |
|---|---|---|---|---|---|
| TRUE | 81.4% | 76.1% | 0.787 | 46 | 43 |
| PARTIALLY_TRUE | n/a | 0.0% | 0.000 | 4 | 0 |
| MISLEADING | n/a | 0.0% | 0.000 | 1 | 0 |
| FALSE | 61.1% | 73.3% | 0.667 | 15 | 18 |
| UNVERIFIED | 22.2% | 50.0% | 0.308 | 4 | 9 |

Macro-F1 averages over the classes with gold support: TRUE, PARTIALLY_TRUE, MISLEADING, FALSE, UNVERIFIED.

## Confusion matrix (gold rows, predicted columns)

| gold \ predicted | TRUE | PARTIALLY_TRUE | MISLEADING | FALSE | UNVERIFIED |
|---|---|---|---|---|---|
| TRUE | 35 | 0 | 0 | 5 | 6 |
| PARTIALLY_TRUE | 3 | 0 | 0 | 0 | 1 |
| MISLEADING | 0 | 0 | 0 | 1 | 0 |
| FALSE | 4 | 0 | 0 | 11 | 0 |
| UNVERIFIED | 1 | 0 | 0 | 1 | 2 |

## By language

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| en | 47 | 70.2% [57.4%, 83.0%] | 0.468 | 85.1% | 77.5% |
| es | 23 | 65.2% [43.5%, 82.6%] | 0.336 | 91.3% | 71.4% |

## By topicGroup

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| culture | 11 | 72.7% [45.5%, 100.0%] | 0.533 | 90.9% | 80.0% |
| environment | 18 | 72.2% [50.0%, 88.9%] | 0.529 | 77.8% | 78.6% |
| health | 16 | 62.5% [37.5%, 87.5%] | 0.444 | 81.2% | 76.9% |
| science | 16 | 81.2% [62.5%, 100.0%] | 0.432 | 100.0% | 81.2% |
| society | 9 | 44.4% [11.1%, 77.8%] | 0.268 | 88.9% | 50.0% |

## By claimType

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| factual | 44 | 72.7% [59.1%, 86.4%] | 0.367 | 95.5% | 76.2% |
| interpretive | 2 | 100.0% [100.0%, 100.0%] | 1.000 | 50.0% | 100.0% |
| numerical | 24 | 58.3% [37.5%, 79.2%] | 0.400 | 75.0% | 72.2% |

## By sourceTier

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| press_release | 3 | 33.3% [0.0%, 100.0%] | 0.222 | 100.0% | 33.3% |
| primary | 37 | 67.6% [51.4%, 81.1%] | 0.333 | 86.5% | 75.0% |
| reference_media | 30 | 73.3% [56.7%, 86.7%] | 0.497 | 86.7% | 80.8% |

## By origin

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| mutated | 15 | 73.3% [46.7%, 93.3%] | 0.846 | 100.0% | 73.3% |
| natural | 55 | 67.3% [54.5%, 80.0%] | 0.283 | 83.6% | 76.1% |

## Retrieval

70 claims searched (69 with reference links), 0 with search unavailable and 0 errors left out; 0 reference link(s) on the fact-checker's own site removed from the reference set; 0 searched claim(s) have only placeholder references ("<LINK NOT AVAILABLE>" in the set). Means with 95% bootstrap intervals over claims.

| Metric | Value |
|---|---|
| Reference link among candidates | 29.0% [18.8%, 40.6%] (n=69) |
| Reference link among ranked evidence | 11.6% [4.3%, 20.3%] (n=69) |
| Reference link among cited evidence | 11.6% [4.3%, 20.3%] (n=69) |
| Reference domain among candidates | 46.4% [34.8%, 58.0%] (n=69) |
| Reference domain among ranked evidence | 29.0% [18.8%, 39.1%] (n=69) |
| Reference domain among cited evidence | 26.1% [15.9%, 36.2%] (n=69) |
| Link MRR (ranked) | 7.4% [2.3%, 13.7%] (n=69) |
| Domain MRR (ranked) | 17.6% [10.2%, 25.6%] (n=69) |
| Claims with any ranked evidence | 100.0% [100.0%, 100.0%] (n=70) |
| Candidates per claim | 20.21 [19.34, 21.04] (n=70) |
| Ranked sources per claim | 4.67 [4.49, 4.83] (n=70) |
| Share cut at ranking (gate, cap) | 0.9% [0.0%, 2.6%] (n=70) |
| Distinct domains among ranked | 4.67 [4.49, 4.83] (n=70) |
| Ranked from rated domains | 6.9% [4.6%, 9.4%] (n=70) |
| Ranked from the internal corpus | 0.0% [0.0%, 0.0%] (n=70) |
| Fact-checker's own page ranked (x-fact) | n/a (n=0) |
| Retrieval seconds per claim | 0.00 [0.00, 0.00] (n=70) |
| Ranking seconds per claim | 23.84 [21.36, 26.56] (n=70) |

Medians: 21.00 candidates, 5.00 ranked, 0.00 s retrieval, 20.50 s ranking; 3.00 queries per claim.

Ranked sources found by: proposition 234, anchor 116, refutation 25 (a source two queries found counts for both).

References found, then cut:

- evidence_retrieval: same domain as a higher-ranked source (noaa.gov): 2
- evidence_retrieval: cut by pre-rank funnel (rank 10 of 13, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 9 of 11, top 5 kept): 1
- evidence_retrieval: same domain as a higher-ranked source (who.int): 1
- evidence_retrieval: cut by pre-rank funnel (rank 11 of 19, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 9 of 13, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 7 of 18, top 5 kept): 1
- evidence_retrieval: same domain as a higher-ranked source (openai.com): 1
- evidence_retrieval: same domain as a higher-ranked source (nasa.gov): 1
- evidence_retrieval: cut by pre-rank funnel (rank 11 of 17, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 11 of 13, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 7 of 14, top 5 kept): 1

| By dataset | Claims | With refs | Link @ranked | Domain @ranked | Any evidence |
|---|---|---|---|---|---|
| custom | 70 | 69 | 11.6% | 29.0% | 100.0% |

| By language | Claims | With refs | Link @ranked | Domain @ranked | Any evidence |
|---|---|---|---|---|---|
| en | 47 | 46 | 17.4% | 30.4% | 100.0% |
| es | 23 | 23 | 0.0% | 26.1% | 100.0% |

## Stage attribution

22 wrong verdict(s) among the scored claims, each given the stage that made it (docs/decisions/evaluation.md §Stage attribution): aggregation when the model's own verdict was gold, else the first of retrieval, ranking, reasoning. Claims set apart above are never attributed.

| Stage | Trace only (n=22) | By reference (n=22) |
|---|---|---|
| retrieval | 0 (0.0%) | 13 (59.1%) |
| ranking | 0 (0.0%) | 3 (13.6%) |
| reasoning | 22 (100.0%) | 6 (27.3%) |
| aggregation | 0 (0.0%) | 0 (0.0%) |

Trace only: reasoning (fact001, fact002, fact013, fact014, fact018, fact024, fact029, fact031, fact034, fact055, fact058, fact076, fact095, fact119, fact130, fact131, fact134, fact148, fact150, fact166, fact167, fact175).

By reference: retrieval (fact001, fact002, fact014, fact018, fact024, fact031, fact055, fact095, fact119, fact130, fact131, fact134, fact175); ranking (fact076, fact148, fact166); reasoning (fact013, fact029, fact034, fact058, fact150, fact167).

By reference, why sources were cut on the claims attributed to ranking:

- evidence_retrieval: cut by pre-rank funnel (rank 11 of 23, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 11 of 17, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 7 of 14, top 5 kept): 1
- evidence_retrieval: same domain as a higher-ranked source (noaa.gov): 1

The two columns disagree on 16 of the 22 claim(s) both can judge:

| Claim | Trace only | By reference |
|---|---|---|
| fact001 | reasoning | retrieval |
| fact002 | reasoning | retrieval |
| fact014 | reasoning | retrieval |
| fact018 | reasoning | retrieval |
| fact024 | reasoning | retrieval |
| fact031 | reasoning | retrieval |
| fact055 | reasoning | retrieval |
| fact076 | reasoning | ranking |
| fact095 | reasoning | retrieval |
| fact119 | reasoning | retrieval |
| fact130 | reasoning | retrieval |
| fact131 | reasoning | retrieval |
| fact134 | reasoning | retrieval |
| fact148 | reasoning | ranking |
| fact166 | reasoning | ranking |
| fact175 | reasoning | retrieval |

## Journalist effort

Over 70 scored claims (docs/decisions/evaluation.md §Journalist effort).

| | Claims | Share [95% CI] |
|---|---|---|
| Usable without re-checking (gold, definitive, a cited source with a stance, no leak flag) | 23 | 32.9% [22.9, 44.3] |
| Confidently wrong (definitive, not gold) | 15 | 21.4% [11.4, 31.4] |

Right and definitive but citing no source with a stance: 0 (not usable: a person must still look).

No effort estimate: pass `--minutes-per-fact`, a person's median minutes per fact (the labeller's `stats` printed it until it was removed on 2026-11-17).

## Response time

Seconds per stage over the 70 scored claims, from the pipeline's own events. The model's span includes waiting for the LLM permit; the call latency under Cost is the answer time alone. A response time compares only between runs made alone on the machine. **A replay**: retrieval was not run (0 s), and the web search and page rows are the replayed run's, said again with its events.

| Stage | Claims | Median | p90 | Max | Share of the time |
|---|---|---|---|---|---|
| Entities of the claim | 70 | 2.9 | 4.7 | 10.0 | 1.1% |
| Evidence retrieval | 70 | 0.0 | 0.0 | 0.0 | 0.0% |
| of which: the web search, every query | 70 | 4.5 | 6.1 | 14.7 | 1.8% |
| of which: the page fetches | 70 | 2.1 | 5.7 | 21.8 | 1.2% |
| Ranking | 70 | 20.5 | 41.7 | 70.0 | 8.1% |
| The model's verdict (with its wait for a permit) | 67 | 228.4 | 492.3 | 1114.6 | 90.8% |
| of which: waiting for the model (another claim's call) | 67 | 96.2 | 236.6 | 707.3 | 40.6% |
| of which: the model's call itself | 67 | 125.8 | 258.8 | 540.5 | 50.1% |
| Second look, where taken | 0 | n/a | n/a | n/a | 0.0% |
| Whole claim | 70 | 250.9 | 538.8 | 1169.1 |  |

## Cost, latency and tokens

|  | Value |
|---|---|
| LLM calls (failed) | 312 (0) |
| Claims the model was not asked about | 3 |
| Prompt / completion tokens | 131420 / 11483 |
| Tokens per claim asked (prompt / completion) | 1961.5 / 171.4 |
| Calls with no usage reported | 0 |
| LLM call latency, median / p90 / max (s) | 27.500 / 51.552 / 195.867 |
| Claim latency, median / p90 (s) | 250.872 / 538.787 |
| Completion tokens per second | 1.1 |
| Cost | n/a (no price given, or tokens unknown) |

## Paired comparison

Baseline A: `llama3.2:3b-bench` (`ed5a1c8a3c37`, localhost:11434); candidate B: this run. Paired over the 70 claims both scored; 0 set apart on either side, 0 only in A, 0 only in B.

| Statistic | A | B | B − A | 95% CI of B − A |
|---|---|---|---|---|
| accuracy | 58.6% | 68.6% | +10.0 pts | [-1.4 pts, +21.4 pts] |
| macroF1 | 0.198 | 0.352 | +0.154 | [+0.061, +0.243] |
| coverage | 92.9% | 87.1% | -5.7 pts | [-15.7 pts, +2.9 pts] |
| selectiveAccuracy | 63.1% | 75.4% | +12.3 pts | [+2.1 pts, +22.8 pts] |
| kappa | 0.077 | 0.411 | +0.334 | [+0.126, +0.535] |

Only A right: 5; only B right: 12. An interval that excludes 0 is a difference the resampling cannot explain away.

### Retrieval: B − A

Paired over 70 claims both searched (0 only in the baseline, 0 only in the candidate).

| Metric | Pairs | Baseline | Candidate | Difference [95% CI] | Only A / only B |
|---|---|---|---|---|---|
| Reference link among candidates | 69 | 29.0% | 29.0% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Reference link among ranked evidence | 69 | 11.6% | 11.6% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Reference link among cited evidence | 69 | 10.1% | 11.6% | +1.5 pts [+0.0 pts, +4.3 pts] | 0 / 1 |
| Reference domain among candidates | 69 | 46.4% | 46.4% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Reference domain among ranked evidence | 69 | 29.0% | 29.0% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Reference domain among cited evidence | 69 | 24.6% | 26.1% | +1.5 pts [+0.0 pts, +4.3 pts] | 0 / 1 |
| Link MRR (ranked) | 69 | 7.4% | 7.4% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Domain MRR (ranked) | 69 | 17.6% | 17.6% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Claims with any ranked evidence | 70 | 100.0% | 100.0% | +0.0 pts [+0.0 pts, +0.0 pts] |  |
| Candidates per claim | 70 | 20.21 | 20.21 | +0.00 [+0.00, +0.00] |  |
| Ranked sources per claim | 70 | 4.67 | 4.67 | +0.00 [+0.00, +0.00] |  |
| Share cut at ranking (gate, cap) | 70 | 0.9% | 0.9% | +0.0 pts [+0.0 pts, +0.0 pts] |  |
| Distinct domains among ranked | 70 | 4.67 | 4.67 | +0.00 [+0.00, +0.00] |  |
| Ranked from rated domains | 70 | 6.9% | 6.9% | +0.0 pts [+0.0 pts, +0.0 pts] |  |
| Ranked from the internal corpus | 70 | 0.0% | 0.0% | +0.0 pts [+0.0 pts, +0.0 pts] |  |
| Retrieval seconds per claim | 70 | 29.94 | 0.00 | -29.94 [-32.33, -27.73] |  |
| Ranking seconds per claim | 70 | 20.43 | 23.84 | +3.42 [+1.13, +5.80] |  |
