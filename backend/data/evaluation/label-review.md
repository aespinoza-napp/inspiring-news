# The review of the AI-proposed labels

Recorded 2026-12-07, on the author's statement that day.

The custom set was frozen on 2026-11-17, when the labelling tool was removed,
before its 108 AI-proposed labels had been reviewed through it. The review was
first recorded only here; on 2026-12-08, at the author's request, it went into
the files too (below).

- **What:** every label the AI labelling pass proposed: 108 of the custom set's
  139 (78 natural claims and the 30 synthetic refuted ones), each still marked
  in its note (`[AI label: ...]`) until 2026-12-08. On the same statement, the author also
  reviewed the AI pass's labels of the discovery candidates (RQ1) and of the
  articles' topics (the topic-classifier experiments).
- **Who:** the author, the set's only annotator.
- **When:** by 2026-12-07.
- **Outcome:** every label kept as proposed ("everything is according to what
  has been written").
- **How it can be read:** the labels are the annotator's own or reviewed by the
  annotator. The review was made with the proposed label in view, so 108 kept
  of 108 validates the labels but is not a blind agreement between a model and
  a person (a blind re-label was planned and not made: thesis 6.3, "Labels
  verification").

No figure computed on the set changes: no label changed.

## In the files, 2026-12-08

At the author's request the review is now in the 108 records themselves:

- the `[AI label: Claude, <date> - not yet checked by the human annotator]`
  marker left each note;
- each record gained a `labelReview`: `proposedBy` (the AI labelling pass),
  `proposedAt` (the marker's date), `reviewedBy` (the annotator),
  `reviewedAt` (2026-12-07), `outcome` (`kept`), `blind` (`false`), and
  `claudeCheck` (below). It sits beside `review`, which is a different thing:
  the blind second label of the recheck sample (`split.json`, 14 facts, none
  made yet);
- notes that still asked for a re-check say what it found (fact049, fact053,
  fact064, fact138), fact140's "decide once" says what was decided, fact148
  loses "Need a look", and "refused this session" reads "refused automated
  access" (fact089, fact112, fact128, fact135).

No label and no other field changed (checked against `HEAD`).
`custom_en_es.jsonl` was rewritten the same way and equals the files. Each
file keeps the line ending it was committed with (62 of 139 are CRLF).
`tests/test_gold_set_integrity.py` accepts `labelReview` where it asked for the
marker, and holds every `labelReview` complete.

The set's sha256 changed with the bytes, and it is part of a run's key: a run
on the custom set from now on lands under a new key, and an `iterate` campaign
pinned to the old hash will not continue. Earlier reports keep the hash they
were run on; their figures are unaffected (no label changed).

## Claude's check, 2026-12-08

Asked by the author: Claude read every one of the 108 labels against the
evidence its own note records, and the four whose note left something open
against the sources.

- **All 108 consistent** with their notes' evidence; no label change proposed.
  The 30 synthetic FALSE: each substitution changes the decisive detail, and
  the evidence of the fact it came from refutes it.
- **fact064 (TRUE) holds:** Ember's chart on p. 23 of its PDF lists
  pharmaceuticals (-29% from its peak) among the eight sectors where fossil
  use is falling; three are still rising. Eight of 11.
- **fact138 (TRUE) holds, as the article means it:** the Guardian's sentence
  after the claim says the 38 "were among 190 cases of locally acquired dengue
  across Florida", so the 38 are the week's, as the state's report says. Its
  previous sentence is the 212 travel cases "so far in 2026", so a reader
  taking "the same period" literally would read 2026 to date (190): ambiguous
  in the sentence, settled by the article.
- **fact049 (UNVERIFIED) stands:** the study was found (Tanaka et al., last
  author Nirao M. Shah, "A brain locus for viable gestation", bioRxiv, 22 Sep
  2026); its abstract confirms that ablating the neurons "precludes
  implantation and abrogates viable pregnancy", but not the "fewer than 0.001
  per cent of all brain cells", and bioRxiv refuses automated access to the
  full text. TRUE if the full text states the fraction.
- **fact053 (UNVERIFIED) stands:** 44-70% found in no source; the press releases
  found cover the group's 2025 PNAS paper, and the 2026 abstract gives 59%.

What this check is not: Claude is the model family that proposed the labels in
October, so it catches slips (a label its own note does not support, a
substitution that does not contradict) but not the model's own way of reading a
claim. It is not independent and not blind.
