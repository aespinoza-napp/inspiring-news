# manual-test · llama3.2:3b-bench · searched-2026-12-03

Run `ed5a1c8a3c37` · provider `localhost:11434` · harness v1 · thresholds `479d8a495974` · corpus `none` (0 points)

Dataset sha256 `1ea9a8b72ec3`, 70 rows; 70 run, 0 not run. Commits: `de0e7495fb9f`

Intervals: percentile 95% bootstrap over claims, 10000 resamples, seed 2026.

## Headline

| Scored claims | All | Without leak flags |
|---|---|---|
| Claims | 70 | 39 |
| Accuracy | 58.6% [47.1%, 70.0%] | 51.3% [35.9%, 66.7%] |
| Macro-F1 (gold classes) | 0.198 [0.149, 0.251] | 0.232 [0.149, 0.316] |
| Coverage (not UNVERIFIED) | 92.9% [85.7%, 98.6%] | 87.2% [76.9%, 97.4%] |
| Selective accuracy | 63.1% [51.5%, 74.6%] | 58.8% [41.7%, 75.0%] |
| Cohen's kappa vs gold | 0.077 [-0.080, 0.249] | 0.000 [-0.207, 0.232] |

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
| temporalLeak (cited source newer than the claim) | 31 | 13 | 26 | fact001, fact002, fact007, fact013, fact014, fact017, fact024, fact028, fact029, fact030, fact045, fact050, fact052, fact054, fact056, fact057, fact074, fact079, fact080, fact084, fact113, fact120, fact121, fact135, fact148, fact150, fact157, fact160, fact161, fact167, fact173 |
| verdictLeak (a ranked source is the fact-checker's own site) | 0 | 0 | 70 |  |

Ranked but uncited sources newer than the claim: 22 over 17 claims (counted, not flagged). Invalid model output (scored as UNVERIFIED): 0.

## Per class (all scored claims)

| Class | Precision | Recall | F1 | Support | Predicted |
|---|---|---|---|---|---|
| TRUE | 69.1% | 82.6% | 0.752 | 46 | 55 |
| PARTIALLY_TRUE | n/a | 0.0% | 0.000 | 4 | 0 |
| MISLEADING | n/a | 0.0% | 0.000 | 1 | 0 |
| FALSE | 30.0% | 20.0% | 0.240 | 15 | 10 |
| UNVERIFIED | 0.0% | 0.0% | 0.000 | 4 | 5 |

Macro-F1 averages over the classes with gold support: TRUE, PARTIALLY_TRUE, MISLEADING, FALSE, UNVERIFIED.

## Confusion matrix (gold rows, predicted columns)

| gold \ predicted | TRUE | PARTIALLY_TRUE | MISLEADING | FALSE | UNVERIFIED |
|---|---|---|---|---|---|
| TRUE | 38 | 0 | 0 | 4 | 4 |
| PARTIALLY_TRUE | 3 | 0 | 0 | 1 | 0 |
| MISLEADING | 0 | 0 | 0 | 1 | 0 |
| FALSE | 11 | 0 | 0 | 3 | 1 |
| UNVERIFIED | 3 | 0 | 0 | 1 | 0 |

## By language

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| en | 47 | 57.4% [42.6%, 70.2%] | 0.246 | 91.5% | 62.8% |
| es | 23 | 60.9% [39.1%, 78.3%] | 0.253 | 95.7% | 63.6% |

## By topicGroup

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| culture | 11 | 63.6% [36.4%, 90.9%] | 0.292 | 90.9% | 70.0% |
| environment | 18 | 55.6% [33.3%, 77.8%] | 0.256 | 94.4% | 58.8% |
| health | 16 | 62.5% [37.5%, 87.5%] | 0.256 | 100.0% | 62.5% |
| science | 16 | 68.8% [43.8%, 87.5%] | 0.396 | 87.5% | 78.6% |
| society | 9 | 33.3% [0.0%, 66.7%] | 0.150 | 88.9% | 37.5% |

## By claimType

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| factual | 44 | 68.2% [54.5%, 81.8%] | 0.308 | 95.5% | 71.4% |
| interpretive | 2 | 50.0% [0.0%, 100.0%] | 0.333 | 100.0% | 50.0% |
| numerical | 24 | 41.7% [20.8%, 62.5%] | 0.152 | 87.5% | 47.6% |

## By sourceTier

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| press_release | 3 | 33.3% [0.0%, 100.0%] | 0.222 | 100.0% | 33.3% |
| primary | 37 | 62.2% [45.9%, 78.4%] | 0.190 | 94.6% | 65.7% |
| reference_media | 30 | 56.7% [40.0%, 73.3%] | 0.269 | 90.0% | 63.0% |

## By origin

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| mutated | 15 | 20.0% [0.0%, 40.0%] | 0.333 | 93.3% | 21.4% |
| natural | 55 | 69.1% [56.4%, 80.0%] | 0.211 | 92.7% | 74.5% |

## Retrieval

70 claims searched (69 with reference links), 0 with search unavailable and 0 errors left out; 0 reference link(s) on the fact-checker's own site removed from the reference set; 0 searched claim(s) have only placeholder references ("<LINK NOT AVAILABLE>" in the set). Means with 95% bootstrap intervals over claims.

| Metric | Value |
|---|---|
| Reference link among candidates | 29.0% [18.8%, 40.6%] (n=69) |
| Reference link among ranked evidence | 11.6% [4.3%, 20.3%] (n=69) |
| Reference link among cited evidence | 10.1% [2.9%, 17.4%] (n=69) |
| Reference domain among candidates | 46.4% [34.8%, 58.0%] (n=69) |
| Reference domain among ranked evidence | 29.0% [18.8%, 39.1%] (n=69) |
| Reference domain among cited evidence | 24.6% [14.5%, 34.8%] (n=69) |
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
| Retrieval seconds per claim | 29.94 [27.73, 32.34] (n=70) |
| Ranking seconds per claim | 20.43 [18.24, 22.63] (n=70) |

Medians: 21.00 candidates, 5.00 ranked, 28.57 s retrieval, 19.48 s ranking; 3.00 queries per claim.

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

29 wrong verdict(s) among the scored claims, each given the stage that made it (docs/decisions/evaluation.md §Stage attribution): aggregation when the model's own verdict was gold, else the first of retrieval, ranking, reasoning. Claims set apart above are never attributed.

| Stage | Trace only (n=29) | By reference (n=28) |
|---|---|---|
| retrieval | 0 (0.0%) | 17 (60.7%) |
| ranking | 0 (0.0%) | 3 (10.7%) |
| reasoning | 29 (100.0%) | 8 (28.6%) |
| aggregation | 0 (0.0%) | 0 (0.0%) |

Trace only: reasoning (fact001, fact002, fact013, fact014, fact025, fact031, fact034, fact046, fact053, fact055, fact075, fact076, fact095, fact119, fact130, fact131, fact148, fact149, fact150, fact152, fact157, fact161, fact166, fact167, fact168, fact170, fact173, fact175, fact177).

By reference: retrieval (fact001, fact002, fact014, fact031, fact053, fact055, fact075, fact095, fact119, fact130, fact131, fact149, fact152, fact161, fact170, fact175, fact177); ranking (fact076, fact148, fact166); reasoning (fact013, fact034, fact046, fact150, fact157, fact167, fact168, fact173).

By reference, why sources were cut on the claims attributed to ranking:

- evidence_retrieval: cut by pre-rank funnel (rank 11 of 23, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 11 of 17, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 7 of 14, top 5 kept): 1
- evidence_retrieval: same domain as a higher-ranked source (noaa.gov): 1

Without a reference link to judge by (1): fact025.

The two columns disagree on 20 of the 28 claim(s) both can judge:

| Claim | Trace only | By reference |
|---|---|---|
| fact001 | reasoning | retrieval |
| fact002 | reasoning | retrieval |
| fact014 | reasoning | retrieval |
| fact031 | reasoning | retrieval |
| fact053 | reasoning | retrieval |
| fact055 | reasoning | retrieval |
| fact075 | reasoning | retrieval |
| fact076 | reasoning | ranking |
| fact095 | reasoning | retrieval |
| fact119 | reasoning | retrieval |
| fact130 | reasoning | retrieval |
| fact131 | reasoning | retrieval |
| fact148 | reasoning | ranking |
| fact149 | reasoning | retrieval |
| fact152 | reasoning | retrieval |
| fact161 | reasoning | retrieval |
| fact166 | reasoning | ranking |
| fact170 | reasoning | retrieval |
| fact175 | reasoning | retrieval |
| fact177 | reasoning | retrieval |

## Journalist effort

Over 70 scored claims (docs/decisions/evaluation.md §Journalist effort).

| | Claims | Share [95% CI] |
|---|---|---|
| Usable without re-checking (gold, definitive, a cited source with a stance, no leak flag) | 20 | 28.6% [18.6, 40.0] |
| Confidently wrong (definitive, not gold) | 24 | 34.3% [22.9, 45.7] |

Right and definitive but citing no source with a stance: 0 (not usable: a person must still look).

No effort estimate: pass `--minutes-per-fact`, a person's median minutes per fact (the labeller's `stats` printed it until it was removed on 2026-11-17).

## Response time

Seconds per stage over the 70 scored claims, from the pipeline's own events. The model's span includes waiting for the LLM permit; the call latency under Cost is the answer time alone. A response time compares only between runs made alone on the machine.

| Stage | Claims | Median | p90 | Max | Share of the time |
|---|---|---|---|---|---|
| Entities of the claim | 70 | 3.3 | 5.7 | 13.3 | 2.5% |
| Evidence retrieval | 70 | 28.6 | 41.1 | 67.8 | 22.1% |
| of which: the web search, every query | 70 | 4.5 | 6.1 | 14.7 | 3.9% |
| of which: the page fetches | 70 | 2.1 | 5.7 | 21.8 | 2.5% |
| Ranking | 70 | 19.5 | 33.8 | 52.0 | 15.1% |
| The model's verdict (with its wait for a permit) | 67 | 77.0 | 150.7 | 210.5 | 60.3% |
| of which: waiting for the model (another claim's call) | 67 | 11.7 | 46.5 | 77.4 | 12.6% |
| of which: the model's call itself | 67 | 61.0 | 103.8 | 149.9 | 47.7% |
| Second look, where taken | 0 | n/a | n/a | n/a | 0.0% |
| Whole claim | 70 | 126.8 | 214.1 | 275.1 |  |

## Cost, latency and tokens

|  | Value |
|---|---|
| LLM calls (failed) | 312 (1) |
| Claims the model was not asked about | 3 |
| Prompt / completion tokens | 131611 / 12505 |
| Tokens per claim asked (prompt / completion) | 1964.3 / 186.6 |
| Calls with no usage reported | 0 |
| LLM call latency, median / p90 / max (s) | 10.771 / 28.637 / 65.889 |
| Claim latency, median / p90 (s) | 126.850 / 214.122 |
| Completion tokens per second | 2.8 |
| Cost | n/a (no price given, or tokens unknown) |
