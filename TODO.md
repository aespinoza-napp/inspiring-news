# TODO

As of Wed 9 Dec 2026. **Delivery on Thu 17 Dec. Draft to the director: tomorrow, Thu 10.**
Everything else (done, dropped, later) is in `docs/roadmap.md`.

## You, now

- **Check the defence date.** The cover says "Defence date: 17 December 2026", but FIB's
  Art. 10 wants the director's acceptance at least 7 days before the defence (that
  would be tomorrow), and Art. 9 a positive follow-up milestone a month before (17 Nov).
  If 17 Dec is the deposit date and the defence comes later, the cover should say so.
- **Fill the gaps only you can, before tomorrow's draft** (`\pending` in
  `docs/final_document/`):
  - chapter 3, budget: each role's hourly cost with its source; the laptop's price
  - chapter 3, dates: the follow-up milestone, the defence; how often you met the director
- **Read** chapter 7, 8.2, 9 and the abstract first, once the PDF builds again (below).
- **By Fri 11:** your own abstract and final remarks (and acknowledgements, if you want them).

## Claude, on your word

- **Done 10 Dec: the thesis builds again.** The writing results' four placeholders are
  `\pending` notes (abstract, 7.5 "The articles at the end" and the profile, 9.1 RQ4):
  fill them once the drafts are scored. `main.pdf` is 10 Dec's: 200 pages, no LaTeX
  warning, 17 `\pending` left. TeX Live's extra packages are now baked into a local
  image (`docker/thesis.Dockerfile`), so `make thesis` takes ~10 s, offline.
- **Finish the writing evaluation:** 9 of 20 drafts written, 3 scored. Groq's free daily
  tokens allow about one draft every 30 min. Then score them, and you check 20
  sentences by hand (~1 h). The results go into chapters 6, 7 and 9.
- **Run the selection experiment** (`experiments/selection-taught/`: protocol and
  split frozen 7 Dec, not run yet). It also runs the AI on the 3 and 7 Dec rounds,
  which takes RQ1's comparison from 18 rounds to 22.
- **Days 4 and 5 of discovery and trends,** one a day: today and tomorrow at the latest.
- **Source checks:** the third was due 8 Dec and hasn't run (run it now); the
  fourth and last is on 15 Dec. From `backend/`:
  `uv run python -m src.evaluation.experiments sources`.
- **Commit:** nothing since 3 Dec is committed (the thesis, the label review, the
  writing and cohesion experiments).

## Until the delivery

| Day | |
|---|---|
| Thu 10 | Draft to the director |
| Mon 14 | Director's comments |
| Tue 15 | Last source check; every `./scripts/check.sh` target; PDF rebuilt |
| Wed 16 | No `\pending` left except the ones you choose to keep; sign off |
| Thu 17 | **Deliver** |

## While running things

- The dev backend runs out of memory on long `/enrich` runs (512 MiB, `restart: no`):
  `docker restart docker-backend-1` every ~50 new pages.
