# Does the AI choose like the author once it has seen the author's choices?

Written on 7 Dec 2026, **before any run on the test rounds**. Asked by the author the same
day: test whether the AI would select what they selected, compare it again after training it
on their choices, and make the judgements a good evaluation set. This is step 2 to 4 of
`docs/decisions/selection.md`, "Iterating on what people decide": one change to the AI's choice,
tried on rounds already decided, judged on rounds it never learnt from.

## The evaluation set (frozen: `split.json`)

Every round the author judged on `/discover` up to 7 Dec. All are **blind**: the AI never ran on
a round before the author sent it (on 2 Dec it was run after the fact, and on the 3 and 7 Dec
rounds it had not run at all).

| Split | Rounds | Candidates shown | Chosen (sent) | Not for us | Use |
|---|---|---|---|---|---|
| train | 13 (20 Oct - 27 Nov) | 235 | 26 | 5 | what the AI is taught from, and what any weight is fitted on |
| test | 10 (2 - 7 Dec) | 184 | 29 | 28 | what is reported; nothing is fitted or tuned on it |
| devastating | 4 (30 Oct) | 63 | 5 | 0 | the other edition's question; the AI as it is only |
| later | 0 | | | | any blind round judged after 7 Dec: test only, never train |

Label: a candidate is **chosen** when the author sent it to analysis; every other shown
candidate is **not chosen**, and the ones they marked **not for us** are a subset of those. A
test round with no pick (one, 3 Dec, 12 marked not for us) counts only where a measure does not
need a pick.

The 9 test candidates that had also been shown in a train round are kept: none of them is a
train example (chosen or not for us), so the taught prompt never names one.

## The systems

| | System | Trained on |
|---|---|---|
| A0 | The ranking's order, as the author saw the list | nothing (the app's ranking) |
| A1 | The app's AI selection as it is: `openai/gpt-oss-120b` on Groq, `ai_selector.py`'s prompt | nothing |
| **A2** | **A1 with the author's examples**: the same prompt, the same model, plus a block listing the train rounds' 26 chosen stories (title, outlet, language, the reasons the author gave, where they gave any) and 5 not for us (with why), and the instruction to score as this editor would | the train rounds, in context |
| A3 | Laya `worth_offering`, fine-tuned on 23 Oct on Claude's labels of October's candidates | not the author's labels |
| A4 | A logistic regression over A1's score and the ranking's score | fitted on the train rounds |

A2 is the one change under test. Its prompt is written once, in the code, and is run once on the
test rounds; nothing in it is changed after seeing a test result.

## Measures

**Primary**, decided now: the mean over test rounds with at least one pick of the per-round AUC
of the system's score for the author's picks against the rest of the round's shown candidates
(ties count half), **A2 minus A1, paired by round**, with a 95% bootstrap interval over the
rounds (10,000 resamples, seed 0).

- Interval above 0: A2 chooses more like the author. Below 0: less. Across 0: no difference
  shown on this set.
- Only above 0 is the examples block proposed for the app, and then to the author, not
  switched on: it would change every later AI selection, and RQ3's numbers with it.

**Secondary**, per system, each with its interval:

- the same mean per-round AUC (A0, A1, A2, A3, A4);
- the app's own picks (score at least 6, at most 2 per group, 5 in a trending round),
  precision, recall and Cohen's kappa against the author's, as on 2 Dec (A1, A2, A3);
- R-precision: of the system's best k (k = the author's picks in that round, ties broken by
  the list's order), the share the author chose;
- not for us picked: of the system's picks, the share the author had marked not for us.

**Noise**: A1 was run on 2 Dec on five of the test rounds. Run again on them on 7 Dec, the mean
absolute change of a score, the picks that change and the AUC difference say how far one run
moves from the next; a difference between A1 and A2 inside that is read as noise.

**RQ3**, apart from this: the app's AI (its own route, as on 2 Dec) is run on the five Positive
rounds of 3 and 7 Dec and the four Devastating ones, and `experiments selection --backend`
reports the 22 Positive rounds with picks as the 18 of 2 Dec were.

## What was seen before this was written

- The train rounds only, measured on 7 Dec: the mean per-round AUC of A1's 2 Dec score is
  0.709 over 13 rounds, of the ranking's score 0.885 and of the list's position 0.884. The
  author's picks sit in the first eight of the list in all but one case. This is why A0 is
  reported beside everything.
- The 2 Dec report's per-round results on the five test rounds of 2 Dec (A1 only).
- Not seen: any score of A2, A3 or A4 on a test round, or A1's on the 3 and 7 Dec rounds.

## Guards

- **One model.** Every batch must be answered by `openai/gpt-oss-120b` on Groq. A batch that
  falls back to the local model (Groq capped or unreachable) makes that round's run invalid: it is
  run again later, never mixed. Groq's free plan bills nothing.
- **Nothing of a test round reaches the prompt.** The examples are built from `split.json`'s
  train rounds only, and the code refuses to build them from any other.
- The taught runs are written to this folder, never to the rounds in the lake, so the app's
  record of what its AI chose stays the app's.

## What it cannot tell

- **The author sees the list ranked.** Picks follow its order, so A0's agreement mixes taste and
  the order of reading. The AI sees the same list, unranked by it.
- **Sends, not "would publish".** A pick is what the author sent to analysis (1 to 7 a round), not
  the five they would publish of the 24 Nov protocol.
- **One author, 9 test rounds with picks.** `selection.md` expects intervals too wide to tell
  two versions apart below some twenty rounds. A difference not shown here is not a difference
  ruled out; the later rounds are where it can be.
