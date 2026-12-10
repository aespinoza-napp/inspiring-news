# Every verifier on AVeriTeC's balanced dev sample, on fixed evidence

Started 2026-11-23. The comparison the four measures were written for
(`docs/decisions/evaluation.md`, "One benchmark for every approach"): the 3B,
MiniCheck, the 9B and one Groq model reading the same sources, so they differ
by their reading alone. Dev is read, never tuned on
(`experiments/averitec/protocol.md`). Run with
`scripts/bench_averitec_verifiers.sh N`, ten new claims at a time.

## Setup

- **Claims:** the first N of `averitec_dev_balanced.jsonl` (35 a label, labels
  interleaved, so every N is balanced). The target is 40, ten a label; the
  same commands extend it to 140.
- **Evidence:** the 3B's knowledge-store run `1ee9810b5fa1`
  (`averitec_store.json`). On the 9 claims of the first 10 it shares with the
  5 Nov store run `49e4c76106c6`, it gave back the same sources and the same
  verdicts: the store is fixed and BM25 deterministic, so this is that run's
  evidence, extended to the claims it did not have.
- **Contenders:** `llama3.2:3b-bench` (the pipeline's verifier),
  MiniCheck-FT5 (`averitec_store_minicheck.json`), `qwen3.5:9b-bench` with
  thinking off, and `openai/gpt-oss-120b` on Groq's free plan, chosen by the
  20-claim screen (`experiments/models/results.md`, 23 Nov). Restatement off for
  all four (`backend/.env` turns it on for the app; the protocol judges the
  claim's text alone). One claim and one model call at a time.

## Claims 1-10 (23 Nov)

Labels: 3 Refuted, 3 Supported, 2 Not Enough Evidence, 2 Conflicting.
Always answering Refuted gets 3 (30%, macro-F1 0.115). Every run's temporal
audit says **Held**. No invalid answer, nothing unreachable.

| Verifier | Run | Right of 10 | Macro-F1 | Wrong and definite | vs the 3B [95% CI] | Model s a claim (median) | Whole claim s (median) | Resources | Self-hosted |
|---|---|---|---|---|---|---|---|---|---|
| `llama3.2:3b` | `1ee9810b5fa1` | 3 | 0.268 | 6 | | 44.7 | 72.1 | 3.2B, 2.0 GB disk, 4.1 GB loaded | yes |
| MiniCheck-FT5 | `b9cc0341030d` | 2 | 0.139 | 2 | -10 pts [-30, 0] | 6.8 | 19.0 | 783M, 6.3 GB disk (two copies), 3.5 GB peak | yes |
| `qwen3.5:9b` | `556aa1250597` | 3 | 0.255 | 5 | +0 pts [0, 0] | 114.5 | 123.2 | 9.0B, 6.6 GB disk, 6.7 GB loaded | yes |
| `openai/gpt-oss-120b` | `f2980fd00e70` | **4** | **0.325** | 4 | +10 pts [0, +30] | **3.1** | **15.6** | 117B (5.1B active), Groq's servers | no; open weights, Apache 2.0 |

Ten claims say nothing yet: each accuracy's interval spans 60 points (the
3B's 30% is [0, 60]), and the 9B's [0, 0] means only that it was right and
wrong on the same claims as the 3B. The
reports are `cli report --compare` against the 3B, in
`reports/averitec_dev_balanced/`; resources are `frameworks/resources.json`
(11 Nov). gpt-oss-120b would cost $0.064 per 100 claims if paid (29 Oct prices).
MiniCheck cannot answer FALSE, so its ceiling here was 5 of 10.

**Time.** The 3B and MiniCheck ran at 14:54-15:10 and the 9B at 16:18-16:40,
on an otherwise quiet laptop (Intel Core Ultra 7 165U, 14 threads, no GPU).
gpt-oss-120b ran at 15:25-15:28, while another session's `check.sh` sent its
model tests to the same `inference/`: its model seconds are Groq's and
unaffected, but its whole-claim seconds include slower ranking.

**Void: `qwen3.5-9b-bench/4a0ccd41dd20`.** The 9B's first try ran without
`LLM_REASONING_EFFORT`, so the model thought before answering, spent all 160
tokens of every per-source answer on it and answered nothing: 35 of 35 calls
cut, every verdict invalid. `scripts/bench_models.sh` had always switched it
off; `bench_averitec_verifiers.sh` now does too. Re-run as `556aa1250597`.

## Claims 1-20 (24 Nov)

`scripts/bench_averitec_verifiers.sh 20`: the same four runs, resumed, so
claims 1-10 were not run again and their figures are those above. Labels of
the 20: five of each. Always answering Refuted gets 5 (25%, macro-F1 0.100).
Every run's temporal audit says **Held**; no invalid answer, nothing
unreachable, 20 of 20 claims scored in each.

| Verifier | Run | Right of 20 (1-10 + 11-20) | Macro-F1 | Wrong and definite | vs the 3B [95% CI] | Only it / only the 3B right | Model s a claim (median) | Whole claim s (median) |
|---|---|---|---|---|---|---|---|---|
| `llama3.2:3b` | `1ee9810b5fa1` | 4 (3 + 1) | 0.176 | 15 | | | 37.8 | 66.7 |
| MiniCheck-FT5 | `b9cc0341030d` | 5 (2 + 3) | 0.170 | 4 | +5 pts [-15, +25] | 3 / 2 | 5.9 | 17.1 |
| `qwen3.5:9b` | `556aa1250597` | 5 (3 + 2) | 0.212 | 11 | +5 pts [-10, +20] | 2 / 1 | 123.6 | 131.1 |
| `openai/gpt-oss-120b` | `f2980fd00e70` | **9 (4 + 5)** | **0.391** | 7 | **+25 pts [+5, +45]** | 5 / 0 | **3.1** | **14.6** |

Accuracy with its interval: the 3B 20.0% [5, 40], MiniCheck 25.0% [10, 45],
the 9B 25.0% [10, 45], gpt-oss-120b 45.0% [25, 65]. Kappa against gold:
-0.067, 0.000, 0.000 and +0.267 [+0.007, +0.527]; gpt-oss-120b's over the
3B's, +0.333 [+0.062, +0.640].

**What 20 claims say.** gpt-oss-120b is the first contender whose paired
interval over the 3B leaves out 0: it was right on 5 claims the 3B got wrong
and wrong on none the 3B got right. That is 20 claims of one balanced sample,
read once; it says the difference is unlikely to be resampling noise on
*these* claims, not that it holds at 40 or over the split. The 3B is below
always-Refuted (4 against 5): on claims 11-20 it answered FALSE to 8 of 10
and was right once. MiniCheck and the 9B are not distinguishable from the 3B.
MiniCheck is wrong and definite least (4) because it answers UNVERIFIED to 14
of 20.

**No verifier here can answer Conflicting.** Under `verifier_answer:
per_source` (`averitec_store.json` keeps the default) the verdict is
`verdict_from` in `fact_checker/verification/per_source.py`: TRUE, FALSE or
UNVERIFIED, never MISLEADING or PARTIALLY_TRUE, which are what AVeriTeC's
Conflicting Evidence/Cherrypicking maps to. MiniCheck answers TRUE or
UNVERIFIED only. So the 5 Conflicting claims of the 20 (a quarter of every
balanced N) are wrong for all four, and the ceiling is 75%, MiniCheck's 50%.
This is the setup as the app runs it, not a fault of the run; it is a fixed
handicap the full-split figure (where Conflicting is 7% of claims) barely
feels.

**Time.** Claims 11-20 ran at 09:15-09:51 on a quiet laptop (load 0.96 at
the start, no other job; the load after it was the 9B's own `llama-server`):
the 3B's store run 8 minutes, MiniCheck 2.5, the 9B 23, gpt-oss-120b 2.
gpt-oss-120b's 105 calls include 9 that Groq refused with 429 (the free
plan's per-minute cap); each was waited out and answered, which is its p90
of 6.2 s waiting for the model. Its whole-claim median (14.6 s) is now from a
quiet machine; claims 1-10's ran beside another session's `check.sh`.

Reports: `cli report --compare` against the 3B, rewritten over the 20 in
`reports/averitec_dev_balanced/`.

## Claims 1-40: the four measures (24 Nov)

`scripts/bench_averitec_verifiers.sh 30`, then `40`: ten new claims a batch,
the same four runs resumed, so claims 1-20 were not run again. Labels of the
40: ten of each. Always answering Refuted gets 10 (25.0%, macro-F1 0.100).
Every run's temporal audit says **Held**; no invalid answer, nothing
unreachable, 40 of 40 claims scored in each.

| Verifier | Run | Right of 40 (by ten) | Accuracy [95% CI] | Macro-F1 | Kappa vs gold [95% CI] | Wrong and definite | UNVERIFIED | vs the 3B [95% CI] | Only it / only the 3B right | Model s a claim (median) | Whole claim s (median) | Resources | Self-hosted |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `llama3.2:3b` | `1ee9810b5fa1` | 10 (3, 1, 3, 3) | 25.0% [12.5, 40.0] | 0.228 | 0.000 [-0.176, +0.176] | 27 | 7 | | | 25.8 | 43.4 | 3.2B, 2.0 GB disk, 4.1 GB loaded | yes |
| MiniCheck-FT5 | `b9cc0341030d` | 11 (2, 3, 3, 3) | 27.5% [15.0, 42.5] | 0.182 | +0.033 [-0.107, +0.174] | **9** | 27 | +2.5 pts [-12.5, +17.5] | 6 / 5 | 4.7 | 13.0 | 783M, 6.3 GB disk (two copies), 3.5 GB peak | yes |
| `qwen3.5:9b` | `556aa1250597` | 13 (3, 2, 4, 4) | 32.5% [17.5, 47.5] | 0.275 | +0.100 [-0.072, +0.275] | 20 | 10 | +7.5 pts [-7.5, +22.5] | 6 / 3 | 109.2 | 118.5 | 9.0B, 6.6 GB disk, 6.7 GB loaded | yes |
| `openai/gpt-oss-120b` | `f2980fd00e70` | **18 (4, 5, 5, 4)** | **45.0% [30.0, 60.0]** | **0.392** | **+0.267 [+0.079, +0.452]** | 13 | 15 | **+20.0 pts [+5.0, +35.0]** | 10 / 2 | **3.2** | **12.8** | 117B (5.1B active), Groq's servers | no; open weights, Apache 2.0 |

Per-class F1, Supported / Refuted / Not Enough Evidence / Conflicting: the 3B
0.190 / 0.250 / 0.471 / 0; MiniCheck 0.348 / 0 / 0.378 / 0; the 9B 0.400 /
0.400 / 0.300 / 0; gpt-oss-120b 0.588 / 0.500 / 0.480 / 0. Kappa over the
3B's: MiniCheck +0.033 [-0.167, +0.230], the 9B +0.100 [-0.095, +0.305],
gpt-oss-120b +0.267 [+0.043, +0.494]. "Wrong and definite" is a wrong TRUE or
FALSE; "UNVERIFIED" counts the claims each answered that way, right or wrong.
gpt-oss-120b would cost $0.066 per 100 claims if paid (2,459 prompt and 492
completion tokens a claim, at `prices.json`'s $0.15 and $0.60 per million).

**What 40 claims say.**

- **gpt-oss-120b is the one verifier distinguishable from the 3B**, and it
  stayed so from 20 claims to 40: +20 points [+5, +35], right on 10 claims
  the 3B got wrong and wrong on 2 it got right. It is also the only one whose
  accuracy interval lies above always-Refuted's 25%. It is the fastest (3.2 s
  of model a claim), and the only one that is not self-hosted: every claim and
  its sources go to Groq.
- **The 3B is no better than always answering Refuted**, 10 of 40 each, kappa
  0.000. On claims 21-40 it answered FALSE 10 times and was right twice. On
  the first 100 dev claims (`49e4c76106c6`) its accuracy is not distinguishable
  from always-Refuted's either: 54.0% [44, 64] against 58.0%. *Corrected
  2026-12-01: this said that on both samples its verdicts carry no information
  beyond the majority class. That holds for these 40 and not for the 100, where
  its kappa is 0.224 [0.081, 0.369] and its macro-F1 0.339 [0.260, 0.417]
  against always-Refuted's 0.184 (that run's `report.md`).*
- **The 9B and MiniCheck are not distinguishable from the 3B.** The 9B is +7.5
  points [-7.5, +22.5] at four times the 3B's model seconds (109 against 26).
  MiniCheck is +2.5 [-12.5, +17.5]; it is the most cautious (UNVERIFIED to 27
  of 40, wrong and definite 9), and the fastest self-hosted reader (4.7 s).
- **No verifier here can answer Conflicting**, so all four score 0 on its 10
  claims. The ceiling is 75% for the three chat models and 50% for MiniCheck,
  which answers only TRUE or UNVERIFIED (see claims 1-20).
- **Forty claims are still one sample, read once.** The intervals are 30
  points wide. The result says gpt-oss-120b reads these sources better than
  the 3B; it does not say by how much over the split, or anything about
  Spanish.

**Time.** Claims 21-30 ran at 17:01-17:32 and 31-40 at 17:32-18:00, back to
back, on an otherwise quiet laptop: load 0.40 at the start, nothing else
running. The high load during the run was the 9B's own `llama-server`. By
batch, the 3B's store run took 7 minutes, MiniCheck 2, the 9B 20 and
gpt-oss-120b 2. Groq refused 16 calls with 429 on claims 21-30 and none on
31-40; each was waited out and answered (25 refused of 218 over the 40). The
medians above mix days: gpt-oss-120b's claims 1-10 ran beside another
session's `check.sh` (see claims 1-10).

Reports: `cli report --compare` against the 3B, rewritten over the 40 in
`reports/averitec_dev_balanced/`.

## Four more Groq models on the same 40 claims (26 Nov)

Asked for by the author: the other models Groq's free plan offers, against
the baselines above. `GROQ_ONLY=1 scripts/bench_averitec_verifiers.sh N
MODEL...` (new that day): each model replays the same store run
`1ee9810b5fa1`, so all eight verifiers read the same 193 sources, and every
temporal audit says **Held**. Ten claims at a time - 10, then 20, 30, 40 -
40 of 40 answered by each, none invalid.

Of the 11 models the plan lists, four can be a verifier. The other seven
cannot: `llama-prompt-guard-2-22m` and `-86m` are classifiers of prompt
injection with a 512-token window, `whisper-large-v3` and `-turbo` turn
speech into text, and the two `orpheus` voices turn text into speech.

Settings, each probed with the verifier's own request (JSON mode,
temperature 0, the answer cap) before the first claim:

- `openai/gpt-oss-20b`: reasoning "low", 2,048 tokens of room, as the 120b.
- `openai/gpt-oss-safeguard-20b`: "low", 768 tokens of room - its plan takes
  2,000 tokens a minute, and Groq refuses a request whose prompt and cap pass
  that. It is a safety-policy model, used here off-label.
- `qwen/qwen3.8-27b`: thinking off ("none"), as the 9B.
- `allam-2-7b`: no reasoning; a 4,096-token context, which a per-source call fits.

| Verifier | Run | Right of 40 (by ten) | Accuracy [95% CI] | Macro-F1 | Kappa vs gold [95% CI] | Wrong and definite | UNVERIFIED | vs the 3B [95% CI] | Only it / only the 3B right | Model s a claim (median) | Tokens a claim (in / out) | Per 100 claims, if paid |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `llama3.2:3b` | `1ee9810b5fa1` | 10 (3, 1, 3, 3) | 25.0% [12.5, 40.0] | 0.228 | +0.000 [-0.176, +0.176] | 27 | 7 | | | 25.8 | 2,096 / 165 | 0 (local) |
| MiniCheck-FT5 | `b9cc0341030d` | 11 (2, 3, 3, 3) | 27.5% [15.0, 42.5] | 0.182 | +0.033 [-0.107, +0.174] | 9 | 27 | +2.5 pts [-12.5, +17.5] | 6 / 5 | 4.7 | - | 0 (local) |
| `qwen3.5:9b` | `556aa1250597` | 13 (3, 2, 4, 4) | 32.5% [17.5, 47.5] | 0.275 | +0.100 [-0.072, +0.275] | 20 | 10 | +7.5 pts [-7.5, +22.5] | 6 / 3 | 109.2 | 2,123 / 154 | 0 (local) |
| `openai/gpt-oss-120b` | `f2980fd00e70` | **18 (4, 5, 5, 4)** | **45.0% [30.0, 60.0]** | **0.392** | **+0.267 [+0.079, +0.452]** | 13 | 15 | **+20.0 pts [+5.0, +35.0]** | 10 / 2 | 3.2 | 2,459 / 492 | $0.066 |
| `openai/gpt-oss-20b` | `2826d6311258` | **18 (5, 6, 5, 2)** | **45.0% [30.0, 60.0]** | 0.387 | **+0.267 [+0.085, +0.451]** | 15 | 13 | **+20.0 pts [+2.5, +37.5]** | 11 / 3 | **2.1** | 2,459 / 449 | **$0.032** |
| `openai/gpt-oss-safeguard-20b` | `70430778ec56` | 17 (4, 4, 5, 4) | 42.5% [27.5, 57.5] | 0.363 | +0.233 [+0.052, +0.417] | 13 | 17 | +17.5 pts [+2.5, +32.5] | 9 / 2 | 2.8 | 2,459 / 659 | n/a |
| `qwen/qwen3.8-27b` | `196609c6dba7` | 16 (5, 5, 3, 3) | 40.0% [25.0, 55.0] | 0.367 | +0.200 [+0.018, +0.377] | 21 | 8 | +15.0 pts [+0.0, +32.5] | 9 / 3 | 1.9 | 2,112 / 164 | $0.235 |
| `allam-2-7b` | `8b05b93e7971` | 12 (2, 3, 4, 3) | 30.0% [17.5, 45.0] | 0.231 | +0.067 [-0.074, +0.220] | 23 | 7 | +5.0 pts [-12.5, +22.5] | 7 / 5 | 1.4 | 2,273 / 193 | n/a |

The first four rows are the section above, rebuilt from the same reports.
Per-class F1, Supported / Refuted / Not Enough Evidence / Conflicting:
gpt-oss-20b 0.526 / 0.500 / 0.522 / 0; safeguard 0.471 / 0.462 / 0.519 / 0;
qwen3.8-27b 0.533 / 0.378 / 0.556 / 0; allam-2-7b 0.421 / 0.267 / 0.235 / 0.
"n/a": Groq's prices for those two were not read that day
(`prices.json`); all four ran on the free plan.

**Against gpt-oss-120b**, the best so far, paired over the same 40 claims
(10,000 bootstrap resamples, seed 1234, computed from the runs' records
outside `cli report`, whose comparison is against the 3B):

| | vs gpt-oss-120b [95% CI] | Only it / only the 120b right |
|---|---|---|
| `openai/gpt-oss-20b` | +0.0 pts [-12.5, +12.5] | 3 / 3 |
| `openai/gpt-oss-safeguard-20b` | -2.5 pts [-12.5, +5.0] | 1 / 2 |
| `qwen/qwen3.8-27b` | -5.0 pts [-17.5, +7.5] | 2 / 4 |
| `allam-2-7b` | -15.0 pts [-32.5, +2.5] | 4 / 10 |

**What it says.**

- **gpt-oss-20b reads these sources as well as the 120b**: 18 of 40 each,
  right and wrong on 3 different claims either way, kappa the same. It is
  wrong and definite twice more (15 against 13), the fastest model call of
  the hosted ones but allam (2.1 s), and half the price if paid ($0.032 per
  100 claims). Three of the four hosted contenders now beat the 3B by an
  interval that leaves out 0.
- **gpt-oss-safeguard-20b, a safety model used off-label, is within 2.5
  points of the 120b**, and the most cautious of the gpt-oss family
  (UNVERIFIED 17). Its free plan is what rules it out: 3 requests and 2,000
  tokens a minute, so 186 of its 379 calls were refused and waited out.
- **qwen3.8-27b is right less often and wrong more boldly**: 16 of 40, wrong
  and definite 21, the most of any hosted model, at the highest price
  ($0.235). Its interval over the 3B touches 0.
- **allam-2-7b is the 3B's level**: 12 of 40, +5 points [-12.5, +22.5] over
  it, 15 below the 120b, wrong and definite 23.
- **Still one sample of 40, read once**, with every interval 25-30 points
  wide, and no verifier able to answer Conflicting (ceiling 75%).

**Time, and why the whole-claim seconds are left out of the table.** The
four ran in parallel, one process each (each model has its own quota on
Groq), from 14:35 to 15:57, while another session's `/enrich` job held the
Docker stack's `inference/` at ~1,100% CPU. Their whole-claim medians
(21-24 s; safeguard 109 s, its refusals waited out) include re-ranking on a
loaded machine against the 120b's 12.8 s on a quiet one, so they compare
with nothing above. The model seconds are Groq's. One claim
(`averitec-dev-0186`, allam) failed once: two processes asked the host's
`inference/` for embeddings at the same moment and its tokenizer raised
`RuntimeError: Already borrowed` (`/embeddings`, `/entities` and
`/sentiment` take no lock, unlike `/grounding`); the next batch's resume
answered it.

Reports: `cli report --compare` against the 3B, in
`reports/averitec_dev_balanced/`.

## All 140 claims (7 Dec)

The thesis puts its method before its figures (7 Dec), and asked for every
reader that runs on a free plan, and MiniCheck, on the whole balanced sample:
claims 41-140, 25 a label, ten at a time
(`scripts/bench_averitec_verifiers.sh N`, local loop, then `GROQ_ONLY=1` per
model as each batch's evidence landed). The 9B (four times the 3B's model time)
and gpt-oss-safeguard-20b (2,000 tokens a minute) stay at 40. Evidence: the
3B's store run `1ee9810b5fa1`, extended, 670 sources over 140 claims. Every
temporal audit **Held**; no error. `qwen3.8-27b` met Groq's daily cap (200,000
tokens) on its last two claims (`llmUnreachable`, 20:29); both were run again
at 21:18 with `--retry-unavailable` once it had refilled, and both answered
(wrong). The 40-claim reports this replaces are in git at `a9b715d`.

Always answering Refuted: 35 of 140 (25.0%, macro-F1 0.100). Reports:
`cli report --compare` against the 3B, in `reports/averitec_dev_balanced/`;
the thesis table from them by a script that reproduced the 40-claim table.

| Verifier | Right of 140 (first 40 / next 100) | Accuracy [95% CI] | Macro-F1 | kappa [95% CI] | vs the 3B [95% CI] | Only it / only the 3B | Wrong and definite | UNVERIFIED | Model s (median) | Tokens a claim (prompt / completion) |
|---|---|---|---|---|---|---|---|---|---|---|
| `llama3.2:3b` | 43 (10 / 33) | 30.7% [22.9, 38.6] | 0.251 | 0.076 [-0.012, 0.165] | | | 80 | 25 | 26.9 | |
| MiniCheck-FT5 | 35 (11 / 24) | 25.0% [17.9, 32.1] | 0.163 | 0.000 [-0.071, 0.072] | -5.7 pts [-15.7, +4.3] | 21 / 29 | 33 | 96 | 3.8 | |
| `openai/gpt-oss-120b` | 51 (18 / 33) | 36.4% [28.6, 44.3] | 0.312 | 0.152 [0.054, 0.249] | +5.7 pts [-3.6, +15.0] | 26 / 18 | 60 | 43 | 3.2 | 2,444 / 482 |
| `openai/gpt-oss-20b` | 51 (18 / 33) | 36.4% [28.6, 44.3] | 0.312 | 0.152 [0.054, 0.249] | +5.7 pts [-4.3, +15.0] | 28 / 20 | 60 | 44 | 2.0 | 2,440 / 456 |
| `qwen/qwen3.8-27b` | **55 (16 / 39)** | **39.3% [31.4, 47.1]** | **0.336** | **0.190 [0.094, 0.287]** | **+8.6 pts [+0.7, +16.4]** | 23 / 11 | 67 | 31 | 1.9 | 2,091 / 154 |
| `allam-2-7b` | 42 (12 / 30) | 30.0% [22.1, 37.9] | 0.223 | 0.067 [-0.005, 0.141] | -0.7 pts [-10.0, +8.6] | 22 / 23 | 82 | 21 | 1.4 | 2,252 / 195 |

**What it says.**

- **The 40-claim lead was mostly the sample's.** On the 100 new claims the 3B,
  gpt-oss-120b and gpt-oss-20b were right on 33 each; the gpt-oss lead of 20
  points on the first 40 is 5.7 on 140, its interval across 0. The two gpt-oss
  models' totals and macro-F1 coincide (0.31168 and 0.31169) by different
  claims: the same verdict on 114 of 140, 9 right that the other missed each
  way.
- **qwen3.8-27b is the one reader ahead of the 3B on 140**, +8.6 points
  [+0.7, +16.4] (my own paired bootstrap, seed 2026, gives the same), after
  being the one hosted model that did not pass on 40. Against gpt-oss-120b it
  is +2.9 points [-3.6, +9.3]: not told apart. With five comparisons against
  the 3B, one interval clearing 0 by 0.7 points is weak on its own; the order
  (larger hosted readers above the 3B) is what both readings share.
- **The protocol's test (accuracy interval wholly above always-Refuted)** is
  passed by qwen3.8-27b and both gpt-oss models, by none of the others.
- **No self-hosted reader beats the 3B**: MiniCheck equals always-Refuted
  (96 of 140 UNVERIFIED; its 2 FALSE are the independence rule's), allam-2-7b
  the 3B (it answers TRUE to 104 of 140).

## Left

The whole pipeline in AVeriTeC's web condition on the same 40 claims:
`scripts/bench_averitec_web.sh 10 20 30 40` (four plans, a shared search
cache, about 6 hours). Whether the pipeline should switch its verifier is the
author's decision: the only contender that beat the 3B is the one that sends
claims and sources off the machine.
