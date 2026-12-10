# The writing evaluation, by the papers: the protocol

Written 2026-12-07 at about 18:45 CET, before any draft of this sample existed.
Before it the writing flow had one live draft by `openai/gpt-oss-120b`
(`4b8c04b0f30acc5e`, 1 Dec), which is **not** part of the sample, and the
planted-defect benchmark of the reviewing models (`cli writing run`), which
measures the editor, not the writer.

## Question

How faithful to its own sources is an article the writing flow writes, measured
as the literature measures generated text with citations?

- **FActScore** (Min et al., EMNLP 2023): the share of a text's facts that its
  knowledge source supports.
- **ALCE** (Gao et al., EMNLP 2023): citation recall (a sentence's citations
  together support it) and citation precision (each citation is needed).

The knowledge source is closed: the draft's own numbered sources, the text the
writer was given (each source's `excerpt`). No web search. This asks whether
the writer stayed within its material, which is the rule it is given
(`CLOSED_WORLD_RULES`); whether the material is true is the first fact-check's
question, already measured (RQ2, RQ3).

## Sample

- **The articles:** the reader's 28 published articles of the Positive edition
  on 7 Dec (`GET /reader/articles`: 7 TRUE, 21 UNVERIFIED; 21 English, 7
  Spanish), ordered by the SHA-256 of their reader id; the first 20 with at
  least one claim checked. A draft can only start from a published article
  (`POST /drafts`), so this is the population the writer works on.
- **The drafts:** one per article, through the app (`POST /drafts`, the
  running Docker backend, Groq first), in the article's own language, with no
  editor instructions and the default `WriterThresholds`. Written by
  `openai/gpt-oss-120b` on Groq's free plan, the model the app writes with. A
  draft another model wrote (the local fallback when Groq is capped) is not
  counted and the run waits for Groq instead; a draft that fails is reported,
  not replaced.
- Each draft is scored on its **first** text, as written, before any review,
  rewrite or person's edit.

## Metrics

All by MiniCheck-FT5 (Tang et al., EMNLP 2024; `inference/` `/grounding`), at
its authors' threshold, 0.5, untuned here; a Spanish sentence or source read in
English translation, as the app's own draft check does.

1. **Supported facts (FActScore).** The draft's checkable sentences, as the
   pipeline's own claim extractor finds them (`ClaimExtractor`, the defaults the
   article pipeline uses), each scored against every source of the draft; a
   fact is supported when its best source supports it. Per draft, the share
   supported; overall, the mean over drafts (FActScore's own aggregate) and the
   pooled share.
2. **Citation recall (ALCE).** For each prose sentence of the body: supported
   when its citations together support it. A sentence with no citation counts
   as not supported (ALCE's rule); recall is also reported over cited sentences
   alone.
3. **Citation precision (ALCE).** A citation counts when its sentence is
   supported by its citations together and the citation either supports the
   sentence alone or is needed (removing it breaks the support).
4. **Beside them:** words per draft, sources per draft, citations per sentence,
   the share of sentences with no citation, and the app's own draft check
   (unsupported sentences listed), so the two can be compared.

Every figure with a 95% percentile bootstrap interval over drafts (10,000
resamples, seed 0): a draft's sentences are not independent of each other.

## Two deviations from the papers, decided now

- **Facts are sentences, not atomic facts.** FActScore splits a text into
  atomic facts with an LLM. Here the pipeline's own claim extractor gives the
  checkable sentences, with no model call: the same unit the fact-checker
  checks. A sentence holding two facts is supported only if the best source
  supports all of it, so this is stricter than atomic facts, not looser.
- **Joint support is the best single source.** MiniCheck scores a long
  document by its best chunk, so the concatenation of a sentence's citations
  scores as its best citation. ALCE's "citations together" therefore becomes
  "the best of its citations", and a sentence that needs two sources at once
  counts as unsupported. Precision then reduces to: the sentence is supported
  and this citation supports it alone. Both make the figures lower bounds.

## Amendment, 7 Dec about 19:00, before any draft of the sample existed

Metric 1 said each fact is scored against **every** source of the draft. A dry
run on the 1 Dec draft (not in the sample) showed what that costs: about 25
facts by 12 sources, some 300 MiniCheck pairs, half an hour a draft on this
CPU. FActScore itself does not do that: it retrieves the passages nearest the
fact and verifies against those. So each fact is now scored against the **3
sources nearest it by embedding** (bge-m3, the pipeline's own model, cosine),
and supported when the best of the three supports it. A fact whose support is
in a fourth source counts as unsupported: still a lower bound.

## Found while drafting, 7 Dec about 20:40: citations in another bracket

The sample's first draft (`a94a1875192f00ad`) cited all 33 of its citations as
`【1】`, the lenticular brackets gpt-oss uses for a browsing tool's results,
not `[1]`. Every stage of the app reads `[n]`, so to the app the draft was
uncited: its own check (`draft_fact_check.py`) had no cited sentence to check,
recorded `sentences: []` and no model, and listed all 33 sentences as uncited.
Approval needs a check that ran, not a checked sentence
(`publish_routes.approve_draft`), so it would not have stopped the draft; only
the person approving, reading that list, would have. The writer's other two drafts
that day, and its draft of 1 Dec, cite `[n]`. That is a break in the joint
between the writer and the draft's check, and it is reported as one (RQ4).

- **Scoring:** the scorer reads `【n】` as `[n]` (`draft_checks.LENTICULAR`)
  and records each draft's count of them (`lenticularCitations`), so the
  citation figures measure what the citations say, not their bracket.
- **The app:** `repair_citations` now turns `【n】` (and `【n†...】`) into `[n]`
  before anything reads the text, with two tests
  (`tests/services/writer/test_draft_checks.py`). The fix is in the
  repository only: the running image does not have it, so every draft of the
  sample was written and checked by the flow as it was on 7 Dec, as the
  section below requires.

## The judge, measured

MiniCheck is not assumed right. Twenty cited sentences are drawn from the
drafts (seed 0, at most two per draft), and the author judges each against the
excerpts of the sources it cites, **without seeing MiniCheck's score**
(`hand-check.csv`, the score kept apart in `hand-check-key.json`). Reported:
the agreement and Cohen's kappa between the author and MiniCheck, with
intervals. The live draft of 1 Dec already shows MiniCheck's known blind spot:
a wrong figure built from two right ones passed it at 0.956.

## What is reported, whatever it says

Every draft's figures, the failures, the model that wrote each draft, the
hand check (or that it is not done yet), and these deviations (the two above,
the amendment's three nearest sources, and the reading of `【n】`). Nothing in
the writer, its prompt or its thresholds is changed in response to these
drafts: this measures the flow as it is on 7 Dec.

## What this does not say

Whether readers find the drafts good, whether they read well in Spanish, or
whether the facts are true in the world: only whether each sentence says what
its sources say, by one automatic judge checked on twenty sentences.

## Running it

From `backend/`, with the Docker stack's backend on :8000 (it writes the drafts)
and a host `inference/` on :8001 (MiniCheck and the embeddings for the score):

```bash
uv run python -m src.evaluation.writing_papers drafts      # 20 drafts, resumable: drafts.json
INFERENCE_URL=http://localhost:8001 INFERENCE_TIMEOUT=300 \
  uv run python -m src.evaluation.writing_papers score     # result.json; scores.jsonl keeps every MiniCheck score
uv run python -m src.evaluation.writing_papers handcheck   # hand-check.csv for the author, key apart
uv run python -m src.evaluation.writing_papers agreement   # after the author fills the CSV: agreement.json
```

The drafts are written after the day's AVeriTeC runs on Groq, so the writer's
calls do not share `gpt-oss-120b`'s per-minute tokens with them: a refused call
would make the application fall back to the local writer, and that draft would
not count.


**What happened on 7 Dec.** The day's AVeriTeC runs had spent most of
`gpt-oss-120b`'s daily tokens on Groq's free plan, and the fourth draft (20:36)
was refused with "retry after 1499 s"; the local fallback could not be reached
either, so no other model wrote it. Since then a draft refused by the cap is
recorded as `capped`, not counted, and stops the run (every later draft would
meet the same cap); `result.json` lists such attempts under `notTheWriters`,
apart from the writer's own failures. The rest of the sample was written by
re-running `drafts` each time the cap's wait ran out (a loop outside the
repository), through the night of 7-8 Dec. The writer, its prompt and its
settings were the same throughout.
