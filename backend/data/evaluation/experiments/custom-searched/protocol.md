# The custom set's train half, searched again (30 Nov 2026)

Written before the first claim was run. Asked for by the author.

## Why

Every full searched run of the custom set is from before 3 Nov. The search was
fixed that day (`docs/fact-checking-changes.md`, 9) and its engines changed
again on 23 Nov (19). Every full train run since then replayed the evidence of
`cc053417c0cb`, searched on 29 Oct. The only newer searches are two audit runs
of 10 claims each, on 4 Nov, from before the 23 Nov engines.

## What is fixed

- **Claims:** the 69 of the train half (`--split train`). **The test half is
  not run, read or reported here.**
- **Switches, chosen by the author on 30 Nov: the code's defaults**, all of
  them written out in `data/evaluation/thresholds/code_defaults_2026-11-30.json`:
  one source at a time, the independence check on, sentence queries, the
  scholarly engines kept, no restatement, no second look. They are written out
  because `backend/.env` sets `CLAIM_RESTATEMENT=standalone`, which a run would
  take without listing it among its overrides: those are counted from the
  `.env` values, not from the code's.
- **Corpus:** `--corpus none`. The default copies this machine's own analysed
  articles, which change from day to day. The 29 Oct run's copy was empty.
- **Search:** SearXNG 2026.11.2 with the engines committed on 23 Nov
  (`d0d4c6f`), and the direct DuckDuckGo fallback as the app has it.
- **Limits:** two claims at once, one model call at a time, 180 s a call,
  120 s for `inference/`. They decide whether a claim gets an answer, not which.

## The search before the first claim

One test search ("marine protected areas 2026") on 30 Nov, after SearXNG was
started from this checkout with the committed `settings.yml` (same checksum
inside the container):

- **Answered:** Yandex (15 results), Yahoo (7), Crossref (20) and Semantic
  Scholar (10).
- **Did not answer:** DuckDuckGo (CAPTCHA), PrivacyWall and arXiv ("too many
  requests") and PubMed (timeout).

So two general web engines answered, one fewer than on 24 Nov, when PrivacyWall
answered as well. The run starts like this, and the rule under "What counts"
decides whether it stands. The first three claims are run on their own to check
the setup. They are part of the same run, which resumes after them, and are not
searched twice.

## The models

1. **`llama3.2:3b-bench`**, local, searches the web and judges. It is the
   benchmark build of the thesis's default model. The author wrote "llama 3.1b"
   and called it the default; this is the default. With these switches the
   verifier takes no part in the search, so another model, `llama3.1:8b`
   included, can replay the same evidence later.
2. **On Groq's free plan, each replaying run 1's evidence, with no new
   search:** `openai/gpt-oss-120b`, `openai/gpt-oss-20b` and
   `qwen/qwen3.8-27b`. These are the three that `scripts/bench_groq.sh` already
   used on this half, and the three best general models of the 26 Nov benchmark
   (`experiments/verifier/averitec-balanced.md`: 18, 18 and 16 of 40).

Left out, from that same benchmark:

- `openai/gpt-oss-safeguard-20b` (17 of 40): a safety-policy model used
  off-label, and the free plan refused 186 of its 379 calls.
- `allam-2-7b` (12 of 40): +5 points over the 3B, with an interval of
  [-12.5, +22.5].

Claims and source excerpts are sent to Groq. Only the free plan is used. A
minute's limit is waited out. At a daily limit, that model stops and resumes
another day.

## What counts

- A claim whose search failed, or whose model was never reached, is set apart
  by the harness and run again once (`--retry-unavailable`).
- If the search still failed for more than 7 of the 69 claims (10%), the run is
  reported as a failed search and not used as a figure.
- Run 1 is not searched a second time to look for a better result.

## What is reported

- For each model: accuracy with its interval, macro-F1, kappa, confidently
  wrong answers, UNVERIFIED answers, and natural and altered claims apart.
- For each Groq model: its paired difference from the 3B on the same evidence,
  with its interval (`cli report --compare`).
- The search: failed and empty searches, and how many claims reached the model
  with at least one source.

## What it cannot say

- **It is not comparable with any earlier searched run.** The fix, the engines,
  the independence check and the web itself all changed. Earlier figures may
  appear beside these, marked as such, never as a difference.
- **No date cutoff applies to this set:** it can read pages published after a
  claim, coverage of the claim included.
- **No figure is final.** 108 of the whole set's 139 labels are the AI pass's,
  and none has been reviewed.
- **Altered claims** were made by editing real sentences, so a detector of
  edited sentences looks better on them than in the wild.
- The benchmark is still AVeriTeC. This set covers Spanish and constructive
  news, which AVeriTeC does not.
- **Harness claims carry no figures**, so under `query_plan: sentence` the
  searches are weaker than the app's (`docs/troubleshooting/fact-checking/02-queries.md`).

**Nothing is adopted from this run.** It changes no default and chooses no
model. Choosing one for the test half is a separate decision, made by the
author and written down before that half is read.

## Commands

From `backend/`, with SearXNG on 8080, `inference/` on 8001 and Ollama on the
host:

```bash
env CLAIM_RESTATEMENT=off CLAIM_MAX_CONCURRENCY=2 INFERENCE_TIMEOUT=120 \
  INFERENCE_URL=http://localhost:8001 SEARXNG_URL=http://localhost:8080 \
  LLM_BASE_URL=http://localhost:11434/v1 LLM_TIMEOUT=180 LLM_MAX_CONCURRENCY=1 \
  uv run python -m src.evaluation.cli run --dataset data/evaluation/manual --split train \
  --corpus none --model llama3.2:3b-bench --label searched-2026-11-30 \
  --thresholds data/evaluation/thresholds/code_defaults_2026-11-30.json
```

Then, from the root, with the run directory that command made:

```bash
THRESHOLDS=data/evaluation/thresholds/code_defaults_2026-11-30.json \
  ./scripts/bench_groq.sh data/evaluation/runs/manual-train/llama3.2-3b-bench/<run> 69
```
