# Claude as the reader, and Claude's search for the 3B: results (16 Dec 2026)

Rules: `protocol.md`, written before the first call. Figures: `compare.py`. Runs:
A `042e348187e1`, B `fc6a37483c45`, C `49b7b9db6736` (`runs.json`).

## In short

- **Claude is almost never confidently wrong**: 1 of 26, against 12 for the 3B on the
  same sources.
- **It is not right more often than chance allows saying**: 13 of 26 against the 3B's
  10 (+11.5 points [-11.5, +34.6]).
- **What holds it back is the sources.** For 13 of the 26 claims it finds no source
  that speaks of the claim, and answers UNVERIFIED (right for 2 of them). Where a
  source speaks it is right 11 times of 13.
- **Better sources alone do little for the 3B**: 13 of 20 on the pages Claude's search
  found, 12 on its own.
- So both are limits: a weak reader does not use good sources, and a strong one does
  not get enough of them. Nothing is adopted.

## A and B: 26 claims, the same sources

11 natural claims the author labelled without a proposal (8 TRUE, 2 UNVERIFIED,
1 PARTIALLY_TRUE) and 15 altered ones (FALSE).

| Reader | Right of 26 | Natural, of 11 | Altered, of 15 | Confidently wrong | UNVERIFIED | Claude (A) minus this [95% CI] |
|---|---:|---:|---:|---:|---:|---|
| Always TRUE / always FALSE | 8 / 15 | 8 / 0 | 0 / 15 | 18 / 11 | | |
| Claude Sonnet, no sources (B) | 10 | 4 | 6 | 0 | 16 | +11.5 [-7.7, +30.8] |
| `llama3.2:3b` | 10 | 6 | 4 | 12 | 4 | +11.5 [-11.5, +34.6] |
| `gpt-oss-120b` | 14 | 4 | 10 | 4 | 8 | -3.8 [-26.9, +19.2] |
| `gpt-oss-20b` | 14 | 5 | 9 | 5 | 7 | -3.8 [-23.1, +15.4] |
| `qwen3.8-27b` | 16 | 4 | 12 | 6 | 6 | -11.5 [-30.8, +7.7] |
| **Claude Sonnet (A)** | 13 | 6 | 7 | **1** | 14 | |

"Confidently wrong": a wrong TRUE or FALSE. The sources are the same for all 26 claims;
in four of them Claude saw them in another order. No accuracy can be told from
another's.

**The claims where no source speaks** (looked at after the results, so not a planned
measure). On Claude's 13 the 3B still answered TRUE or FALSE 10 times, and the 120b and
qwen 7 times each. Their quotes there were read by Claude Opus on 16 Dec: most are about
something else. fact174 (512 dengue cases in Florida in 2026) is called FALSE by a page
on Zika in 2016, and fact178 (a study of 316 women) by another study, of 48. Such a
verdict is right by luck, because every altered claim is FALSE. In three the point is
arguable and Claude may be too strict: fact163 (the Arctic minimum comes in September),
fact154 and fact011.

## C: the 3B on the pages Claude's search found

| | 3B, its own search | 3B, Claude's pages | Claude, searching and reading (4 Nov) | Always TRUE |
|---|---:|---:|---:|---:|
| All 20 | 12 | 13 | 16 | 15 |
| The 11 labelled by the author | 6 | 7 | 8 | 8 |

+5.0 points [-10.0, +20.0] on the 20. Two claims had no page that could be read
(fact037, fact081).

## Cost

138 calls on the claude.ai subscription, all answered: $0.99 at the API's list price,
not charged. The five-hour window went from 56% to 68%, this session's own use
included. A call took about 3 s.

## What it cannot say

- 26 claims, 15 of them altered; 20 claims with none FALSE. Only a very large difference
  could show, and only the confident errors are one.
- They are train claims, whose errors had been read before.
- The readers see 700 characters a source, so "no source speaks" can also mean that the
  passage shown was the wrong one.
- B shows what Claude knows or guesses without reading: it calls 6 of the 15 altered
  claims FALSE.

## Left

Google's search, as the pipeline's engine on the same claims. The Custom Search JSON API
is closed to new customers and ends on 1 January 2027. What is left is Gemini's grounding
with Google Search: it needs a project with billing, with 5,000 searches a month free and
$14 per 1,000 after that (Google's price page, read 16 Dec).
