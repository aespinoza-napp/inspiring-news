# Campaign 20261104-speed (closed)

Goal: 20 s a claim without losing accuracy
Target: median <= 20 s, p90 <= 30 s a claim
Tries: 0 of 15

| Try | Kind | Mode | Model | Decision | Net | Accuracy | Conf. wrong | Median s | p90 s | Hypothesis |
|---:|---|---|---|---|---:|---:|---:|---:|---:|---|
| 0 | baseline | replay | llama3.2:3b-bench | pending (69 done) |  |  |  |  |  | The current defaults (per-source verifier, evidence independence on) replayed on |

Best kept: -

Closed: Superseded before any try: AVeriTeC replaced the custom set as the benchmark on 5 Nov, the day after this campaign opened on the custom set's train half (frozen since 17 Nov). Only the baseline replay ran (69 claims, never scored) and no try was proposed, so nothing goes to the test half.

## Try 0: baseline, replay (pending)

- Hypothesis: The current defaults (per-source verifier, evidence independence on) replayed on cc053417c0cb's evidence: what every try is compared with
- Predicted: About 45-50% accuracy and a median near 50 s a claim, the model most of it (the 22 Oct per-source replays)
- Thresholds: {}; model llama3.2:3b-bench; commit 15f53df43f12

## What goes to the test half

Nothing: no try was kept.

These are train-half figures on 69 claims, whose labels are mostly the AI pass's and unreviewed.
