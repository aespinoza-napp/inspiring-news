# TODO

As of Wed 16 Dec 2026. **Thu 17 Dec, 13:00: FIB's follow-up milestone** (a document in
Racó, accepted by the director). Final report by 18 Jan; defence 26-29 Jan 2027 (planned).
Everything else (done, dropped, later) is in `docs/roadmap.md`.

## You, now

- **Upload the follow-up report** (`docs/final_document/main.pdf`) to Racó before 13:00 on
  the 17th, agreed with the director. FIB says this milestone is the only moment to change
  the thesis's title and description: check that Racó has the title of 8 Dec.
- **Check the hours** (Table A.1: 840 done, 60 left) and the plan to January (Table 8.2).
- The thesis was condensed on 16 Dec (200 pages to 57); the long version is commit `d196cbd`.
  For the final report, `main.tex` says how to swap chapter 8 for the conclusions, where
  your final remarks go.

## Claude, on your word

- **Done 10 Dec: the thesis builds again.** The writing results' four placeholders are
  `\pending` notes (abstract, 7.5 "The articles at the end" and the profile, 9.1 RQ4):
  fill them once the drafts are scored (since 16 Dec they are the three scored
  drafts' figures, marked preliminary, in the abstract, 6.4 and 8.1). TeX Live's extra packages are now baked into a local
  image (`docker/thesis.Dockerfile`), so `make thesis` takes ~10 s, offline.
- **Finish the writing evaluation:** 11 of 20 drafts written, 3 scored. Groq's free daily
  tokens allow about one draft every 30 min. Then score them, and you check 20
  sentences by hand (~1 h). The results go into chapters 6, 7 and 9.
- **Run the selection experiment** (`experiments/selection-taught/`: protocol and
  split frozen 7 Dec, not run yet). It also runs the AI on the 3 and 7 Dec rounds,
  which takes RQ1's comparison from 18 rounds to 22.
- **Days 4 and 5 of discovery and trends,** one a day, 18 - 22 Dec.
- **Source checks:** the third was due 8 Dec and hasn't run (run it now); the
  fourth and last is on 15 Dec. From `backend/`:
  `uv run python -m src.evaluation.experiments sources`.
- **Commit:** nothing since 3 Dec is committed (the thesis, the label review, the
  writing and cohesion experiments).

## Until the defence (60 h, the report's Table 8.2)

| Dates | Task | Hours |
|---|---|---:|
| 18 - 22 Dec | Days 4 and 5 of discovery; last source check | 3 |
| 18 Dec - 8 Jan | The AI on the rounds already decided; the taught selection | 5 |
| 18 Dec - 8 Jan | Nine more drafts, seventeen scored, 20 sentences judged by you | 8 |
| 28 Dec - 8 Jan | The verifier with paid resources: Claude as the reader, and Google's search | 5 |
| 7 - 9 Jan | Fourteen claims labelled again, blind | 4 |
| 10 - 12 Jan | Version closed: every check run once more | 5 |
| 4 - 18 Jan | Final report, with the director's comments | 18 |
| 18 - 28 Jan | Slides and rehearsal | 12 |

## While running things

- The dev backend runs out of memory on long `/enrich` runs (512 MiB, `restart: no`):
  `docker restart docker-backend-1` every ~50 new pages.
