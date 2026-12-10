# Does the joined pipeline hold together? (7 Dec 2026)

The thesis's RQ4 asks whether the stages, joined, hand each other what they
should. Two checks, both read-only, both on the running stack's lake:

1. **The lake's integrity** (`./scripts/check.sh lake`, `src/services/lake_integrity.py`):
   every record's id, its parent in the layer before, the hash of its body, and
   each verdict the reader serves against the report it came from.
   Result in `lake-integrity.json`.
2. **Every article sent to analysis, followed** (`funnel.py`, with the app's own
   trace, `src/services/trace.py`): each URL a `/discover` round queued, through
   its job, the lake's three layers, admission, the verdict, the reader's
   decision and the drafts. Result in `funnel.json`, one row per article.

## The lake

522 runs, 520 complete; 522 raw, 522 processed and 520 exploitation records;
2,084 manifest entries. **0 errors**: no record without its parent, no body
whose hash moved, no served verdict that disagrees with its report.
418 warnings, all `no_code_revision`: records that cannot say which code wrote
them, from images built before `CODE_REVISION` was passed in (the first
integrity check, 3 Nov, found 37 of 37); 92 of the first 200 listed are the
WordPress import's posts. The two incomplete runs are the two Devastating
writes below.

## The funnel

58 rounds since 20 Oct; 25 sent articles to analysis; 59 articles sent.

| Stage | Positive | Devastating |
|---|---:|---:|
| Sent from a round | 55 | 4 |
| Became a job | 55 | 4 |
| Job finished | 53 | 4 |
| Reached the exploitation layer | 53 | 1 |
| Admitted | 43 | 1 |
| Verdict TRUE / UNVERIFIED / FALSE | 7 / 20 / 16 | (not checked) |
| Publishable | 27 | 1 |
| In the reader | 27 | 1 |
| Drafted | 4 | 1 |

Every article that did not reach the next stage is accounted for:

- **2 jobs failed at extraction** ("Could not extract article content"): one
  El País page (20 Oct) and one Good News Network page (2 Dec). The failure is
  the job's, reported, and nothing was written: correct behaviour.
- **3 Devastating jobs finished with nothing in the lake** (30 Oct). Two are the
  failed writes of the edition's first day, fixed the same day (`d047709`); one
  was answered from the analysis cache, which by design writes no new run.
- **10 rejected at admission**: 8 not of positive impact, 2 off topic. A
  rejection is a recorded decision, not a break.
- **Publishable against the reader: 27 = 27** (Positive). Every publishable
  article is served and nothing unpublishable is; the reader's 28 Positive
  articles on 7 Dec are these 27 and one analysed directly, not from a round.

No break between two stages was found that is not either a reported failure or
a fixed one.

## One break found later, at the last joint (7 Dec, the writing evaluation)

The writing evaluation's first draft (`experiments/writing/`, draft
`a94a1875192f00ad`) showed a joint the funnel above cannot see, between the
writer and the draft's own check. `gpt-oss-120b` cited all 33 of its citations
as `【1】`, not `[1]`; every stage after the writer reads `[n]`, so the check
found no cited sentence, checked none, listed all 33 as uncited, and the draft
stayed approvable (approval needs a check that ran, not a checked sentence).
The writer's other drafts that day cite `[n]`. Fixed in the repository the same
evening (`draft_checks.LENTICULAR`, applied by `repair_citations`, two tests);
the running image was left as it was, so the writing evaluation measures the
flow as it was.

## What it shows about the stages, not the joints

- **16 of the 43 admitted Positive articles came back FALSE** (37%), 11 with
  `gpt-oss-120b` as the verifier and 5 with the 3B, all from outlets such as
  the Guardian, Nature, Smithsonian and Carbon Brief. A FALSE on a whole
  article is worst-claim-wins over its four checked claims. **None was checked
  by hand**: they are more likely the verifier over-flagging (and the
  one-changed-detail rule) than 16 false articles, and they are the first place
  to look. The pipeline handled them correctly: none was published.
- **Drafts are rare**: 5 of 28 publishable articles have one. The writing
  stage is reached by a person's request, not automatically.

## Reproduce

```bash
docker exec docker-backend-1 python -m src.services.lake_integrity
docker exec -e PYTHONPATH=/app docker-backend-1 \
    python data/evaluation/experiments/cohesion/funnel.py \
    > backend/data/evaluation/experiments/cohesion/funnel.json
```
