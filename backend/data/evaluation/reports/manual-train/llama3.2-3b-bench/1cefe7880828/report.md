# manual-train · llama3.2:3b-bench · searched-2026-11-30

Run `1cefe7880828` · provider `localhost:11434` · harness v1 · thresholds `479d8a495974` · corpus `none` (0 points)

Dataset sha256 `b261d136c662`, 69 rows; 69 run, 0 not run. Commits: `4946ccdb1227`

Intervals: percentile 95% bootstrap over claims, 10000 resamples, seed 2026.

## Headline

| Scored claims | All | Without leak flags |
|---|---|---|
| Claims | 69 | 46 |
| Accuracy | 53.6% [42.0%, 65.2%] | 52.2% [37.0%, 67.4%] |
| Macro-F1 (gold classes) | 0.254 [0.185, 0.320] | 0.263 [0.172, 0.343] |
| Coverage (not UNVERIFIED) | 85.5% [76.8%, 92.8%] | 78.3% [65.2%, 89.1%] |
| Selective accuracy | 62.7% [50.0%, 75.0%] | 66.7% [51.1%, 81.6%] |
| Cohen's kappa vs gold | 0.071 [-0.090, 0.239] | 0.086 [-0.110, 0.286] |

## What was set apart

Never in the error rate: each would measure an outage, not the pipeline.

| Outcome | Claims | Ids |
|---|---|---|
| error | 0 |  |
| searchUnavailable | 0 |  |
| llmUnreachable | 0 |  |
| scored | 69 |  |

| Flag | Flagged | Clear | Undetermined / n.a. | Ids |
|---|---|---|---|---|
| temporalLeak (cited source newer than the claim) | 23 | 32 | 14 | fact009, fact012, fact038, fact063, fact064, fact090, fact100, fact101, fact114, fact115, fact117, fact125, fact129, fact132, fact138, fact141, fact145, fact146, fact153, fact162, fact165, fact169, fact178 |
| verdictLeak (a ranked source is the fact-checker's own site) | 0 | 0 | 69 |  |

Ranked but uncited sources newer than the claim: 15 over 13 claims (counted, not flagged). Invalid model output (scored as UNVERIFIED): 0.

## Per class (all scored claims)

| Class | Precision | Recall | F1 | Support | Predicted |
|---|---|---|---|---|---|
| TRUE | 68.8% | 73.3% | 0.710 | 45 | 48 |
| PARTIALLY_TRUE | n/a | 0.0% | 0.000 | 3 | 0 |
| MISLEADING | n/a | n/a | n/a | 0 | 0 |
| FALSE | 36.4% | 26.7% | 0.308 | 15 | 11 |
| UNVERIFIED | 0.0% | 0.0% | 0.000 | 6 | 10 |

Macro-F1 averages over the classes with gold support: TRUE, PARTIALLY_TRUE, FALSE, UNVERIFIED.

## Confusion matrix (gold rows, predicted columns)

| gold \ predicted | TRUE | PARTIALLY_TRUE | MISLEADING | FALSE | UNVERIFIED |
|---|---|---|---|---|---|
| TRUE | 33 | 0 | 0 | 4 | 8 |
| PARTIALLY_TRUE | 3 | 0 | 0 | 0 | 0 |
| MISLEADING | 0 | 0 | 0 | 0 | 0 |
| FALSE | 9 | 0 | 0 | 4 | 2 |
| UNVERIFIED | 3 | 0 | 0 | 3 | 0 |

## By language

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| en | 48 | 56.2% [41.7%, 70.8%] | 0.291 | 81.2% | 69.2% |
| es | 21 | 47.6% [28.6%, 66.7%] | 0.172 | 95.2% | 50.0% |

## By topicGroup

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| culture | 10 | 70.0% [40.0%, 100.0%] | 0.438 | 90.0% | 77.8% |
| environment | 16 | 56.2% [31.2%, 81.2%] | 0.282 | 93.8% | 60.0% |
| health | 15 | 66.7% [40.0%, 86.7%] | 0.394 | 93.3% | 71.4% |
| science | 17 | 47.1% [23.5%, 70.6%] | 0.283 | 70.6% | 66.7% |
| society | 11 | 27.3% [0.0%, 54.5%] | 0.154 | 81.8% | 33.3% |

## By claimType

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| factual | 37 | 64.9% [48.6%, 78.4%] | 0.316 | 94.6% | 68.6% |
| interpretive | 3 | 66.7% [0.0%, 100.0%] | 0.800 | 66.7% | 100.0% |
| numerical | 29 | 37.9% [20.7%, 55.2%] | 0.249 | 75.9% | 50.0% |

## By sourceTier

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| press_release | 1 | 100.0% [100.0%, 100.0%] | 1.000 | 100.0% | 100.0% |
| primary | 43 | 60.5% [46.5%, 74.4%] | 0.301 | 90.7% | 66.7% |
| reference_media | 25 | 40.0% [20.0%, 60.0%] | 0.161 | 76.0% | 52.6% |

## By origin

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| mutated | 15 | 26.7% [6.7%, 53.3%] | 0.421 | 86.7% | 30.8% |
| natural | 54 | 61.1% [48.1%, 74.1%] | 0.262 | 85.2% | 71.7% |

## Retrieval

69 claims searched (67 with reference links), 0 with search unavailable and 0 errors left out; 0 reference link(s) on the fact-checker's own site removed from the reference set; 0 searched claim(s) have only placeholder references ("<LINK NOT AVAILABLE>" in the set). Means with 95% bootstrap intervals over claims.

| Metric | Value |
|---|---|
| Reference link among candidates | 29.8% [19.4%, 41.8%] (n=67) |
| Reference link among ranked evidence | 7.5% [1.5%, 14.9%] (n=67) |
| Reference link among cited evidence | 6.0% [1.5%, 11.9%] (n=67) |
| Reference domain among candidates | 50.7% [38.8%, 62.7%] (n=67) |
| Reference domain among ranked evidence | 29.8% [19.4%, 40.3%] (n=67) |
| Reference domain among cited evidence | 20.9% [11.9%, 31.3%] (n=67) |
| Link MRR (ranked) | 4.2% [0.6%, 9.0%] (n=67) |
| Domain MRR (ranked) | 12.4% [7.1%, 18.5%] (n=67) |
| Claims with any ranked evidence | 100.0% [100.0%, 100.0%] (n=69) |
| Candidates per claim | 20.71 [19.94, 21.45] (n=69) |
| Ranked sources per claim | 4.45 [4.19, 4.68] (n=69) |
| Share cut at ranking (gate, cap) | 1.5% [0.0%, 3.6%] (n=69) |
| Distinct domains among ranked | 4.45 [4.19, 4.68] (n=69) |
| Ranked from rated domains | 9.5% [5.5%, 14.1%] (n=69) |
| Ranked from the internal corpus | 0.0% [0.0%, 0.0%] (n=69) |
| Fact-checker's own page ranked (x-fact) | n/a (n=0) |
| Retrieval seconds per claim | 26.62 [24.59, 28.80] (n=69) |
| Ranking seconds per claim | 13.77 [12.25, 15.29] (n=69) |

Medians: 21.00 candidates, 5.00 ranked, 25.75 s retrieval, 14.32 s ranking; 3.00 queries per claim.

Ranked sources found by: proposition 203, anchor 125, refutation 31 (a source two queries found counts for both).

References found, then cut:

- evidence_retrieval: same domain as a higher-ranked source (wikipedia.org): 3
- evidence_retrieval: same domain as a higher-ranked source (sciencedaily.com): 2
- evidence_retrieval: same domain as a higher-ranked source (pewresearch.org): 2
- evidence_retrieval: same domain as a higher-ranked source (abc.es): 1
- evidence_retrieval: same domain as a higher-ranked source (bookbunk.org): 1
- evidence_retrieval: same domain as a higher-ranked source (ember-energy.org): 1
- evidence_retrieval: repeats the claim's sentence word for word: a copy says nothing independent: 1
- evidence_retrieval: cut by pre-rank funnel (rank 7 of 15, top 5 kept): 1
- evidence_retrieval: same domain as a higher-ranked source (fairhealth.org): 1
- evidence_retrieval: same domain as a higher-ranked source (who.int): 1
- evidence_retrieval: cut by pre-rank funnel (rank 13 of 17, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 12 of 18, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 8 of 13, top 5 kept): 1

| By dataset | Claims | With refs | Link @ranked | Domain @ranked | Any evidence |
|---|---|---|---|---|---|
| custom | 69 | 67 | 7.5% | 29.8% | 100.0% |

| By language | Claims | With refs | Link @ranked | Domain @ranked | Any evidence |
|---|---|---|---|---|---|
| en | 48 | 46 | 10.9% | 34.8% | 100.0% |
| es | 21 | 21 | 0.0% | 19.1% | 100.0% |

## Stage attribution

32 wrong verdict(s) among the scored claims, each given the stage that made it (docs/decisions/evaluation.md §Stage attribution): aggregation when the model's own verdict was gold, else the first of retrieval, ranking, reasoning. Claims set apart above are never attributed.

| Stage | Trace only (n=32) | By reference (n=30) |
|---|---|---|
| retrieval | 0 (0.0%) | 18 (60.0%) |
| ranking | 0 (0.0%) | 5 (16.7%) |
| reasoning | 32 (100.0%) | 7 (23.3%) |
| aggregation | 0 (0.0%) | 0 (0.0%) |

Trace only: reasoning (fact009, fact010, fact011, fact016, fact037, fact049, fact066, fact081, fact099, fact100, fact101, fact107, fact114, fact123, fact125, fact126, fact127, fact128, fact129, fact133, fact143, fact151, fact153, fact154, fact159, fact163, fact165, fact169, fact171, fact172, fact176, fact178).

By reference: retrieval (fact009, fact081, fact100, fact101, fact107, fact114, fact123, fact125, fact127, fact128, fact133, fact143, fact151, fact153, fact159, fact163, fact165, fact178); ranking (fact010, fact169, fact171, fact172, fact176); reasoning (fact011, fact016, fact037, fact066, fact126, fact129, fact154).

By reference, why sources were cut on the claims attributed to ranking:

- evidence_retrieval: same domain as a higher-ranked source (stanford.edu): 2
- evidence_retrieval: cut by pre-rank funnel (rank 6 of 11, top 5 kept): 1
- evidence_retrieval: the article being checked cannot corroborate itself: 1
- evidence_retrieval: cut by pre-rank funnel (rank 13 of 17, top 5 kept): 1
- evidence_retrieval: same domain as a higher-ranked source (wikipedia.org): 1
- evidence_retrieval: cut by pre-rank funnel (rank 12 of 18, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 7 of 13, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 8 of 13, top 5 kept): 1
- evidence_retrieval: same domain as a higher-ranked source (sciencedaily.com): 1

Without a reference link to judge by (2): fact049, fact099.

The two columns disagree on 23 of the 30 claim(s) both can judge:

| Claim | Trace only | By reference |
|---|---|---|
| fact009 | reasoning | retrieval |
| fact010 | reasoning | ranking |
| fact081 | reasoning | retrieval |
| fact100 | reasoning | retrieval |
| fact101 | reasoning | retrieval |
| fact107 | reasoning | retrieval |
| fact114 | reasoning | retrieval |
| fact123 | reasoning | retrieval |
| fact125 | reasoning | retrieval |
| fact127 | reasoning | retrieval |
| fact128 | reasoning | retrieval |
| fact133 | reasoning | retrieval |
| fact143 | reasoning | retrieval |
| fact151 | reasoning | retrieval |
| fact153 | reasoning | retrieval |
| fact159 | reasoning | retrieval |
| fact163 | reasoning | retrieval |
| fact165 | reasoning | retrieval |
| fact169 | reasoning | ranking |
| fact171 | reasoning | ranking |
| fact172 | reasoning | ranking |
| fact176 | reasoning | ranking |
| fact178 | reasoning | retrieval |

## Journalist effort

Over 69 scored claims (docs/decisions/evaluation.md §Journalist effort).

| | Claims | Share [95% CI] |
|---|---|---|
| Usable without re-checking (gold, definitive, a cited source with a stance, no leak flag) | 24 | 34.8% [23.2, 46.4] |
| Confidently wrong (definitive, not gold) | 22 | 31.9% [21.7, 43.5] |

Right and definitive but citing no source with a stance: 0 (not usable: a person must still look).

No effort estimate: pass `--minutes-per-fact`, a person's median minutes per fact (the labeller's `stats` printed it until it was removed on 2026-11-17).

## Response time

Seconds per stage over the 69 scored claims, from the pipeline's own events. The model's span includes waiting for the LLM permit; the call latency under Cost is the answer time alone. A response time compares only between runs made alone on the machine.

| Stage | Claims | Median | p90 | Max | Share of the time |
|---|---|---|---|---|---|
| Entities of the claim | 69 | 2.1 | 3.6 | 4.0 | 2.1% |
| Evidence retrieval | 69 | 25.8 | 38.0 | 54.4 | 27.2% |
| of which: the web search, every query | 69 | 5.2 | 6.2 | 16.2 | 5.9% |
| of which: the page fetches | 69 | 3.8 | 12.5 | 25.4 | 5.7% |
| Ranking | 69 | 14.3 | 21.4 | 26.9 | 14.1% |
| The model's verdict (with its wait for a permit) | 67 | 51.5 | 93.4 | 183.3 | 56.6% |
| of which: waiting for the model (another claim's call) | 67 | 8.0 | 25.0 | 60.7 | 10.8% |
| of which: the model's call itself | 67 | 44.8 | 71.1 | 122.5 | 45.8% |
| Second look, where taken | 0 | n/a | n/a | n/a | 0.0% |
| Whole claim | 69 | 94.4 | 133.9 | 222.1 |  |

## Cost, latency and tokens

|  | Value |
|---|---|
| LLM calls (failed) | 297 (1) |
| Claims the model was not asked about | 2 |
| Prompt / completion tokens | 126866 / 11609 |
| Tokens per claim asked (prompt / completion) | 1893.5 / 173.3 |
| Calls with no usage reported | 0 |
| LLM call latency, median / p90 / max (s) | 7.225 / 22.297 / 48.730 |
| Claim latency, median / p90 (s) | 94.432 / 133.879 |
| Completion tokens per second | 3.8 |
| Cost | n/a (no price given, or tokens unknown) |
