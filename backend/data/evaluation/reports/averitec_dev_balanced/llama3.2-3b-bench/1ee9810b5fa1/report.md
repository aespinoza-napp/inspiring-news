# averitec_dev_balanced · llama3.2:3b-bench · knowledge-store

Run `1ee9810b5fa1` · provider `localhost:11434` · harness v1 · thresholds `d0deef88b2e7` · corpus `none` (0 points)

Dataset sha256 `68a894e2c414`, 140 rows; 140 run, 0 not run. Commits: `0163ff2bf81a`, `a9b715d0bf4d`, `d8842946744c`

Intervals: percentile 95% bootstrap over claims, 10000 resamples, seed 2026.

## AVeriTeC (the benchmark's own measure)

Four classes; every claim counts, a claim with no verdict as wrong. Labels are the fact-checkers', reviewed by the dataset's annotators.

| | Accuracy | Macro-F1 | n |
|---|---:|---:|---:|
| **This run** | **30.7%** [22.9%, 38.6%] | **0.251** [0.188, 0.313] | 140 |
| Over the claims with a working search and model | 30.7% | 0.251 | 140 |
| Always answering Refuted | 25.0% | 0.100 | 140 |

F1 by class: Supported 0.316, Refuted 0.422, Not Enough Evidence 0.267, Conflicting Evidence/Cherrypicking 0.000.

Confusion (gold rows, predicted columns; `None` is no verdict):

| gold \ predicted | Supported | Refuted | Not Enough Evidence | Conflicting Evidence/Cherrypicking | None |
|---|---:|---:|---:|---:|---:|
| Supported | 12 | 18 | 5 | 0 | 0 |
| Refuted | 7 | 23 | 5 | 0 | 0 |
| Not Enough Evidence | 14 | 13 | 8 | 0 | 0 |
| Conflicting Evidence/Cherrypicking | 8 | 20 | 7 | 0 | 0 |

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
| Accuracy | 30.7% [22.9%, 38.6%] | 30.3% [22.7%, 38.6%] |
| Macro-F1 (gold classes) | 0.251 [0.188, 0.312] | 0.248 [0.184, 0.311] |
| Coverage (not UNVERIFIED) | 82.1% [75.7%, 88.6%] | 81.1% [74.2%, 87.9%] |
| Selective accuracy | 30.4% [22.1%, 38.8%] | 29.9% [21.5%, 38.8%] |
| Cohen's kappa vs gold | 0.076 [-0.012, 0.165] | 0.068 [-0.022, 0.162] |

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
| temporalLeak (cited source newer than the claim) | 0 | 13 | 127 |  |
| verdictLeak (a ranked source is the fact-checker's own site) | 8 | 132 | 0 | averitec-dev-0076, averitec-dev-0105, averitec-dev-0324, averitec-dev-0450, averitec-dev-0480, averitec-dev-0481, averitec-dev-0482, averitec-dev-0483 |

Ranked but uncited sources newer than the claim: 0 over 0 claims (counted, not flagged). Invalid model output (scored as UNVERIFIED): 0.

## Per class (all scored claims)

| Class | Precision | Recall | F1 | Support | Predicted |
|---|---|---|---|---|---|
| TRUE | 29.3% | 34.3% | 0.316 | 35 | 41 |
| PARTIALLY_TRUE | n/a | n/a | n/a | 0 | 0 |
| MISLEADING | n/a | 0.0% | 0.000 | 35 | 0 |
| FALSE | 31.1% | 65.7% | 0.422 | 35 | 74 |
| UNVERIFIED | 32.0% | 22.9% | 0.267 | 35 | 25 |

Macro-F1 averages over the classes with gold support: TRUE, MISLEADING, FALSE, UNVERIFIED.

## Confusion matrix (gold rows, predicted columns)

| gold \ predicted | TRUE | PARTIALLY_TRUE | MISLEADING | FALSE | UNVERIFIED |
|---|---|---|---|---|---|
| TRUE | 12 | 0 | 0 | 18 | 5 |
| PARTIALLY_TRUE | 0 | 0 | 0 | 0 | 0 |
| MISLEADING | 8 | 0 | 0 | 20 | 7 |
| FALSE | 7 | 0 | 0 | 23 | 5 |
| UNVERIFIED | 14 | 0 | 0 | 13 | 8 |

## By language

| Value | n | Accuracy | Macro-F1 | Coverage | Selective acc. |
|---|---|---|---|---|---|
| en | 140 | 30.7% [22.9%, 38.6%] | 0.251 | 82.1% | 30.4% |

## Retrieval

140 claims searched (134 with reference links), 0 with search unavailable and 0 errors left out; 0 reference link(s) on the fact-checker's own site removed from the reference set; 6 searched claim(s) have only placeholder references ("<LINK NOT AVAILABLE>" in the set). Means with 95% bootstrap intervals over claims.

| Metric | Value |
|---|---|
| Reference link among candidates | 13.4% [8.2%, 19.4%] (n=134) |
| Reference link among ranked evidence | 5.2% [2.2%, 9.0%] (n=134) |
| Reference link among cited evidence | 4.5% [1.5%, 8.2%] (n=134) |
| Reference domain among candidates | 23.9% [17.2%, 31.3%] (n=134) |
| Reference domain among ranked evidence | 9.7% [5.2%, 14.9%] (n=134) |
| Reference domain among cited evidence | 6.7% [3.0%, 11.2%] (n=134) |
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
| Retrieval seconds per claim | 16.26 [14.69, 17.94] (n=140) |
| Ranking seconds per claim | 9.88 [8.98, 10.85] (n=140) |

Medians: 22.00 candidates, 5.00 ranked, 13.04 s retrieval, 8.51 s ranking; 2.98 queries per claim.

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

97 wrong verdict(s) among the scored claims, each given the stage that made it (docs/decisions/evaluation.md §Stage attribution): aggregation when the model's own verdict was gold, else the first of retrieval, ranking, reasoning. Claims set apart above are never attributed.

| Stage | Trace only (n=97) | By reference (n=93) |
|---|---|---|
| retrieval | 0 (0.0%) | 71 (76.3%) |
| ranking | 0 (0.0%) | 11 (11.8%) |
| reasoning | 97 (100.0%) | 11 (11.8%) |
| aggregation | 0 (0.0%) | 0 (0.0%) |

Trace only: reasoning (averitec-dev-0009, averitec-dev-0010, averitec-dev-0011, averitec-dev-0012, averitec-dev-0015, averitec-dev-0018, averitec-dev-0025, averitec-dev-0026, averitec-dev-0033, averitec-dev-0043, averitec-dev-0047, averitec-dev-0050, averitec-dev-0058, averitec-dev-0059, averitec-dev-0060, averitec-dev-0066, averitec-dev-0068, averitec-dev-0073, averitec-dev-0076, averitec-dev-0082, averitec-dev-0096, averitec-dev-0101, averitec-dev-0110, averitec-dev-0115, averitec-dev-0135, averitec-dev-0143, averitec-dev-0147, averitec-dev-0148, averitec-dev-0150, averitec-dev-0153, averitec-dev-0155, averitec-dev-0156, averitec-dev-0159, averitec-dev-0161, averitec-dev-0164, averitec-dev-0166, averitec-dev-0175, averitec-dev-0182, averitec-dev-0183, averitec-dev-0186, averitec-dev-0192, averitec-dev-0206, averitec-dev-0208, averitec-dev-0210, averitec-dev-0215, averitec-dev-0219, averitec-dev-0223, averitec-dev-0229, averitec-dev-0235, averitec-dev-0237, averitec-dev-0241, averitec-dev-0255, averitec-dev-0258, averitec-dev-0259, averitec-dev-0262, averitec-dev-0267, averitec-dev-0269, averitec-dev-0281, averitec-dev-0283, averitec-dev-0288, averitec-dev-0289, averitec-dev-0303, averitec-dev-0306, averitec-dev-0324, averitec-dev-0327, averitec-dev-0336, averitec-dev-0342, averitec-dev-0350, averitec-dev-0360, averitec-dev-0361, averitec-dev-0366, averitec-dev-0368, averitec-dev-0369, averitec-dev-0370, averitec-dev-0374, averitec-dev-0375, averitec-dev-0381, averitec-dev-0389, averitec-dev-0394, averitec-dev-0404, averitec-dev-0406, averitec-dev-0413, averitec-dev-0423, averitec-dev-0427, averitec-dev-0428, averitec-dev-0435, averitec-dev-0448, averitec-dev-0454, averitec-dev-0457, averitec-dev-0458, averitec-dev-0479, averitec-dev-0480, averitec-dev-0482, averitec-dev-0483, averitec-dev-0488, averitec-dev-0496, averitec-dev-0498).

By reference: retrieval (averitec-dev-0009, averitec-dev-0011, averitec-dev-0018, averitec-dev-0025, averitec-dev-0026, averitec-dev-0033, averitec-dev-0043, averitec-dev-0047, averitec-dev-0050, averitec-dev-0058, averitec-dev-0059, averitec-dev-0066, averitec-dev-0068, averitec-dev-0073, averitec-dev-0076, averitec-dev-0101, averitec-dev-0110, averitec-dev-0115, averitec-dev-0135, averitec-dev-0147, averitec-dev-0150, averitec-dev-0155, averitec-dev-0156, averitec-dev-0159, averitec-dev-0166, averitec-dev-0175, averitec-dev-0182, averitec-dev-0183, averitec-dev-0186, averitec-dev-0192, averitec-dev-0206, averitec-dev-0208, averitec-dev-0210, averitec-dev-0215, averitec-dev-0219, averitec-dev-0229, averitec-dev-0235, averitec-dev-0237, averitec-dev-0241, averitec-dev-0255, averitec-dev-0258, averitec-dev-0267, averitec-dev-0269, averitec-dev-0283, averitec-dev-0288, averitec-dev-0303, averitec-dev-0306, averitec-dev-0327, averitec-dev-0336, averitec-dev-0350, averitec-dev-0366, averitec-dev-0368, averitec-dev-0370, averitec-dev-0374, averitec-dev-0375, averitec-dev-0389, averitec-dev-0394, averitec-dev-0404, averitec-dev-0413, averitec-dev-0423, averitec-dev-0427, averitec-dev-0428, averitec-dev-0435, averitec-dev-0448, averitec-dev-0457, averitec-dev-0458, averitec-dev-0479, averitec-dev-0482, averitec-dev-0483, averitec-dev-0488, averitec-dev-0498); ranking (averitec-dev-0010, averitec-dev-0015, averitec-dev-0082, averitec-dev-0164, averitec-dev-0259, averitec-dev-0262, averitec-dev-0281, averitec-dev-0369, averitec-dev-0406, averitec-dev-0454, averitec-dev-0480); reasoning (averitec-dev-0012, averitec-dev-0060, averitec-dev-0143, averitec-dev-0148, averitec-dev-0161, averitec-dev-0289, averitec-dev-0324, averitec-dev-0342, averitec-dev-0360, averitec-dev-0361, averitec-dev-0496).

By reference, why sources were cut on the claims attributed to ranking:

- evidence_retrieval: a fact-check with no date to show it predates the claim (temporal cutoff): 3
- evidence_retrieval: published on or after the claim's date (temporal cutoff): 3
- evidence_retrieval: its text states a date on or after the claim's (temporal cutoff): 2
- evidence_retrieval: cut by pre-rank funnel (rank 15 of 18, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 17 of 18, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 9 of 16, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 10 of 16, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 9 of 11, top 5 kept): 1
- evidence_retrieval: cut by pre-rank funnel (rank 6 of 10, top 5 kept): 1

Without a reference link to judge by (4): averitec-dev-0096, averitec-dev-0153, averitec-dev-0223, averitec-dev-0381.

The two columns disagree on 82 of the 93 claim(s) both can judge:

| Claim | Trace only | By reference |
|---|---|---|
| averitec-dev-0009 | reasoning | retrieval |
| averitec-dev-0010 | reasoning | ranking |
| averitec-dev-0011 | reasoning | retrieval |
| averitec-dev-0015 | reasoning | ranking |
| averitec-dev-0018 | reasoning | retrieval |
| averitec-dev-0025 | reasoning | retrieval |
| averitec-dev-0026 | reasoning | retrieval |
| averitec-dev-0033 | reasoning | retrieval |
| averitec-dev-0043 | reasoning | retrieval |
| averitec-dev-0047 | reasoning | retrieval |
| averitec-dev-0050 | reasoning | retrieval |
| averitec-dev-0058 | reasoning | retrieval |
| averitec-dev-0059 | reasoning | retrieval |
| averitec-dev-0066 | reasoning | retrieval |
| averitec-dev-0068 | reasoning | retrieval |
| averitec-dev-0073 | reasoning | retrieval |
| averitec-dev-0076 | reasoning | retrieval |
| averitec-dev-0082 | reasoning | ranking |
| averitec-dev-0101 | reasoning | retrieval |
| averitec-dev-0110 | reasoning | retrieval |
| averitec-dev-0115 | reasoning | retrieval |
| averitec-dev-0135 | reasoning | retrieval |
| averitec-dev-0147 | reasoning | retrieval |
| averitec-dev-0150 | reasoning | retrieval |
| averitec-dev-0155 | reasoning | retrieval |
| averitec-dev-0156 | reasoning | retrieval |
| averitec-dev-0159 | reasoning | retrieval |
| averitec-dev-0164 | reasoning | ranking |
| averitec-dev-0166 | reasoning | retrieval |
| averitec-dev-0175 | reasoning | retrieval |
| averitec-dev-0182 | reasoning | retrieval |
| averitec-dev-0183 | reasoning | retrieval |
| averitec-dev-0186 | reasoning | retrieval |
| averitec-dev-0192 | reasoning | retrieval |
| averitec-dev-0206 | reasoning | retrieval |
| averitec-dev-0208 | reasoning | retrieval |
| averitec-dev-0210 | reasoning | retrieval |
| averitec-dev-0215 | reasoning | retrieval |
| averitec-dev-0219 | reasoning | retrieval |
| averitec-dev-0229 | reasoning | retrieval |
| averitec-dev-0235 | reasoning | retrieval |
| averitec-dev-0237 | reasoning | retrieval |
| averitec-dev-0241 | reasoning | retrieval |
| averitec-dev-0255 | reasoning | retrieval |
| averitec-dev-0258 | reasoning | retrieval |
| averitec-dev-0259 | reasoning | ranking |
| averitec-dev-0262 | reasoning | ranking |
| averitec-dev-0267 | reasoning | retrieval |
| averitec-dev-0269 | reasoning | retrieval |
| averitec-dev-0281 | reasoning | ranking |
| averitec-dev-0283 | reasoning | retrieval |
| averitec-dev-0288 | reasoning | retrieval |
| averitec-dev-0303 | reasoning | retrieval |
| averitec-dev-0306 | reasoning | retrieval |
| averitec-dev-0327 | reasoning | retrieval |
| averitec-dev-0336 | reasoning | retrieval |
| averitec-dev-0350 | reasoning | retrieval |
| averitec-dev-0366 | reasoning | retrieval |
| averitec-dev-0368 | reasoning | retrieval |
| averitec-dev-0369 | reasoning | ranking |
| averitec-dev-0370 | reasoning | retrieval |
| averitec-dev-0374 | reasoning | retrieval |
| averitec-dev-0375 | reasoning | retrieval |
| averitec-dev-0389 | reasoning | retrieval |
| averitec-dev-0394 | reasoning | retrieval |
| averitec-dev-0404 | reasoning | retrieval |
| averitec-dev-0406 | reasoning | ranking |
| averitec-dev-0413 | reasoning | retrieval |
| averitec-dev-0423 | reasoning | retrieval |
| averitec-dev-0427 | reasoning | retrieval |
| averitec-dev-0428 | reasoning | retrieval |
| averitec-dev-0435 | reasoning | retrieval |
| averitec-dev-0448 | reasoning | retrieval |
| averitec-dev-0454 | reasoning | ranking |
| averitec-dev-0457 | reasoning | retrieval |
| averitec-dev-0458 | reasoning | retrieval |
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
| Usable without re-checking (gold, definitive, a cited source with a stance, no leak flag) | 32 | 22.9% [15.7, 30.0] |
| Confidently wrong (definitive, not gold) | 80 | 57.1% [49.3, 65.7] |

Right and definitive but citing no source with a stance: 0 (not usable: a person must still look).

No effort estimate: pass `--minutes-per-fact`, a person's median minutes per fact (the labeller's `stats` printed it until it was removed on 2026-11-17).

## Response time

Seconds per stage over the 140 scored claims, from the pipeline's own events. The model's span includes waiting for the LLM permit; the call latency under Cost is the answer time alone. A response time compares only between runs made alone on the machine.

| Stage | Claims | Median | p90 | Max | Share of the time |
|---|---|---|---|---|---|
| Entities of the claim | 140 | 0.3 | 0.7 | 1.2 | 0.7% |
| Evidence retrieval | 140 | 13.0 | 30.0 | 50.7 | 28.4% |
| of which: the web search, every query | 140 | 1.5 | 3.1 | 7.2 | 3.1% |
| of which: the page fetches | 140 | 0.0 | 0.0 | 0.0 | 0.0% |
| Ranking | 140 | 8.5 | 16.3 | 32.9 | 17.2% |
| The model's verdict (with its wait for a permit) | 138 | 26.9 | 45.2 | 160.1 | 53.7% |
| of which: waiting for the model (another claim's call) | 138 | 0.0 | 0.0 | 0.0 | 0.0% |
| of which: the model's call itself | 138 | 26.9 | 45.2 | 160.1 | 53.7% |
| Second look, where taken | 0 | n/a | n/a | n/a | 0.0% |
| Whole claim | 140 | 49.2 | 86.4 | 184.8 |  |

## Cost, latency and tokens

|  | Value |
|---|---|
| LLM calls (failed) | 660 (0) |
| Claims the model was not asked about | 2 |
| Prompt / completion tokens | 287323 / 22081 |
| Tokens per claim asked (prompt / completion) | 2082.1 / 160.0 |
| Calls with no usage reported | 0 |
| LLM call latency, median / p90 / max (s) | 5.580 / 9.209 / 108.536 |
| Claim latency, median / p90 (s) | 49.190 / 86.357 |
| Completion tokens per second | 5.1 |
| Cost | n/a (no price given, or tokens unknown) |
