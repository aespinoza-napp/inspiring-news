# averitec_dev_balanced · allam-2-7b · replayed evidence · replay-store

Run `8b05b93e7971` · provider `api.groq.com` · harness v1 · thresholds `d0deef88b2e7` · corpus `none` (0 points)

Dataset sha256 `68a894e2c414`, 140 rows; 140 run, 0 not run. Commits: `a9b715d0bf4d`, `d741a7046174`

Intervals: percentile 95% bootstrap over claims, 10000 resamples, seed 2026.

## AVeriTeC (the benchmark's own measure)

Four classes; every claim counts, a claim with no verdict as wrong. Labels are the fact-checkers', reviewed by the dataset's annotators.

| | Accuracy | Macro-F1 | n |
|---|---:|---:|---:|
| **This run** | **30.0%** [22.1%, 37.9%] | **0.223** [0.158, 0.285] | 140 |
| Over the claims with a working search and model | 30.0% | 0.223 | 140 |
| Always answering Refuted | 25.0% | 0.100 | 140 |

F1 by class: Supported 0.432, Refuted 0.280, Not Enough Evidence 0.179, Conflicting Evidence/Cherrypicking 0.000.

Confusion (gold rows, predicted columns; `None` is no verdict):

| gold \ predicted | Supported | Refuted | Not Enough Evidence | Conflicting Evidence/Cherrypicking | None |
|---|---:|---:|---:|---:|---:|
| Supported | 30 | 2 | 3 | 0 | 0 |
| Refuted | 21 | 7 | 7 | 0 | 0 |
| Not Enough Evidence | 29 | 1 | 5 | 0 | 0 |
| Conflicting Evidence/Cherrypicking | 24 | 5 | 6 | 0 | 0 |

### Nothing from after the claim

**Held**: no source given to the model is dated on or after its claim, by its address or its text, none is the claim's own fact-check, none is an undated fact-check, and none is a reference page as served today.

| | |
|---|---:|
| Sources given to the model | 670 |
| ... with a date before the claim | 221 |
| ... with no date (kept only under `evidence_undated: keep`) | 449 |
| ... with no date anywhere, address or text: nothing shows when these were written | 240 |
| Refused as published on or after the claim | 95 |
| Refused for a date in their text on or after the claim | 248 |
| Refused for having no date | 0 |
| Refused as a reference work rewritten since | 51 |
| Refused as an undated fact-check | 291 |
| Claims left with no evidence at all | 0 |

Not covered by this audit: a page with no date anywhere, one edited later without a trace, and what the model itself remembers from training (see a `--closed-book` run).

### Published on the same split

ClaimCheck (Putta et al., 2025), Table 1. Compare with systems using the same kind of evidence.

| System | Accuracy | Evidence |
|---|---:|---|
| ClaimCheck (Qwen3-4B) | 76.4% | web, before the claim |
| PASS-FC (GPT-4o) | 72.0% | web |
| DEFAME (GPT-4o) | 70.5% | web |
| GPT-4o + web search | 74.6% | web, leaks |
| GPT-4o mini + web search | 70.4% | web, leaks |
| Papelo (GPT-4o mini) | 41.5% | web |
| HerO (Llama 3.1 70B) | 75.2% | knowledge store |
| InFact (GPT-4o) | 72.4% | knowledge store |
| GPT-4o | 53.2% | none |
| Qwen3-4B | 52.0% | none |
| GPT-4o mini | 46.8% | none |

## Headline

| Scored claims | All | Without leak flags |
|---|---|---|
| Claims | 140 | 132 |
| Accuracy | 30.0% [22.1%, 37.9%] | 29.5% [22.0%, 37.1%] |
| Macro-F1 (gold classes) | 0.223 [0.158, 0.285] | 0.211 [0.149, 0.274] |
| Coverage (not UNVERIFIED) | 85.0% [79.3%, 90.7%] | 85.6% [79.5%, 91.7%] |
| Selective accuracy | 31.1% [22.9%, 39.3%] | 31.0% [22.6%, 39.7%] |
| Cohen's kappa vs gold | 0.067 [-0.005, 0.141] | 0.053 [-0.016, 0.129] |

## What was set apart

Never in the error rate: each would measure an outage, not the pipeline.

| Outcome | Claims | Ids |
|---|---|---|
| error | 0 |  |
| searchUnavailable | 0 |  |
| llmUnreachable | 0 |  |
| scored | 140 |  |

| Flag | Flagged | Clear | Undetermined / n.a. | Ids |
|---|---|---|---|---|
| temporalLeak (cited source newer than the claim) | 0 | 11 | 129 |  |
| verdictLeak (a ranked source is the fact-checker's own site) | 8 | 132 | 0 | averitec-dev-0076, averitec-dev-0105, averitec-dev-0324, averitec-dev-0450, averitec-dev-0480, averitec-dev-0481, averitec-dev-0482, averitec-dev-0483 |

Ranked but uncited sources newer than the claim: 0 over 0 claims (counted, not flagged). Invalid model output (scored as UNVERIFIED): 0.

## Per class (all scored claims)

| Class | Precision | Recall | F1 | Support | Predicted |
|---|---|---|---|---|---|
| TRUE | 28.8% | 85.7% | 0.432 | 35 | 104 |
| PARTIALLY_TRUE | n/a | n/a | n/a | 0 | 0 |
| MISLEADING | n/a | 0.0% | 0.000 | 35 | 0 |
| FALSE | 46.7% | 20.0% | 0.280 | 35 | 15 |
| UNVERIFIED | 23.8% | 14.3% | 0.179 | 35 | 21 |

Macro-F1 averages over the classes with gold support: TRUE, MISLEADING, FALSE, UNVERIFIED.

## Confusion matrix (gold rows, predicted columns)

| gold \ predicted | TRUE | PARTIALLY_TRUE | MISLEADING | FALSE | UNVERIFIED |
|---|---|---|---|---|---|
| TRUE | 30 | 0 | 0 | 2 | 3 |
| PARTIALLY_TRUE | 0 | 0 | 0 | 0 | 0 |
| MISLEADING | 24 | 0 | 0 | 5 | 6 |
| FALSE | 21 | 0 | 0 | 7 | 7 |
| UNVERIFIED | 29 | 0 | 0 | 1 | 5 |

## By language

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| en | 140 | 30.0% [22.1%, 37.9%] | 0.223 | 85.0% | 31.1% |

## Retrieval

140 claims searched (134 with reference links), 0 with search unavailable and 0 errors left out; 0 reference link(s) on the fact-checker's own site removed from the reference set; 6 searched claim(s) have only placeholder references ("<LINK NOT AVAILABLE>" in the set). Means with 95% bootstrap intervals over claims.

| Metric | Value |
|---|---|
| Reference link among candidates | 13.4% [8.2%, 19.4%] (n=134) |
| Reference link among ranked evidence | 5.2% [2.2%, 9.0%] (n=134) |
| Reference link among cited evidence | 3.0% [0.8%, 6.0%] (n=134) |
| Reference domain among candidates | 23.9% [17.2%, 31.3%] (n=134) |
| Reference domain among ranked evidence | 9.7% [5.2%, 14.9%] (n=134) |
| Reference domain among cited evidence | 6.0% [2.2%, 10.4%] (n=134) |
| Link MRR (ranked) | 4.5% [1.5%, 7.8%] (n=134) |
| Domain MRR (ranked) | 6.9% [3.4%, 11.0%] (n=134) |
| Claims with any ranked evidence | 100.0% [100.0%, 100.0%] (n=140) |
| Candidates per claim | 20.76 [20.26, 21.26] (n=140) |
| Ranked sources per claim | 4.79 [4.69, 4.88] (n=140) |
| Share cut at ranking (gate, cap) | 2.9% [1.4%, 4.4%] (n=140) |
| Distinct domains among ranked | 4.79 [4.69, 4.88] (n=140) |
| Ranked from rated domains | 3.6% [2.1%, 5.4%] (n=140) |
| Ranked from the internal corpus | 0.0% [0.0%, 0.0%] (n=140) |
| Fact-checker's own page ranked (x-fact) | n/a (n=0) |
| Retrieval seconds per claim | 0.00 [0.00, 0.00] (n=140) |
| Ranking seconds per claim | 29.30 [26.56, 32.09] (n=140) |

Medians: 22.00 candidates, 5.00 ranked, 0.00 s retrieval, 23.81 s ranking; 2.98 queries per claim.

Ranked sources found by: proposition 439, anchor 272, refutation 93 (a source two queries found counts for both).

References found, then cut:

- evidence_retrieval: its text states a date on or after the claim's (temporal cutoff): 3
- evidence_retrieval: published on or after the claim's date (temporal cutoff): 3
- evidence_retrieval: same domain as a higher-ranked source (foxnews.com): 1
- evidence_retrieval: cut by pre-rank funnel (rank 6 of 16, top 5 kept): 1
- evidence_retrieval: a fact-check with no date to show it predates the claim (temporal cutoff): 1
- evidence_retrieval: cut by pre-rank funnel (rank 9 of 16, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 7 of 17, top 5 kept): 1

| By dataset | Claims | With refs | Link @ranked | Domain @ranked | Any evidence |
|---|---|---|---|---|---|
| averitec | 140 | 134 | 5.2% | 9.7% | 100.0% |

| By language | Claims | With refs | Link @ranked | Domain @ranked | Any evidence |
|---|---|---|---|---|---|
| en | 140 | 134 | 5.2% | 9.7% | 100.0% |

## Stage attribution

98 wrong verdict(s) among the scored claims, each given the stage that made it (docs/decisions/evaluation.md §Stage attribution): aggregation when the model's own verdict was gold, else the first of retrieval, ranking, reasoning. Claims set apart above are never attributed.

| Stage | Trace only (n=98) | By reference (n=93) |
|---|---|---|
| retrieval | 0 (0.0%) | 74 (79.6%) |
| ranking | 0 (0.0%) | 9 (9.7%) |
| reasoning | 98 (100.0%) | 10 (10.8%) |
| aggregation | 0 (0.0%) | 0 (0.0%) |

Trace only: reasoning (averitec-dev-0009, averitec-dev-0010, averitec-dev-0011, averitec-dev-0012, averitec-dev-0015, averitec-dev-0018, averitec-dev-0023, averitec-dev-0026, averitec-dev-0033, averitec-dev-0043, averitec-dev-0047, averitec-dev-0050, averitec-dev-0058, averitec-dev-0059, averitec-dev-0060, averitec-dev-0068, averitec-dev-0073, averitec-dev-0082, averitec-dev-0096, averitec-dev-0101, averitec-dev-0105, averitec-dev-0115, averitec-dev-0143, averitec-dev-0148, averitec-dev-0150, averitec-dev-0153, averitec-dev-0156, averitec-dev-0159, averitec-dev-0164, averitec-dev-0166, averitec-dev-0175, averitec-dev-0179, averitec-dev-0182, averitec-dev-0183, averitec-dev-0191, averitec-dev-0192, averitec-dev-0206, averitec-dev-0208, averitec-dev-0209, averitec-dev-0210, averitec-dev-0220, averitec-dev-0223, averitec-dev-0225, averitec-dev-0229, averitec-dev-0233, averitec-dev-0237, averitec-dev-0243, averitec-dev-0251, averitec-dev-0256, averitec-dev-0258, averitec-dev-0259, averitec-dev-0265, averitec-dev-0269, averitec-dev-0270, averitec-dev-0280, averitec-dev-0282, averitec-dev-0283, averitec-dev-0288, averitec-dev-0289, averitec-dev-0303, averitec-dev-0306, averitec-dev-0324, averitec-dev-0328, averitec-dev-0336, averitec-dev-0339, averitec-dev-0350, averitec-dev-0354, averitec-dev-0360, averitec-dev-0361, averitec-dev-0366, averitec-dev-0368, averitec-dev-0370, averitec-dev-0375, averitec-dev-0379, averitec-dev-0381, averitec-dev-0389, averitec-dev-0394, averitec-dev-0404, averitec-dev-0411, averitec-dev-0413, averitec-dev-0421, averitec-dev-0423, averitec-dev-0427, averitec-dev-0428, averitec-dev-0435, averitec-dev-0445, averitec-dev-0448, averitec-dev-0454, averitec-dev-0457, averitec-dev-0458, averitec-dev-0460, averitec-dev-0479, averitec-dev-0480, averitec-dev-0482, averitec-dev-0483, averitec-dev-0488, averitec-dev-0496, averitec-dev-0498).

By reference: retrieval (averitec-dev-0009, averitec-dev-0011, averitec-dev-0018, averitec-dev-0023, averitec-dev-0026, averitec-dev-0033, averitec-dev-0043, averitec-dev-0047, averitec-dev-0050, averitec-dev-0058, averitec-dev-0059, averitec-dev-0068, averitec-dev-0073, averitec-dev-0101, averitec-dev-0115, averitec-dev-0150, averitec-dev-0156, averitec-dev-0159, averitec-dev-0166, averitec-dev-0175, averitec-dev-0179, averitec-dev-0182, averitec-dev-0183, averitec-dev-0191, averitec-dev-0192, averitec-dev-0206, averitec-dev-0208, averitec-dev-0209, averitec-dev-0210, averitec-dev-0220, averitec-dev-0225, averitec-dev-0229, averitec-dev-0233, averitec-dev-0237, averitec-dev-0251, averitec-dev-0258, averitec-dev-0265, averitec-dev-0269, averitec-dev-0270, averitec-dev-0280, averitec-dev-0282, averitec-dev-0283, averitec-dev-0288, averitec-dev-0303, averitec-dev-0306, averitec-dev-0328, averitec-dev-0336, averitec-dev-0339, averitec-dev-0350, averitec-dev-0354, averitec-dev-0366, averitec-dev-0368, averitec-dev-0370, averitec-dev-0375, averitec-dev-0379, averitec-dev-0389, averitec-dev-0394, averitec-dev-0404, averitec-dev-0411, averitec-dev-0413, averitec-dev-0423, averitec-dev-0427, averitec-dev-0428, averitec-dev-0435, averitec-dev-0445, averitec-dev-0448, averitec-dev-0457, averitec-dev-0458, averitec-dev-0460, averitec-dev-0479, averitec-dev-0482, averitec-dev-0483, averitec-dev-0488, averitec-dev-0498); ranking (averitec-dev-0010, averitec-dev-0015, averitec-dev-0082, averitec-dev-0164, averitec-dev-0243, averitec-dev-0259, averitec-dev-0421, averitec-dev-0454, averitec-dev-0480); reasoning (averitec-dev-0012, averitec-dev-0060, averitec-dev-0105, averitec-dev-0143, averitec-dev-0148, averitec-dev-0289, averitec-dev-0324, averitec-dev-0360, averitec-dev-0361, averitec-dev-0496).

By reference, why sources were cut on the claims attributed to ranking:

- evidence_retrieval: a fact-check with no date to show it predates the claim (temporal cutoff): 3
- evidence_retrieval: its text states a date on or after the claim's (temporal cutoff): 3
- evidence_retrieval: same domain as a higher-ranked source (cdc.gov): 2
- evidence_retrieval: cut by pre-rank funnel (rank 15 of 18, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 17 of 18, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 13 of 13, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 6 of 10, top 5 kept): 1
- evidence_retrieval: published on or after the claim's date (temporal cutoff): 1

Without a reference link to judge by (5): averitec-dev-0096, averitec-dev-0153, averitec-dev-0223, averitec-dev-0256, averitec-dev-0381.

The two columns disagree on 83 of the 93 claim(s) both can judge:

| Claim | Trace only | By reference |
|---|---|---|
| averitec-dev-0009 | reasoning | retrieval |
| averitec-dev-0010 | reasoning | ranking |
| averitec-dev-0011 | reasoning | retrieval |
| averitec-dev-0015 | reasoning | ranking |
| averitec-dev-0018 | reasoning | retrieval |
| averitec-dev-0023 | reasoning | retrieval |
| averitec-dev-0026 | reasoning | retrieval |
| averitec-dev-0033 | reasoning | retrieval |
| averitec-dev-0043 | reasoning | retrieval |
| averitec-dev-0047 | reasoning | retrieval |
| averitec-dev-0050 | reasoning | retrieval |
| averitec-dev-0058 | reasoning | retrieval |
| averitec-dev-0059 | reasoning | retrieval |
| averitec-dev-0068 | reasoning | retrieval |
| averitec-dev-0073 | reasoning | retrieval |
| averitec-dev-0082 | reasoning | ranking |
| averitec-dev-0101 | reasoning | retrieval |
| averitec-dev-0115 | reasoning | retrieval |
| averitec-dev-0150 | reasoning | retrieval |
| averitec-dev-0156 | reasoning | retrieval |
| averitec-dev-0159 | reasoning | retrieval |
| averitec-dev-0164 | reasoning | ranking |
| averitec-dev-0166 | reasoning | retrieval |
| averitec-dev-0175 | reasoning | retrieval |
| averitec-dev-0179 | reasoning | retrieval |
| averitec-dev-0182 | reasoning | retrieval |
| averitec-dev-0183 | reasoning | retrieval |
| averitec-dev-0191 | reasoning | retrieval |
| averitec-dev-0192 | reasoning | retrieval |
| averitec-dev-0206 | reasoning | retrieval |
| averitec-dev-0208 | reasoning | retrieval |
| averitec-dev-0209 | reasoning | retrieval |
| averitec-dev-0210 | reasoning | retrieval |
| averitec-dev-0220 | reasoning | retrieval |
| averitec-dev-0225 | reasoning | retrieval |
| averitec-dev-0229 | reasoning | retrieval |
| averitec-dev-0233 | reasoning | retrieval |
| averitec-dev-0237 | reasoning | retrieval |
| averitec-dev-0243 | reasoning | ranking |
| averitec-dev-0251 | reasoning | retrieval |
| averitec-dev-0258 | reasoning | retrieval |
| averitec-dev-0259 | reasoning | ranking |
| averitec-dev-0265 | reasoning | retrieval |
| averitec-dev-0269 | reasoning | retrieval |
| averitec-dev-0270 | reasoning | retrieval |
| averitec-dev-0280 | reasoning | retrieval |
| averitec-dev-0282 | reasoning | retrieval |
| averitec-dev-0283 | reasoning | retrieval |
| averitec-dev-0288 | reasoning | retrieval |
| averitec-dev-0303 | reasoning | retrieval |
| averitec-dev-0306 | reasoning | retrieval |
| averitec-dev-0328 | reasoning | retrieval |
| averitec-dev-0336 | reasoning | retrieval |
| averitec-dev-0339 | reasoning | retrieval |
| averitec-dev-0350 | reasoning | retrieval |
| averitec-dev-0354 | reasoning | retrieval |
| averitec-dev-0366 | reasoning | retrieval |
| averitec-dev-0368 | reasoning | retrieval |
| averitec-dev-0370 | reasoning | retrieval |
| averitec-dev-0375 | reasoning | retrieval |
| averitec-dev-0379 | reasoning | retrieval |
| averitec-dev-0389 | reasoning | retrieval |
| averitec-dev-0394 | reasoning | retrieval |
| averitec-dev-0404 | reasoning | retrieval |
| averitec-dev-0411 | reasoning | retrieval |
| averitec-dev-0413 | reasoning | retrieval |
| averitec-dev-0421 | reasoning | ranking |
| averitec-dev-0423 | reasoning | retrieval |
| averitec-dev-0427 | reasoning | retrieval |
| averitec-dev-0428 | reasoning | retrieval |
| averitec-dev-0435 | reasoning | retrieval |
| averitec-dev-0445 | reasoning | retrieval |
| averitec-dev-0448 | reasoning | retrieval |
| averitec-dev-0454 | reasoning | ranking |
| averitec-dev-0457 | reasoning | retrieval |
| averitec-dev-0458 | reasoning | retrieval |
| averitec-dev-0460 | reasoning | retrieval |
| averitec-dev-0479 | reasoning | retrieval |
| averitec-dev-0480 | reasoning | ranking |
| averitec-dev-0482 | reasoning | retrieval |
| averitec-dev-0483 | reasoning | retrieval |
| averitec-dev-0488 | reasoning | retrieval |
| averitec-dev-0498 | reasoning | retrieval |

## Journalist effort

Over 140 scored claims (docs/decisions/evaluation.md §Journalist effort).

| | Claims | Share [95% CI] |
|---|---|---|
| Usable without re-checking (gold, definitive, a cited source with a stance, no leak flag) | 35 | 25.0% [17.9, 32.1] |
| Confidently wrong (definitive, not gold) | 82 | 58.6% [50.7, 66.4] |

Right and definitive but citing no source with a stance: 0 (not usable: a person must still look).

No effort estimate: pass `--minutes-per-fact`, a person's median minutes per fact (the labeller's `stats` printed it until it was removed on 2026-11-17).

## Response time

Seconds per stage over the 140 scored claims, from the pipeline's own events. The model's span includes waiting for the LLM permit; the call latency under Cost is the answer time alone. A response time compares only between runs made alone on the machine. **A replay**: retrieval was not run (0 s), and the web search and page rows are the replayed run's, said again with its events.

| Stage | Claims | Median | p90 | Max | Share of the time |
|---|---|---|---|---|---|
| Entities of the claim | 140 | 0.3 | 1.0 | 2.9 | 1.5% |
| Evidence retrieval | 140 | 0.0 | 0.0 | 0.0 | 0.0% |
| of which: the web search, every query | 140 | 1.5 | 3.1 | 7.2 | 5.6% |
| of which: the page fetches | 140 | 0.0 | 0.0 | 0.0 | 0.0% |
| Ranking | 140 | 23.8 | 52.3 | 95.6 | 91.9% |
| The model's verdict (with its wait for a permit) | 138 | 1.5 | 2.7 | 14.6 | 6.6% |
| of which: waiting for the model (another claim's call) | 138 | 0.0 | 0.0 | 13.0 | 1.8% |
| of which: the model's call itself | 138 | 1.4 | 1.8 | 6.8 | 4.5% |
| Second look, where taken | 0 | n/a | n/a | n/a | 0.0% |
| Whole claim | 140 | 26.6 | 54.0 | 98.6 |  |

## Cost, latency and tokens

|  | Value |
|---|---|
| LLM calls (failed) | 694 (43) |
| Claims the model was not asked about | 2 |
| Prompt / completion tokens | 310763 / 26860 |
| Tokens per claim asked (prompt / completion) | 2251.9 / 194.6 |
| Calls with no usage reported | 0 |
| LLM call latency, median / p90 / max (s) | 0.282 / 0.386 / 5.523 |
| Claim latency, median / p90 (s) | 26.633 / 53.981 |
| Completion tokens per second | 137.9 |
| Cost | n/a (no price given, or tokens unknown) |

## Paired comparison

Baseline A: `llama3.2:3b-bench` (`1ee9810b5fa1`, localhost:11434); candidate B: this run. Paired over the 140 claims both scored; 0 set apart on either side, 0 only in A, 0 only in B.

| Statistic | A | B | B − A | 95% CI of B − A |
|---|---|---|---|---|
| accuracy | 30.7% | 30.0% | -0.7 pts | [-10.0 pts, +8.6 pts] |
| macroF1 | 0.251 | 0.223 | -0.029 | [-0.109, +0.051] |
| coverage | 82.1% | 85.0% | +2.9 pts | [-5.7 pts, +11.4 pts] |
| selectiveAccuracy | 30.4% | 31.1% | +0.7 pts | [-8.5 pts, +9.9 pts] |
| kappa | 0.076 | 0.067 | -0.010 | [-0.111, +0.088] |

Only A right: 23; only B right: 22. An interval that excludes 0 is a difference the resampling cannot explain away.

### Retrieval: B − A

Paired over 140 claims both searched (0 only in the baseline, 0 only in the candidate).

| Metric | Pairs | Baseline | Candidate | Difference [95% CI] | Only A / only B |
|---|---|---|---|---|---|
| Reference link among candidates | 134 | 13.4% | 13.4% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Reference link among ranked evidence | 134 | 5.2% | 5.2% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Reference link among cited evidence | 134 | 4.5% | 3.0% | -1.5 pts [-3.7 pts, +0.0 pts] | 2 / 0 |
| Reference domain among candidates | 134 | 23.9% | 23.9% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Reference domain among ranked evidence | 134 | 9.7% | 9.7% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Reference domain among cited evidence | 134 | 6.7% | 6.0% | -0.8 pts [-3.7 pts, +2.2 pts] | 3 / 2 |
| Link MRR (ranked) | 134 | 4.5% | 4.5% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Domain MRR (ranked) | 134 | 6.9% | 6.9% | +0.0 pts [+0.0 pts, +0.0 pts] | 0 / 0 |
| Claims with any ranked evidence | 140 | 100.0% | 100.0% | +0.0 pts [+0.0 pts, +0.0 pts] |  |
| Candidates per claim | 140 | 20.76 | 20.76 | +0.00 [+0.00, +0.00] |  |
| Ranked sources per claim | 140 | 4.79 | 4.79 | +0.00 [+0.00, +0.00] |  |
| Share cut at ranking (gate, cap) | 140 | 2.9% | 2.9% | +0.0 pts [+0.0 pts, +0.0 pts] |  |
| Distinct domains among ranked | 140 | 4.79 | 4.79 | +0.00 [+0.00, +0.00] |  |
| Ranked from rated domains | 140 | 3.6% | 3.6% | +0.0 pts [+0.0 pts, +0.0 pts] |  |
| Ranked from the internal corpus | 140 | 0.0% | 0.0% | +0.0 pts [+0.0 pts, +0.0 pts] |  |
| Retrieval seconds per claim | 140 | 16.26 | 0.00 | -16.26 [-17.94, -14.69] |  |
| Ranking seconds per claim | 140 | 9.88 | 29.30 | +19.42 [+16.67, +22.22] |  |
