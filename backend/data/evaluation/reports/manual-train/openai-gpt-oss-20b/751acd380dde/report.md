# manual-train · openai/gpt-oss-20b · replayed evidence

Run `751acd380dde` · provider `api.groq.com` · harness v1 · thresholds `479d8a495974` · corpus `snapshot` (1 points)

Dataset sha256 `b261d136c662`, 69 rows; 69 run, 0 not run. Commits: `4946ccdb1227`

Intervals: percentile 95% bootstrap over claims, 10000 resamples, seed 2026.

## Headline

| Scored claims | All | Without leak flags |
|---|---|---|
| Claims | 69 | 53 |
| Accuracy | 46.4% [34.8%, 58.0%] | 47.2% [34.0%, 60.4%] |
| Macro-F1 (gold classes) | 0.286 [0.217, 0.346] | 0.404 [0.297, 0.489] |
| Coverage (not UNVERIFIED) | 69.6% [58.0%, 79.7%] | 64.2% [50.9%, 77.4%] |
| Selective accuracy | 66.7% [53.1%, 79.5%] | 73.5% [58.1%, 87.5%] |
| Cohen's kappa vs gold | 0.170 [0.027, 0.314] | 0.184 [0.009, 0.357] |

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
| temporalLeak (cited source newer than the claim) | 16 | 42 | 11 | fact009, fact012, fact038, fact063, fact066, fact090, fact099, fact115, fact117, fact125, fact129, fact132, fact138, fact145, fact146, fact162 |
| verdictLeak (a ranked source is the fact-checker's own site) | 0 | 0 | 69 |  |

Ranked but uncited sources newer than the claim: 29 over 24 claims (counted, not flagged). Invalid model output (scored as UNVERIFIED): 0.

## Per class (all scored claims)

| Class | Precision | Recall | F1 | Support | Predicted |
|---|---|---|---|---|---|
| TRUE | 82.1% | 51.1% | 0.630 | 45 | 28 |
| PARTIALLY_TRUE | n/a | 0.0% | 0.000 | 3 | 0 |
| MISLEADING | n/a | n/a | n/a | 0 | 0 |
| FALSE | 45.0% | 60.0% | 0.514 | 15 | 20 |
| UNVERIFIED | 0.0% | 0.0% | 0.000 | 6 | 21 |

Macro-F1 averages over the classes with gold support: TRUE, PARTIALLY_TRUE, FALSE, UNVERIFIED.

## Confusion matrix (gold rows, predicted columns)

| gold \ predicted | TRUE | PARTIALLY_TRUE | MISLEADING | FALSE | UNVERIFIED |
|---|---|---|---|---|---|
| TRUE | 23 | 0 | 0 | 7 | 15 |
| PARTIALLY_TRUE | 1 | 0 | 0 | 1 | 1 |
| MISLEADING | 0 | 0 | 0 | 0 | 0 |
| FALSE | 1 | 0 | 0 | 9 | 5 |
| UNVERIFIED | 3 | 0 | 0 | 3 | 0 |

## By language

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| en | 48 | 43.8% [29.2%, 58.3%] | 0.268 | 66.7% | 65.6% |
| es | 21 | 52.4% [33.3%, 71.4%] | 0.333 | 76.2% | 68.8% |

## By topicGroup

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| culture | 10 | 80.0% [50.0%, 100.0%] | 0.845 | 90.0% | 88.9% |
| environment | 16 | 37.5% [12.5%, 62.5%] | 0.234 | 81.2% | 46.2% |
| health | 15 | 46.7% [20.0%, 73.3%] | 0.431 | 53.3% | 87.5% |
| science | 17 | 41.2% [17.6%, 64.7%] | 0.282 | 58.8% | 70.0% |
| society | 11 | 36.4% [9.1%, 63.6%] | 0.205 | 72.7% | 50.0% |

## By claimType

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| factual | 37 | 59.5% [43.2%, 75.7%] | 0.453 | 73.0% | 81.5% |
| interpretive | 3 | 66.7% [0.0%, 100.0%] | 0.800 | 66.7% | 100.0% |
| numerical | 29 | 27.6% [13.8%, 44.8%] | 0.198 | 65.5% | 42.1% |

## By sourceTier

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| press_release | 1 | 100.0% [100.0%, 100.0%] | 1.000 | 100.0% | 100.0% |
| primary | 43 | 44.2% [30.2%, 58.1%] | 0.294 | 62.8% | 70.4% |
| reference_media | 25 | 48.0% [28.0%, 68.0%] | 0.273 | 80.0% | 60.0% |

## By origin

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| mutated | 15 | 60.0% [33.3%, 86.7%] | 0.750 | 66.7% | 90.0% |
| natural | 54 | 42.6% [29.6%, 55.6%] | 0.213 | 70.4% | 60.5% |

## Retrieval

69 claims searched (67 with reference links), 0 with search unavailable and 0 errors left out; 0 reference link(s) on the fact-checker's own site removed from the reference set; 0 searched claim(s) have only placeholder references ("<LINK NOT AVAILABLE>" in the set). Means with 95% bootstrap intervals over claims.

| Metric | Value |
|---|---|
| Reference link among candidates | 29.8% [19.4%, 41.8%] (n=67) |
| Reference link among ranked evidence | 7.5% [1.5%, 14.9%] (n=67) |
| Reference link among cited evidence | 4.5% [0.0%, 10.4%] (n=67) |
| Reference domain among candidates | 50.7% [38.8%, 62.7%] (n=67) |
| Reference domain among ranked evidence | 29.8% [19.4%, 40.3%] (n=67) |
| Reference domain among cited evidence | 11.9% [4.5%, 20.9%] (n=67) |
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
| Retrieval seconds per claim | 0.00 [0.00, 0.00] (n=69) |
| Ranking seconds per claim | 9.66 [9.04, 10.26] (n=69) |

Medians: 21.00 candidates, 5.00 ranked, 0.00 s retrieval, 10.91 s ranking; 3.00 queries per claim.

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

37 wrong verdict(s) among the scored claims, each given the stage that made it (docs/decisions/evaluation.md §Stage attribution): aggregation when the model's own verdict was gold, else the first of retrieval, ranking, reasoning. Claims set apart above are never attributed.

| Stage | Trace only (n=37) | By reference (n=35) |
|---|---|---|
| retrieval | 0 (0.0%) | 21 (60.0%) |
| ranking | 0 (0.0%) | 4 (11.4%) |
| reasoning | 37 (100.0%) | 10 (28.6%) |
| aggregation | 0 (0.0%) | 0 (0.0%) |

Trace only: reasoning (fact009, fact010, fact011, fact021, fact036, fact037, fact038, fact049, fact063, fact064, fact066, fact081, fact082, fact099, fact100, fact101, fact107, fact117, fact118, fact122, fact123, fact124, fact125, fact128, fact129, fact133, fact138, fact139, fact141, fact143, fact144, fact151, fact153, fact154, fact159, fact165, fact174).

By reference: retrieval (fact009, fact021, fact064, fact081, fact100, fact101, fact107, fact118, fact123, fact124, fact125, fact128, fact133, fact138, fact141, fact143, fact144, fact151, fact153, fact159, fact165); ranking (fact010, fact036, fact038, fact117); reasoning (fact011, fact037, fact063, fact066, fact082, fact122, fact129, fact139, fact154, fact174).

By reference, why sources were cut on the claims attributed to ranking:

- evidence_retrieval: same domain as a higher-ranked source (hcfl.gov): 2
- evidence_retrieval: same domain as a higher-ranked source (wikipedia.org): 2
- evidence_retrieval: cut by pre-rank funnel (rank 6 of 11, top 5 kept): 1
- evidence_retrieval: the article being checked cannot corroborate itself: 1
- evidence_retrieval: cut by pre-rank funnel (rank 12 of 16, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 6 of 22, top 5 kept): 1

Without a reference link to judge by (2): fact049, fact099.

The two columns disagree on 25 of the 35 claim(s) both can judge:

| Claim | Trace only | By reference |
|---|---|---|
| fact009 | reasoning | retrieval |
| fact010 | reasoning | ranking |
| fact021 | reasoning | retrieval |
| fact036 | reasoning | ranking |
| fact038 | reasoning | ranking |
| fact064 | reasoning | retrieval |
| fact081 | reasoning | retrieval |
| fact100 | reasoning | retrieval |
| fact101 | reasoning | retrieval |
| fact107 | reasoning | retrieval |
| fact117 | reasoning | ranking |
| fact118 | reasoning | retrieval |
| fact123 | reasoning | retrieval |
| fact124 | reasoning | retrieval |
| fact125 | reasoning | retrieval |
| fact128 | reasoning | retrieval |
| fact133 | reasoning | retrieval |
| fact138 | reasoning | retrieval |
| fact141 | reasoning | retrieval |
| fact143 | reasoning | retrieval |
| fact144 | reasoning | retrieval |
| fact151 | reasoning | retrieval |
| fact153 | reasoning | retrieval |
| fact159 | reasoning | retrieval |
| fact165 | reasoning | retrieval |

## Journalist effort

Over 69 scored claims (docs/decisions/evaluation.md §Journalist effort).

| | Claims | Share [95% CI] |
|---|---|---|
| Usable without re-checking (gold, definitive, a cited source with a stance, no leak flag) | 25 | 36.2% [24.6, 47.8] |
| Confidently wrong (definitive, not gold) | 16 | 23.2% [13.0, 33.3] |

Right and definitive but citing no source with a stance: 0 (not usable: a person must still look).

No effort estimate: pass `--minutes-per-fact`, a person's median minutes per fact (the labeller's `stats` printed it until it was removed on 2026-11-17).

## Response time

Seconds per stage over the 69 scored claims, from the pipeline's own events. The model's span includes waiting for the LLM permit; the call latency under Cost is the answer time alone. A response time compares only between runs made alone on the machine. **A replay**: retrieval was not run (0 s), and the web search and page rows are the replayed run's, said again with its events.

| Stage | Claims | Median | p90 | Max | Share of the time |
|---|---|---|---|---|---|
| Entities of the claim | 69 | 0.2 | 0.2 | 0.4 | 1.4% |
| Evidence retrieval | 69 | 0.0 | 0.0 | 0.0 | 0.0% |
| of which: the web search, every query | 69 | 5.2 | 6.2 | 16.2 | 47.7% |
| of which: the page fetches | 69 | 3.8 | 12.5 | 25.4 | 46.3% |
| Ranking | 69 | 10.9 | 12.0 | 12.6 | 79.9% |
| The model's verdict (with its wait for a permit) | 67 | 2.1 | 4.7 | 6.5 | 18.7% |
| of which: waiting for the model (another claim's call) | 67 | 0.0 | 2.4 | 5.0 | 5.3% |
| of which: the model's call itself | 67 | 1.6 | 2.5 | 4.6 | 13.4% |
| Second look, where taken | 0 | n/a | n/a | n/a | 0.0% |
| Whole claim | 69 | 13.0 | 15.2 | 19.2 |  |

## Cost, latency and tokens

|  | Value |
|---|---|
| LLM calls (failed) | 321 (24) |
| Claims the model was not asked about | 2 |
| Prompt / completion tokens | 147057 / 31039 |
| Tokens per claim asked (prompt / completion) | 2194.9 / 463.3 |
| Calls with no usage reported | 0 |
| LLM call latency, median / p90 / max (s) | 0.337 / 0.583 / 3.031 |
| Claim latency, median / p90 (s) | 12.953 / 15.208 |
| Completion tokens per second | 282.5 |
| Cost | 0.0203 USD (0.0295 per 100 claims; price as of 2026-10-29) |

## Paired comparison

Baseline A: `llama3.2:3b-bench` (`1cefe7880828`, localhost:11434); candidate B: this run. Paired over the 69 claims both scored; 0 set apart on either side, 0 only in A, 0 only in B.

| Statistic | A | B | B − A | 95% CI of B − A |
|---|---|---|---|---|
| accuracy | 53.6% | 46.4% | -7.2 pts | [-21.7 pts, +7.2 pts] |
| macroF1 | 0.254 | 0.286 | +0.032 | [-0.053, +0.115] |
| coverage | 85.5% | 69.6% | -15.9 pts | [-29.0 pts, -2.9 pts] |
| selectiveAccuracy | 62.7% | 66.7% | +4.0 pts | [-11.0 pts, +18.9 pts] |
| kappa | 0.071 | 0.170 | +0.099 | [-0.089, +0.288] |

Only A right: 15; only B right: 10. An interval that excludes 0 is a difference the resampling cannot explain away.

### Retrieval: B − A

Paired over 69 claims both searched (0 only in the baseline, 0 only in the candidate).

| Metric | Pairs | Baseline | Candidate | Difference [95% CI] | Only A / only B |
|---|---|---|---|---|---|
| Reference link among candidates | 67 | 29.8% | 29.8% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Reference link among ranked evidence | 67 | 7.5% | 7.5% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Reference link among cited evidence | 67 | 6.0% | 4.5% | -1.5 pts [-7.5 pts, +3.0 pts] | 2 / 1 |
| Reference domain among candidates | 67 | 50.7% | 50.7% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Reference domain among ranked evidence | 67 | 29.8% | 29.8% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Reference domain among cited evidence | 67 | 20.9% | 11.9% | -9.0 pts [-19.4 pts, +1.5 pts] | 9 / 3 |
| Link MRR (ranked) | 67 | 4.2% | 4.2% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Domain MRR (ranked) | 67 | 12.4% | 12.4% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Claims with any ranked evidence | 69 | 100.0% | 100.0% | +0.0 pts [+0.0 pts, +0.0 pts] |  |
| Candidates per claim | 69 | 20.71 | 20.71 | +0.00 [+0.00, +0.00] |  |
| Ranked sources per claim | 69 | 4.45 | 4.45 | +0.00 [+0.00, +0.00] |  |
| Share cut at ranking (gate, cap) | 69 | 1.5% | 1.5% | +0.0 pts [+0.0 pts, +0.0 pts] |  |
| Distinct domains among ranked | 69 | 4.45 | 4.45 | +0.00 [+0.00, +0.00] |  |
| Ranked from rated domains | 69 | 9.5% | 9.5% | +0.0 pts [+0.0 pts, +0.0 pts] |  |
| Ranked from the internal corpus | 69 | 0.0% | 0.0% | +0.0 pts [+0.0 pts, +0.0 pts] |  |
| Retrieval seconds per claim | 69 | 26.62 | 0.00 | -26.62 [-28.80, -24.59] |  |
| Ranking seconds per claim | 69 | 13.77 | 9.66 | -4.11 [-5.42, -2.78] |  |
