# Where the annotators' sources are lost (16 Dec 2026)

The 140 balanced dev claims, evidence `1ee9810b5fa1` (the knowledge store through
BM25), which every verifier of `experiments/verifier/averitec-balanced.md` read.
`trace_sources.py` makes these figures.

| The page the annotators used | Claims of 140 |
|---|---:|
| is in the claim's store, with text | 110 |
| is in the first 8 results of one of the three queries | 22 |
| reaches the models (one of the five ranked sources) | **7** |

Of the 22, 8 were refused by the date gate, 6 were cut at five sources and 1 was the
second page of a site already kept. With 50 results a query instead of 8, 57 claims
would have the page among them; with 100, 69.

**What it does not say.** Another page can state the same fact, so this is not a count
of claims without evidence. An address rewritten by a site, or archived anywhere but
at the Web Archive, is missed (2 claims have such a link).
