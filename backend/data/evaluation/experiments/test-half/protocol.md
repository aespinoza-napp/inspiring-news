# The custom set's test half, in one sitting (3 Dec 2026)

Written before the first claim was run. The author asked for it on 3 Dec: the
plan waited for the Windows desktop's run folders, and if they could not be had,
the step was to be dropped and the half simply run.

## What is dropped, and why

The plan had three parts. Two replay run `66034c5fea72`, whose evidence exists
only on the desktop and cannot be reached from this laptop:

- **finishing V5's old run** (`41d19370ddba`, 8 of 70, the 9B on that evidence);
- **`66034c5fea72` as the pipeline's evidence condition**.

Its report is in git and stays in the thesis as it is. The third part, the code's
defaults on the joined set, needs nothing from the desktop: the train half ran
that way on 30 Nov (`../custom-searched/`), so this is its other half.

## What is fixed

- **Claims:** the 70 of the test half (`--split test`, data hash `1ea9a8b72ec3`,
  the one of every earlier run of this half).
- **Switches, corpus, search and limits:** exactly the train half's of 30 Nov:
  `data/evaluation/thresholds/code_defaults_2026-11-30.json`, `--corpus none`,
  the committed SearXNG settings, two claims at once, one model call at a time,
  180 s a call. Between that run's commit (`4946ccd`) and this one nothing
  changed in the fact-checker, the thresholds or the harness's `run`; settings
  gained the map's, and `inference/` now takes one call at a time per model.
- **Run D alone gets 600 s a call**, as every 9B run on this laptop has
  (`scripts/bench_models.sh`): here it is several times slower than the 3B, and
  a call cut off would measure the laptop, not the reader.
- **The working tree is not clean:** it holds the reader's editions (step 24),
  which the harness does not import.

## The runs, in this order

| | Run | Model | Evidence |
|---|---|---|---|
| A | `--label searched-2026-12-03` | `llama3.2:3b-bench` | its own search of the web |
| B | `--closed-book` | `llama3.2:3b-bench` | none |
| C | `--oracle` | `llama3.2:3b-bench` | the annotator's own pages |
| D | `--replay A` | `qwen3.5:9b-bench`, thinking off | A's sources, in A's order |

B and C were run on 20 Oct with that day's switches and the list verifier, so
they are run again: with one set of switches, only the evidence differs between
A, B and C. D asks V5's question, whether the larger reader judges better one
source at a time, on evidence this laptop has.

No hosted model is run. Nobody has chosen one for this half, and A keeps its
evidence, so one can replay it later.

## What counts

- A claim whose search failed, or whose model was never reached, is run again
  once (`--retry-unavailable`).
- If the search still failed for more than 7 of the 70 claims (10%), A is
  reported as a failed search and D is not run.
- **A is not searched a second time to look for a better result.**

## What is compared, decided now

1. **Against always answering TRUE**: 46 of the 70 claims are labelled TRUE
   (65.7%). On the train half no model beat it.
2. **A against B, and A against C**, paired over the same claims: what the
   pipeline's search is worth, and how far it is from the annotator's pages.
3. **D against A**, paired, by the rule of 22 Oct (`../verifier/rule.md`): better
   if its accuracy is at least A's and its confidently wrong answers are fewer.
   On this CPU that decides no default; it says which reader to prefer where
   there is a faster endpoint.
4. Accuracy, macro-F1, kappa, confidently wrong, UNVERIFIED, natural and altered
   claims apart, each with its interval.

## What it cannot say

- **This half has been read before**: on 19, 20 and 22 Oct, and the per-source
  verifier that is the default since then was adopted partly on it. It is held
  out from the tuning on the train half, not unseen.
- **It is not comparable with those runs**: the search, the engines, the
  independence check and the web all changed.
- **No date cutoff applies**, so a claim can be judged on pages written after it.
- **No figure is final**: 108 of the set's 139 labels are the AI pass's, and none
  has been reviewed.
- **Altered claims** were made by editing real sentences. The 15 FALSE claims are
  the 15 altered ones; the 55 natural ones are TRUE (46), UNVERIFIED (4),
  PARTIALLY_TRUE (4) or MISLEADING (1). So FALSE is measured on altered ones only.
- The benchmark is still AVeriTeC.

**Nothing is tuned on this run or adopted from it.**

## Commands

From `backend/`, with SearXNG on 8080, `inference/` on 8001 and Ollama on the host:

```bash
export CLAIM_RESTATEMENT=off CLAIM_MAX_CONCURRENCY=2 INFERENCE_TIMEOUT=120 \
  INFERENCE_URL=http://localhost:8001 SEARXNG_URL=http://localhost:8080 \
  LLM_BASE_URL=http://localhost:11434/v1 LLM_TIMEOUT=180 LLM_MAX_CONCURRENCY=1
run() { uv run python -m src.evaluation.cli run --dataset data/evaluation/manual --split test \
  --corpus none --thresholds data/evaluation/thresholds/code_defaults_2026-11-30.json "$@"; }

run --model llama3.2:3b-bench --label searched-2026-12-03
run --model llama3.2:3b-bench --label searched-2026-12-03 --retry-unavailable
run --model llama3.2:3b-bench --closed-book
run --model llama3.2:3b-bench --oracle
LLM_TIMEOUT=600 LLM_REASONING_EFFORT='{"qwen3.5:9b-bench":"none"}' run --model qwen3.5:9b-bench --replay <A's directory>
```
