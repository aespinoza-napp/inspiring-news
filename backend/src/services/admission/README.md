# Admission

Decides whether an enriched article is worth fact-checking at all - since 2026-12-10, **only whether
it is a story already stored**. A module of its own, run by `AnalysisService` **before** the
fact-checker (`src/services/fact_checker/`), which does not know it exists.

```
discover -> rank -> a person or the AI picks -> extract -> enrich -> admission -> fact-check -> store
                                                                       |
                                                                       +-- a duplicate: no search, no LLM call;
                                                                           stored with its reason
```

| Piece | File | Question it answers | Needs |
|---|---|---|---|
| Duplicate detection | `duplicate_detector.py` (`DuplicateDetector.check` / `.remember`) | Is the same story already stored, from any outlet? | The shared `VectorRepository` |
| Composition | `admission_filter.py` (`AdmissionFilter.admit` / `.remember`) | The duplicate check, its phases and its reason | The above |

## The topic and tone gates, removed (2026-12-10)

Until 10 Dec admission also asked whether the article was **on topic** (`TopicFilter`, its topics'
confidence against `topic_min_confidence`) and **of the tone its edition asks for** (the
positive-impact score against `positive_impact_min_score`, or the devastation score against
`devastation_min_score`). The author removed both and kept the duplicate check:

- **Every analysed article is chosen first.** `/discover` reads the sources of the topic groups asked
  for, ranks the candidates by their positive (or devastating) reading and their fit with the groups,
  and a person or the AI picks at most 20 (`docs/decisions/selection.md`). The two gates asked the same
  questions again, with a coarser reading: a word count of upbeat words, and a topic confidence.
- **They turned the editor's picks away.** Against the editor's choices (`experiments admission`,
  2026-11-25, 13 picks), the defaults turned away 3 of 13 - light culture stories chosen for their
  audience, which the impact score rates low - and the impact score's AUC was 0.689 [0.512, 0.855]
  (`docs/experiments.md`, "admission").
- **No one else makes the duplicate check.** The same story from a second outlet is not checked twice.

`topic_filter.py` is gone. `positive_impact.py` and `devastation.py` stay: the draft review and the
corrector score a text's tone with them (`src/services/corrector/`), and so do their thresholds.
`experiments admission` still replays the old gates over the lake, as a record of what they did.

What else changed with them:

- **Imports ask no admission.** An export's posts, the site's posts and the news the pipeline proposes
  (`AnalysisService.analyze_news(verify=False)`) went through admission recorded and deciding nothing;
  now they go straight from enrichment to storage. A verified import still asks the duplicate check.
- **`POST /ingest`** (bulk, queues everything it finds) has no topic gate behind it any more: its
  topic keyword filter and the mission screen are all that keep it on topic
  (`src/services/ingestion_service.py`). `/discover`'s rounds are the way in.
- **A report since then carries no gate verdict:** `topic_ok`, `positive_ok` and `impact_score` are
  `None` (records written before keep theirs), and the `/analyze` response's `validity` lost `hasTopic`,
  `impactScore` and `impactReasons` (cache schema 17).

## Things that must stay true

- **`remember` runs after the fact-check, never at admission.** The same Qdrant collection is the
  internal corpus `EvidenceRetriever` searches; stored earlier, the article is found as evidence for
  its own claims. `AnalysisService._check` owns that order.
- **Duplicates are matched excluding the article's own URL.** Extraction mints a new id every run, so
  re-analysing a URL would otherwise match its stored copy at similarity 1.0.
  `docs/decisions/incidents.md`.
- **The phase literals are unchanged** - `validating`, `validated`, `skipped` - because the frontend's
  `PhaseStepper` matches them. `validated` now carries `duplicate`, `passed`, `similarity` and
  `edition`.
- Thresholds (`duplicate_threshold`, `relatedness_threshold`) are per call, like everywhere else
  (`docs/decisions/thresholds.md`).

The report keeps `duplicate`, `skipped_reason` (`duplicate_article`) and `failed_stage =
admission_filter` for a rejected article, and the stored records keep their shape.

Tests: `backend/tests/services/admission/`.
