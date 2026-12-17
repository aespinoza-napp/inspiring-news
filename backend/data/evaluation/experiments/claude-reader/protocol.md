# Claude as the reader, and Claude's search for the 3B: protocol

Written 16 Dec 2026, before the first call. Asked for by the author: try some
claims with resources the pipeline does not pay for, Claude through `claude -p`
and, if possible, Google's search.

## The question

Does the distance to people's verdicts shrink more with a stronger reader on the
same sources, or with better sources for the same reader?

## Claims

Train half only. The test half is not run, read or reported.

- **A, B: 26 claims.** The 11 train claims the author labelled without a proposal
  (no `labelReview`), and the 15 altered ones, FALSE by construction. The other 43
  are left out: Claude proposed their labels, so Claude agreeing with them would
  partly measure Claude agreeing with itself.
- **C: 20 claims,** the ones Claude searched blind on 4 Nov
  (`experiments/claude-search/claude.jsonl`). Their first 11 are the author's own.

## Runs

| | Reader | Sources |
|---|---|---|
| A | Claude Sonnet, `claude -p`, no tools | the 30 Nov search's (`1cefe7880828`), replayed, as the 3B and three Groq models read them |
| B | Claude Sonnet, `claude -p`, no tools | none (closed book): what it remembers or guesses |
| C | `llama3.2:3b-bench` | the pages Claude's search found on 4 Nov, read as the oracle condition reads the annotator's |

Thresholds: `code_defaults_2026-11-30.json`, as in `1cefe7880828`. One run each.

## How it is read

- Beside always answering TRUE and always answering FALSE on the same claims.
- A against the 3B, `gpt-oss-120b` and `qwen3.8-27b` on the same 26, paired, with
  a 95% bootstrap interval. The two kinds of claim are always given apart.
- C against the 3B's own search on the same 20, paired.
- **Nothing is adopted and no default changes**, whatever the result: 26 and 20
  claims can only show a very large difference.
- A run stopped by the plan's ceiling is reported with the claims it has.

## Limits known beforehand

- 26 claims, 15 of them altered: a detector of edited sentences looks better here
  than on real news.
- `claude -p` takes no temperature, so a second run need not agree.
- C's sources were chosen by Claude after deciding its verdict, and nine of the 20
  labels were proposed by Claude.
- Google's search is not run: the Custom Search JSON API is closed to new
  customers, and Gemini's grounding with Google Search needs a billed project.
- Usage: the subscription only, never credits; stops at 80% of either window, so
  the author keeps room for the rest of the day.
