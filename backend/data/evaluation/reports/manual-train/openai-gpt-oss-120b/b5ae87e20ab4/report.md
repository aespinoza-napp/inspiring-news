# manual-train · openai/gpt-oss-120b · replayed evidence

Run `b5ae87e20ab4` · provider `api.groq.com` · harness v1 · thresholds `479d8a495974` · corpus `snapshot` (1 points)

Dataset sha256 `b261d136c662`, 69 rows; 69 run, 0 not run. Commits: `4946ccdb1227`

Intervals: percentile 95% bootstrap over claims, 10000 resamples, seed 2026.

## Headline

| Scored claims | All | Without leak flags |
|---|---|---|
| Claims | 69 | 55 |
| Accuracy | 47.8% [36.2%, 59.4%] | 49.1% [36.4%, 61.8%] |
| Macro-F1 (gold classes) | 0.327 [0.250, 0.397] | 0.340 [0.252, 0.415] |
| Coverage (not UNVERIFIED) | 62.3% [50.7%, 73.9%] | 60.0% [47.3%, 72.7%] |
| Selective accuracy | 74.4% [61.0%, 87.0%] | 78.8% [63.9%, 91.7%] |
| Cohen's kappa vs gold | 0.219 [0.070, 0.363] | 0.222 [0.045, 0.389] |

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
| temporalLeak (cited source newer than the claim) | 14 | 41 | 14 | fact009, fact012, fact038, fact090, fact099, fact115, fact125, fact129, fact132, fact138, fact145, fact146, fact162, fact169 |
| verdictLeak (a ranked source is the fact-checker's own site) | 0 | 0 | 69 |  |

Ranked but uncited sources newer than the claim: 28 over 23 claims (counted, not flagged). Invalid model output (scored as UNVERIFIED): 0.

## Per class (all scored claims)

| Class | Precision | Recall | F1 | Support | Predicted |
|---|---|---|---|---|---|
| TRUE | 84.6% | 48.9% | 0.620 | 45 | 26 |
| PARTIALLY_TRUE | n/a | 0.0% | 0.000 | 3 | 0 |
| MISLEADING | n/a | n/a | n/a | 0 | 0 |
| FALSE | 58.8% | 66.7% | 0.625 | 15 | 17 |
| UNVERIFIED | 3.8% | 16.7% | 0.062 | 6 | 26 |

Macro-F1 averages over the classes with gold support: TRUE, PARTIALLY_TRUE, FALSE, UNVERIFIED.

## Confusion matrix (gold rows, predicted columns)

| gold \ predicted | TRUE | PARTIALLY_TRUE | MISLEADING | FALSE | UNVERIFIED |
|---|---|---|---|---|---|
| TRUE | 22 | 0 | 0 | 4 | 19 |
| PARTIALLY_TRUE | 0 | 0 | 0 | 1 | 2 |
| MISLEADING | 0 | 0 | 0 | 0 | 0 |
| FALSE | 1 | 0 | 0 | 10 | 4 |
| UNVERIFIED | 3 | 0 | 0 | 2 | 1 |

## By language

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| en | 48 | 47.9% [33.3%, 62.5%] | 0.329 | 62.5% | 73.3% |
| es | 21 | 47.6% [28.6%, 66.7%] | 0.317 | 61.9% | 76.9% |

## By topicGroup

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| culture | 10 | 70.0% [40.0%, 100.0%] | 0.817 | 70.0% | 100.0% |
| environment | 16 | 31.2% [12.5%, 56.2%] | 0.226 | 62.5% | 50.0% |
| health | 15 | 53.3% [26.7%, 80.0%] | 0.494 | 60.0% | 88.9% |
| science | 17 | 52.9% [29.4%, 76.5%] | 0.372 | 58.8% | 80.0% |
| society | 11 | 36.4% [9.1%, 63.6%] | 0.333 | 63.6% | 57.1% |

## By claimType

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| factual | 37 | 59.5% [43.2%, 75.7%] | 0.492 | 64.9% | 91.7% |
| interpretive | 3 | 100.0% [100.0%, 100.0%] | 1.000 | 100.0% | 100.0% |
| numerical | 29 | 27.6% [10.3%, 44.8%] | 0.223 | 55.2% | 43.8% |

## By sourceTier

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| press_release | 1 | 100.0% [100.0%, 100.0%] | 1.000 | 100.0% | 100.0% |
| primary | 43 | 41.9% [27.9%, 55.8%] | 0.309 | 58.1% | 72.0% |
| reference_media | 25 | 56.0% [36.0%, 76.0%] | 0.361 | 68.0% | 76.5% |

## By origin

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| mutated | 15 | 66.7% [40.0%, 86.7%] | 0.800 | 73.3% | 90.9% |
| natural | 54 | 42.6% [29.6%, 55.6%] | 0.233 | 59.3% | 68.8% |

## Retrieval

69 claims searched (67 with reference links), 0 with search unavailable and 0 errors left out; 0 reference link(s) on the fact-checker's own site removed from the reference set; 0 searched claim(s) have only placeholder references ("<LINK NOT AVAILABLE>" in the set). Means with 95% bootstrap intervals over claims.

| Metric | Value |
|---|---|
| Reference link among candidates | 29.8% [19.4%, 41.8%] (n=67) |
| Reference link among ranked evidence | 7.5% [1.5%, 14.9%] (n=67) |
| Reference link among cited evidence | 6.0% [1.5%, 11.9%] (n=67) |
| Reference domain among candidates | 50.7% [38.8%, 62.7%] (n=67) |
| Reference domain among ranked evidence | 29.8% [19.4%, 40.3%] (n=67) |
| Reference domain among cited evidence | 14.9% [7.5%, 23.9%] (n=67) |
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
| Ranking seconds per claim | 8.69 [8.00, 9.38] (n=69) |

Medians: 21.00 candidates, 5.00 ranked, 0.00 s retrieval, 9.56 s ranking; 3.00 queries per claim.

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

36 wrong verdict(s) among the scored claims, each given the stage that made it (docs/decisions/evaluation.md §Stage attribution): aggregation when the model's own verdict was gold, else the first of retrieval, ranking, reasoning. Claims set apart above are never attributed.

| Stage | Trace only (n=36) | By reference (n=35) |
|---|---|---|
| retrieval | 0 (0.0%) | 23 (65.7%) |
| ranking | 0 (0.0%) | 5 (14.3%) |
| reasoning | 36 (100.0%) | 7 (20.0%) |
| aggregation | 0 (0.0%) | 0 (0.0%) |

Trace only: reasoning (fact009, fact010, fact011, fact016, fact020, fact021, fact037, fact038, fact063, fact064, fact066, fact081, fact099, fact100, fact101, fact107, fact117, fact118, fact123, fact124, fact125, fact127, fact128, fact129, fact132, fact138, fact139, fact141, fact143, fact144, fact146, fact151, fact153, fact159, fact165, fact172).

By reference: retrieval (fact009, fact020, fact021, fact064, fact081, fact100, fact101, fact107, fact118, fact123, fact124, fact125, fact127, fact128, fact132, fact138, fact141, fact143, fact144, fact151, fact153, fact159, fact165); ranking (fact010, fact038, fact117, fact146, fact172); reasoning (fact011, fact016, fact037, fact063, fact066, fact129, fact139).

By reference, why sources were cut on the claims attributed to ranking:

- evidence_retrieval: same domain as a higher-ranked source (who.int): 4
- evidence_retrieval: the article being checked cannot corroborate itself: 2
- evidence_retrieval: same domain as a higher-ranked source (wikipedia.org): 2
- evidence_retrieval: cut by pre-rank funnel (rank 6 of 11, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 6 of 22, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 12 of 18, top 5 kept): 1

Without a reference link to judge by (1): fact099.

The two columns disagree on 28 of the 35 claim(s) both can judge:

| Claim | Trace only | By reference |
|---|---|---|
| fact009 | reasoning | retrieval |
| fact010 | reasoning | ranking |
| fact020 | reasoning | retrieval |
| fact021 | reasoning | retrieval |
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
| fact127 | reasoning | retrieval |
| fact128 | reasoning | retrieval |
| fact132 | reasoning | retrieval |
| fact138 | reasoning | retrieval |
| fact141 | reasoning | retrieval |
| fact143 | reasoning | retrieval |
| fact144 | reasoning | retrieval |
| fact146 | reasoning | ranking |
| fact151 | reasoning | retrieval |
| fact153 | reasoning | retrieval |
| fact159 | reasoning | retrieval |
| fact165 | reasoning | retrieval |
| fact172 | reasoning | ranking |

## Journalist effort

Over 69 scored claims (docs/decisions/evaluation.md §Journalist effort).

| | Claims | Share [95% CI] |
|---|---|---|
| Usable without re-checking (gold, definitive, a cited source with a stance, no leak flag) | 26 | 37.7% [26.1, 49.3] |
| Confidently wrong (definitive, not gold) | 11 | 15.9% [7.2, 24.6] |

Right and definitive but citing no source with a stance: 0 (not usable: a person must still look).

No effort estimate: pass `--minutes-per-fact`, a person's median minutes per fact (the labeller's `stats` printed it until it was removed on 2026-11-17).

## Response time

Seconds per stage over the 69 scored claims, from the pipeline's own events. The model's span includes waiting for the LLM permit; the call latency under Cost is the answer time alone. A response time compares only between runs made alone on the machine. **A replay**: retrieval was not run (0 s), and the web search and page rows are the replayed run's, said again with its events.

| Stage | Claims | Median | p90 | Max | Share of the time |
|---|---|---|---|---|---|
| Entities of the claim | 69 | 0.1 | 0.2 | 0.2 | 0.8% |
| Evidence retrieval | 69 | 0.0 | 0.0 | 0.0 | 0.0% |
| of which: the web search, every query | 69 | 5.2 | 6.2 | 16.2 | 38.1% |
| of which: the page fetches | 69 | 3.8 | 12.5 | 25.4 | 37.0% |
| Ranking | 69 | 9.6 | 11.8 | 12.7 | 57.5% |
| The model's verdict (with its wait for a permit) | 67 | 3.2 | 6.9 | 187.4 | 41.7% |
| of which: waiting for the model (another claim's call) | 67 | 0.0 | 3.0 | 7.0 | 5.0% |
| of which: the model's call itself | 67 | 2.7 | 5.3 | 181.9 | 36.5% |
| Second look, where taken | 0 | n/a | n/a | n/a | 0.0% |
| Whole claim | 69 | 13.1 | 16.1 | 191.8 |  |

## Cost, latency and tokens

|  | Value |
|---|---|
| LLM calls (failed) | 325 (28) |
| Claims the model was not asked about | 2 |
| Prompt / completion tokens | 147057 / 31220 |
| Tokens per claim asked (prompt / completion) | 2194.9 / 466.0 |
| Calls with no usage reported | 0 |
| LLM call latency, median / p90 / max (s) | 0.524 / 1.306 / 4.004 |
| Claim latency, median / p90 (s) | 13.149 / 16.054 |
| Completion tokens per second | 156.4 |
| Cost | 0.0408 USD (0.0591 per 100 claims; price as of 2026-10-29) |

## Paired comparison

Baseline A: `llama3.2:3b-bench` (`1cefe7880828`, localhost:11434); candidate B: this run. Paired over the 69 claims both scored; 0 set apart on either side, 0 only in A, 0 only in B.

| Statistic | A | B | B − A | 95% CI of B − A |
|---|---|---|---|---|
| accuracy | 53.6% | 47.8% | -5.8 pts | [-20.3 pts, +8.7 pts] |
| macroF1 | 0.254 | 0.327 | +0.072 | [-0.010, +0.158] |
| coverage | 85.5% | 62.3% | -23.2 pts | [-36.2 pts, -10.1 pts] |
| selectiveAccuracy | 62.7% | 74.4% | +11.7 pts | [-2.7 pts, +26.5 pts] |
| kappa | 0.071 | 0.219 | +0.148 | [-0.025, +0.323] |

Only A right: 14; only B right: 10. An interval that excludes 0 is a difference the resampling cannot explain away.

### Retrieval: B − A

Paired over 69 claims both searched (0 only in the baseline, 0 only in the candidate).

| Metric | Pairs | Baseline | Candidate | Difference [95% CI] | Only A / only B |
|---|---|---|---|---|---|
| Reference link among candidates | 67 | 29.8% | 29.8% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Reference link among ranked evidence | 67 | 7.5% | 7.5% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Reference link among cited evidence | 67 | 6.0% | 6.0% | +0.0 pts [-4.5 pts, +4.5 pts] | 1 / 1 |
| Reference domain among candidates | 67 | 50.7% | 50.7% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Reference domain among ranked evidence | 67 | 29.8% | 29.8% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Reference domain among cited evidence | 67 | 20.9% | 14.9% | -6.0 pts [-14.9 pts, +1.5 pts] | 6 / 2 |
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
| Ranking seconds per claim | 69 | 13.77 | 8.69 | -5.08 [-6.45, -3.71] |  |
