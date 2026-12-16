# Script: Automating the Newsroom (15 minutes)

The deck: https://claude.ai/artifact/4afRG1yzFR2sAfZdXJjzWU (16 slides). Written
13 Dec 2026 for the rehearsal on the 14th and the defence on the 17th.

Each slide below has the **point** (one sentence, the thing to remember if you
forget everything else), what to **say** (short sentences, easy to speak), what to
**emphasise**, and the **bridge** to the next slide. The speaker notes in the deck
hold more detail than you will say; this file is the spoken version. Timings add
up to about 14 minutes, which leaves a minute in hand.

## The thread, in one sentence

> A small constructive newspaper repeats three jobs by hand; I joined them into one
> pipeline, measured every stage the way the literature does, and found that the
> ranking and the records hold, good news is mostly true but thinly sourced, the
> model that reads the evidence is the limit, and the whole is not yet proven end
> to end.

If you lose your place, come back to this sentence.

## The order, and why

The talk follows the overview (slide 3) lane by lane, and every stage slide says
which research question it answers. A small marker at the top right (FIND · CHECK ·
WRITE · PUBLISH) shows where you are. Names and topics come at the end, in PUBLISH,
because they are what relates every story to the others in the graph and the
universe.

| # | Slide | Lane | Answers | Time |
|---|---|---|---|---|
| 1 | Cover | | | 0:20 |
| 2 | Three jobs, and what we ask of each | the problem | RQ1–RQ4 | 0:45 |
| 3 | Sixteen steps in four lanes | the map | all | 1:05 |
| 4 | Little data, so the literature decides | method | all | 0:50 |
| 5 | One score from four signals | FIND | RQ1 | 1:05 |
| 6 | Tuned day by day; the editor picks | FIND | RQ1 | 1:00 |
| 7 | Checking follows four steps | CHECK | RQ2 | 1:10 |
| 8 | Same evidence, six readers | CHECK | RQ2, RQ3 | 1:15 |
| 9 | Review every draft; evaluate it | WRITE | RQ4 | 1:00 |
| 10 | Every record in three zones | PUBLISH | RQ4 | 0:45 |
| 11 | The names and topics that join the stories | PUBLISH | RQ4 | 0:45 |
| 12 | Every story joined by the names it shares (the universe) | PUBLISH | RQ4 | 0:50 |
| 13 | Each part is tested; the whole is not yet | the whole | RQ4 | 1:00 |
| 14 | Conclusions | | RQ1–RQ4 | 0:45 |
| 15 | Limitations | | | 0:40 |
| 16 | Future work, thank you | | | 0:40 |

---

## 1 · Cover (20 s)

**Point:** three jobs, automated, in two languages, with no paid service.

**Say:**
"Good morning. My thesis is *Automating the Newsroom*. I worked with a small
constructive newspaper, Inspiring News, and automated the three jobs it repeats
for every post: finding a story, checking what it claims, and writing it. In
English and Spanish, with open models, and with no paid service."

**Emphasise:** *automating*, not *replacing*. The thesis never claims a journalist
is replaced.

**Bridge:** "First, the problem."

## 2 · Three jobs done by hand, and what we ask of each (45 s)

**Point:** each job by hand becomes one research question; RQ4 asks about the whole.

**Say:**
"Inspiring News publishes constructive news: progress and solutions, not only
problems. It has 206 posts since February 2025, almost one every weekday. Every
post is three jobs done by hand.

Find: read dozens of outlets to find one story. RQ1: does ranking the open web on
the editor's topics make this easier, and does an AI choose like the editor?

Check: search every figure and every name. RQ2: can the claims be verified on the
open web, and can each error be traced to a stage? RQ3: given the same evidence,
how close do models come to people?

Write: 800 to 1,200 words, every fact from a source. RQ4: how faithful is the draft
to its sources? And RQ4 also asks about the whole: joined together, do the stages
hold, and where do we still need a person?"

**Emphasise:** one question per job. Point at the dark bar when you say "the
whole": you come back to it on slide 13.

**Bridge:** "This is the system that answers them."

## 3 · Sixteen steps, from 65 sources to the readers' universe (65 s)

**Point:** this is the map; the rest of the talk walks it lane by lane.

**Say:**
"This is the map for the rest of the talk: four lanes, sixteen steps. On the left,
each lane's research question. The yellow boxes are where a person decides; there
are only two.

FIND: a round reads up to three topic groups from 65 sources, drops what the site
never publishes, and ranks the rest. The editor picks.

CHECK: two to four claims per article, searched on the open web with our own search
engine, ranked, and judged one source at a time. Every verdict must cite and quote
its source.

WRITE: only an article that checked out is drafted, only from its sources, then
checked again sentence by sentence, and reviewed.

PUBLISH: a person approves it. Once published, the story gets its names and topics,
goes into the data lake and the Neo4j graph, and the readers' universe is drawn
from that graph.

From here, I follow these lanes from top to bottom."

**Emphasise:** a person decides twice; nothing is published without a person.

**Bridge:** "Before the lanes, one word on how each choice in them was made."

## 4 · Little data, so the literature decides (50 s)

**Point:** at these sample sizes only large differences show, so choices come from
papers, and only what the data can decide is measured.

**Say:**
"One person can label only so much: 140 benchmark claims, 139 claims of our own,
18 rounds of the editor's choices, 20 drafts. With 140 claims an accuracy has an
interval of about plus or minus 8 points, so only differences of about 15 points
can show (Card and colleagues, 2020).

So most design choices come from published work, and the table says from where.
Where the data could decide, I measured it: with the rule written before the run,
on the same items, with an interval and a baseline.

Why that matters: on the first 40 benchmark claims, one family of models led by 20
points. On all 140, that lead was inside the noise."

**Emphasise:** *method before figures*: rule written first, same items, intervals.

**Bridge:** "Now the first lane: finding."

## 5 · One score from four signals; the editor sets the balance (65 s)

**Point:** a transparent weighted score beats a language model at ranking
(AUC 0.78 against 0.65).

**Say:**
"A round finds 60 to 80 candidates. Each gets one score from four signals, read
from the title, the summary and the source. No page is fetched and no language
model is asked.

Positive impact and topic fit come from the same embedding; the source's record
and its reliability add the rest. The editor has a slider: towards zero, the most
positive stories; towards one, the most on topic.

The weights are justified three ways. From the mission: 0.6 to the story, 0.4 to
its source. By measurement: each signal kept or dropped by its AUC on 117
candidates labelled before any score existed. The whole score reaches 0.78; the 3B
language model choosing reaches 0.65. And by transparency: it is a sum of named
parts, so every score can say why."

**Emphasise:** 0.78 against 0.65; explainable. Say the caveat yourself: "the labels
were proposed by an AI pass and reviewed by me, not blind."

**Bridge:** "It was not designed in one go. It was tuned day by day."

## 6 · Tuned day by day; then the editor picks five (60 s)

**Point:** the ranking helps the editor; the AI does not choose like the editor
(κ 0.19).

**Say:**
"Each change was tried on real rounds and kept only if it helped. Four changes
tried on the same five rounds took the stories not worth offering in the top twenty
from 29 to 17, and the pages that are not articles from 13 to 0. Since November,
what the editor rejects lowers similar stories: the AUC rose from 0.76 to 0.82.

Then the second half of RQ1: does an AI choose like the editor? Blind on both
sides, over 18 rounds, Cohen's kappa is 0.19: above chance, but only 'slight'.
About three in ten of the AI's picks were the editor's. So the ranking helps, but
the choice stays with the editor."

**Emphasise:** kappa is the slide's key measure (the big number in its dark box).
It is agreement *beyond chance*; 0.19 is "slight" (Landis and Koch). Raw agreement
would flatter the AI, because both leave out most of the twenty.

**Bridge:** "Second lane: checking."

## 7 · Checking follows the literature's four steps (70 s)

**Point:** a standard pipeline with two safeguards: cite and quote, and no
evidence means UNVERIFIED.

**Say:**
"Checking follows the four steps the literature uses: select, search, rank, verify.

One, select: the claims with the most context, each restated to stand alone.
Opinions are dropped.

Two, search the open web with SearXNG, which we host ourselves: no key, no fee. In
the benchmarks, any page from the claim's day on is refused, so the system cannot
read the fact-check itself.

Three, rank and gate: a page that is off target is cut before the model reads it.

Four, the verdict: the model reads one source at a time and must cite and quote it.
That change cut FALSE answers to true claims from 17 of 46 to 2. And when no source
supports a claim, it is UNVERIFIED, never FALSE."

**Emphasise:** "absence of evidence is not evidence of falsehood" (Glockner et al.,
2022). This matters for good news, which is mostly true but often has few sources.

**Bridge:** "How good is it? The benchmark."

## 8 · Same evidence, six readers: one beats the 3B baseline (75 s)

**Point:** on the same evidence only the reader changes, and the reader is the
limit, not the search.

**Say:**
"AVeriTeC: real claims, real web evidence, labelled by people. 140 claims,
balanced, 35 per label. The search fetched 670 sources once, and six readers read
exactly those sources, so the only difference is the reader.

The local 3B gets 30.7%. Always answering Refuted gets 25%, and the 3B's interval
includes it. The hosted models do 6 to 9 points better. Only qwen3.8-27b is above
the 3B with a paired interval above zero: plus 8.6 points.

And on our own 70 test claims, the annotator's own pages were no better than our
search. So the search is not the limit: the reader is."

**Emphasise:** "same evidence", "paired interval", "the reader is the limit". If
asked why the numbers are low: four balanced labels, so chance is 25%, and a reader
that goes one source at a time cannot answer *Conflicting*, so its ceiling is 75%.

**Bridge:** "Third lane: writing."

## 9 · Review every draft; evaluate with published metrics (60 s)

**Point:** every draft is checked in the app; the thesis evaluates the drafts with
FActScore and ALCE; the first figures are preliminary.

**Say:**
"A draft is written only from the sources of a story that checked out. Then two
different things happen.

It is *reviewed*, in the app, every time. MiniCheck scores each cited sentence
against its source; under 0.5 it is flagged. No check, no approval. A reviewer
model scores nine metrics against targets, and simple rules catch uncited
sentences and invented figures.

And it is *evaluated*, for the thesis, with two published metrics. FActScore: the
share of the draft's facts its sources support; here a fact is a checkable
sentence, which is stricter than the paper's atomic facts. ALCE: citation recall
and precision. On the first three drafts, 17 of 35 facts were supported, and recall
and precision were about 0.54. Preliminary, and a lower bound. The evaluation
already found a real bug: a draft whose citations no later step could read."

**Emphasise:** *reviewed* (every draft) against *evaluated* (the thesis); say
"preliminary". If asked about the method: two deviations from the papers were
written in the protocol before the run, and both make the figures lower bounds.
MiniCheck as the judge is still to be checked against your own blind judgement of
20 sentences: not done yet, so say so.

**Bridge:** "Once a person approves and publishes it, the story joins the records."

## 10 · Every record kept in three zones, with where it came from (45 s)

**Point:** the joints hold: 0 lineage errors in 1,564 records, 59 of 59 articles
traced.

**Say:**
"Every record lives in three zones, as data lakes do. Raw, as it was fetched.
Processed: enriched and checked, with its evidence. Exploitation: ready to serve.
The Neo4j graph and the vectors are views that can be rebuilt from the lake. Every
record carries its lineage: the run, a content hash, the code and the models.

The result for RQ4: 1,564 records with zero lineage errors, and 59 of 59 articles
followed through every stage."

**Emphasise:** zero errors; everything traceable.

**Bridge:** "In the graph, stories are joined by the names and topics they share.
Next, where those come from."

## 11 · The names and topics that join the stories, on a laptop (45 s)

**Point:** the names and topics are what relate every story to the others; they
come from ready-made models, benchmarked, self-hosted.

**Say:**
"Once a story is published, its names and its topics are what join it to every
other story. Two ready-made models find them. They were benchmarked against
rivals, not trained, because there is not enough labelled data to train them.

Names: GLiNER. On CoNLL it scores F1 0.59 in English and 0.73 in Spanish: level
with spaCy, below a hosted model, with no training, on a laptop.

Topics: a classifier on bge-m3 gets the topic right 66% of the time and the group
82%, on 56 of our articles: better than the 3B, close to Claude Sonnet, and free,
because bge-m3 is already loaded for search. No article leaves the machine."

**Emphasise:** names and topics are the glue of the graph. The trade-off: a little
accuracy for privacy and no cost.

**Bridge:** "And this is what they make possible."

## 12 · Every story joined by the names it shares (50 s)

**Point:** the readers' universe shows how everything relates, through the names
the stories share.

**Say:**
"This is the last step of PUBLISH: the readers' universe. It is a 3D app drawn from
the Neo4j graph, with every post the site publishes and the sections as regions.

What makes it more than a map is how a story connects. Open a story, and it shows
the names it shares and the other stories they reach. A rare name counts for more:
two stories that name the same small foundation are closer than two that name
España, which 42 of the 206 posts do. The diagram is a schematic: the line widths
are those weights.

And For you is a PageRank that starts from the reader's own stories: it walks along
the shared names and topics, and goes back to the reader's stories 15% of the time."

**Emphasise:** this is where the names pay off: they relate everything. The diagram
is a schematic; only España's 42 is a real count.

**Bridge:** "So the parts hold together. Is the whole right?"

## 13 · Each part is tested; the whole is not yet proven (60 s)

**Point:** cohesion is not correctness; good news is mostly true but thinly
sourced, so false claims must be made on purpose to test the whole.

**Say:**
"Every part is tested. There are unit tests for each stage. One integration test
runs the real stages from a URL to the lake. And on real runs, the lineage and the
funnel show that nothing is lost between stages. But parts that pass can still give
a wrong whole.

What does 'right' mean for good news? Of the 109 real claims of constructive news
in our set, none is FALSE: 91 are TRUE, 10 UNVERIFIED. Good news tends to be true.
What is scarce is sources: 34 of the 109 rest on one source or none.

So how do we test the whole? Three ways, from the literature. Gold substitution:
replace one stage at a time with its correct output, and see which one removes the
error. Done for the evidence: the annotator's pages gave no gain, so the reader is
the limit. Metamorphic tests: change one figure in a true article, and the verdict
must turn FALSE. No labels needed, and since real false good news is rare, we have
to make it. Our 3B caught only 3 of 15. And prospective: weeks of the paper's own
posts, labelled blind by two people."

**Emphasise:** *cohesion is not correctness*. This slide answers "you tested the
components, but is the whole right?" Own it.

**Bridge:** "To conclude."

## 14 · Conclusions: one answer per question (45 s)

**Point:** one sentence per research question.

**Say:**
"RQ1: the ranking helps the editor find constructive news, better than a language
model asked to choose, and it learns from rejections; but the AI does not choose
like the editor.

RQ2: claims can be checked on the open web, every verdict citing and quoting its
source, and no evidence means UNVERIFIED. Good news is mostly true, but thinly
sourced.

RQ3: on the same evidence, the model that reads is the limit, not the search.

RQ4: the stages hold together, every published story joins the graph and the
universe, and a person still decides twice: what to check and what to publish."

**Emphasise:** read the four bold lines; the numbers are there if asked.

**Bridge:** "And what these results cannot say."

## 15 · Limitations: what the results cannot say (40 s)

**Point:** an honest scope.

**Say:**
"The samples are small, so only large differences show. Our own labels were
reviewed by me, not made blind; that is why the main result is on AVeriTeC. The
local verifier is level with a constant answer. Each stage is measured, but the
chain end to end is not yet. The writing evaluation has three of twenty drafts
scored. With one editor there is no human ceiling, and the time saved was never
measured, so it is not claimed. And the search uses no API key, so engines can
refuse it; a failed search is reported, never counted as a verdict."

**Emphasise:** say these before the committee does.

**Bridge:** "Which sets the future work."

## 16 · Future work: the whole first, then a better reader (40 s)

**Point:** a concrete next step for each limitation.

**Say:**
"First, verify the whole pipeline: gold substitution at each stage, figures
changed on purpose, then the paper's own posts labelled blind by two people.
Second, a stronger reader: a local 9B already got 48 of 70 against the 3B's 41,
though the gap is still inside the noise. Third, finish the writing evaluation.
Fourth, a selection that learns from the editor, judged on later blind rounds.
And last, a trained, deterministic verifier in the JEPA style, once enough of the
paper's own claims are checked.

Thank you. I'm happy to take questions."

---

## Prepared answers

**"You tested every component. How do you know the whole works?"**
Slide 13. Cohesion is shown: 0 lineage errors, 59 of 59 traced, and an integration
test of the real stages. Correctness of the whole is not shown yet. The method is
gold substitution (FEVER and AVeriTeC score the evidence before the verdict),
metamorphic tests that need no labels, and a prospective blind evaluation. The
evidence stage is already substituted: −1.4 points [−14.3, +11.4], so the search is
not the limit. The next concrete step is the change-one-figure test on whole
articles, which needs no labels.

**"Is the news you show true?"**
Good news tends to be true. In our own set of constructive news, none of the 109
real claims is FALSE: 91 TRUE, 10 UNVERIFIED, 7 partly true, 1 misleading. The 30
FALSE claims in the set were all made by changing one detail, to test whether the
system catches them. What is hard is not falsehood but sources: for 34 of the 109
the annotator found one source or none, and 3 are backed only by the organisation
the story is about.

**"Why are the labels not blind?"**
One researcher. The AI proposed 108 of the custom set's 139 labels, and I reviewed
every one with the proposal in view. The thesis says so everywhere. That is why the
main verification result is on AVeriTeC, whose labels are other people's.

**"Why not just use a hosted model?"**
Privacy (the article and its sources leave the machine), cost, and
reproducibility. And on 140 claims the best hosted model is only +8.6 points
[+0.7, +16.4] above the 3B.

**"Why AVeriTeC and not FEVER?"**
FEVER's claims are altered Wikipedia sentences with Wikipedia as the only evidence.
Ours are real news checked on the open web. AVeriTeC has real claims, web evidence,
and refuses evidence from after the claim, the leak Glockner and colleagues warned
about.

**"30% accuracy is very low."**
Four balanced labels, so chance is 25%. Reading one source at a time, no reader can
answer *Conflicting*, so the ceiling is 75%. It is a 3B model on a laptop CPU, and
the point of the slide is the paired comparison on the same evidence, not the
absolute level.

**"Why kappa and not accuracy for the AI against the editor?"**
Both leave most of the twenty out, so raw agreement is high by default. Kappa
removes the agreement expected by chance.

**"How much time does it save?"**
Not measured, and not claimed. RQ4 is answered by extent: which steps run
unattended, at what quality, and where a person is still needed. A claim takes
about 44 s; a round about a minute.

**"Why is a claim without evidence UNVERIFIED and not FALSE?"**
Absence of evidence is not evidence of falsehood, and the counter-evidence often
does not exist yet (Glockner et al., 2022). For a constructive newspaper, whose
stories are mostly true but thinly sourced, calling a true story false is the
costlier error.

**"Why are names and topics at the end, not at extraction?"**
A story's names are taken only once it has checked out, and a published story is
enriched again from its text as published. Those names and topics are what join it
to the other stories in the graph and the universe, so they belong with
publishing.

**"How does the universe decide what is connected?"**
Two stories are connected by the names they share. Each shared name adds 1 / log2
of the number of stories naming it, so a rare name counts more than a common one.
For you is a personalised PageRank (Haveliwala, 2002) that restarts from the
reader's own stories 15% of the time.

**"What is the difference between RQ2 and RQ3?"**
RQ2 is the pipeline that produces a verdict: what is searched, and where an error
comes from. RQ3 holds the evidence fixed and compares only the reader, models
against people.

**"What is JEPA?"**
A joint-embedding predictive architecture (LeCun, 2022; I-JEPA, Assran et al.,
2023): it predicts in embedding space instead of generating text token by token, so
a decision is one fast, deterministic pass. It needs training data. Laya tried that
road on 23 October and could not be verified on data like production's.

**"How did you choose 0.6, 0.25 and 0.15?"** (slide 5; added 14 Dec)
They are reasoned, then checked. They are not fitted, and that is deliberate.
1. *The order comes from the data.* Each signal's own AUC on the 86 labelled
   candidates: the story's reading 0.75, the source's record 0.68, reliability
   0.49 (a coin). So the story gets most, the record comes next, and
   reliability gets least.
2. *Reliability is in on purpose.* It does not predict a positive story, but
   how far a source is trusted is part of what the paper offers. At 0.15 it
   costs 0.01 of AUC (0.778 with it, 0.785 without), inside intervals of
   about ±0.1.
3. *The data cannot choose more finely.* Re-scoring the saved readings with
   every combination in steps of 0.05, the AUC stays at about 0.75-0.77 for
   any story weight from 0.4 to 1.0. The "best" combination changes with every
   resample of the 86 (39 different winners in 300 bootstrap resamples). This
   is the flat maximum of linear models: with few labels, reasoned weights do
   as well as fitted ones on new data (Dawes, 1979; Wainer, 1976). Fitting
   them would fit the noise. (The grid rebuilds the source record from the
   saved data, so the chosen weights give 0.764 there instead of 0.778. Read
   the shape, not the third decimal.)

The 0.6 is now the editor's slider: it is split between positive impact and
topic (default 0.24 + 0.36). It was set at 0.6 where the round's own topic
stopped gaining: 194 of 200 in the top twenties.

**"How is the AUC computed? On what?"** (slides 5-6)
On 117 candidates from the five discovery rounds of 6 Oct 2026. Each was
labelled by hand, on three levels, before any score existed: 62 not worth
offering, 33 worth offering, 22 clearly positive. The labels were proposed by
Claude and reviewed by me, so they are not blind. The AUC is taken over the 86
that the mission screen keeps, because the ranking only orders what passes the
screen: 54 worth offering (22 of them clearly positive) against 32 not.
Take every pair of one story worth offering and one that is not: 54 × 32 =
1,728 pairs. The AUC is the share of pairs in which the score puts the good one
higher, with a tie counting half. 0.5 is a coin; 1.0 is a perfect order. It is
the area under the ROC curve, which is the same as Mann-Whitney's U (Hanley and
McNeil, 1982; Fawcett, 2006). The interval comes from 2,000 bootstrap
resamples of the 86: 0.78 [0.67, 0.87].
The 0.65 is the same AUC computed from the 0-10 score that the 3B gave each
candidate when "Let the AI choose" ran on each round with its topics: 0.65
[0.53, 0.76]. **Paired on the same 86 the gap is +0.10 [-0.02, +0.23]**
(recomputed 14 Dec). So the ranking is ahead and also free, instant and
explainable, but the gap is inside the noise. Do not say "significantly
better". The 3B gives only 8 different scores to 86 stories, so many pairs tie.
Why AUC: the ranking gives an order, not a yes or no. AUC judges the order
without a threshold, and the 54-against-32 imbalance does not move it.
Slide 6's 0.76 → 0.82 is the same AUC, on the story part. It uses the labelled
candidates of 6, 9 and 13 Oct. One day's rejected and chosen stories stand in
for the editor's marks, and the scoring is on the other days. Alone: 0.759.
With 20 rejected and 10 chosen marked: 0.819 (200 random draws).

**"What limits the writing evaluation?"** (slide 9)
The protocol was written on 7 Dec, before any draft of the sample existed.
- *Closed world.* Each draft is judged only against its own numbered sources,
  the excerpts the writer was given. There is no web search. It measures
  faithfulness to the sources, not truth in the world; truth is RQ2's
  question.
- *A fact is a checkable sentence*, taken by the pipeline's own claim
  extractor, not FActScore's atomic facts. A sentence holding two facts passes
  only if one source supports all of it, so this is stricter.
- *Three sources per fact.* Each fact is checked against the 3 sources nearest
  it by embedding, not against all of them. Checking every source was ~300
  MiniCheck pairs, about 30 minutes a draft on the CPU. Support found only in a
  4th source counts as unsupported.
- *Joint support is the best single citation.* MiniCheck scores the best
  chunk, so a sentence that needs two sources at once counts as unsupported.
  This and the two points above make every figure a **lower bound**.
- *One judge, untuned.* MiniCheck-FT5 at its authors' threshold, 0.5.
  Spanish is read in English translation. Its known blind spot: a wrong figure
  built from two right ones passed at 0.956. The check of the judge (my blind
  judgement of 20 sentences) is not done yet.
- *The writer is frozen.* Each draft is scored on its first text, before
  review, rewrite or any person's edit. The prompt and settings are those of
  7 Dec. Only gpt-oss-120b counts: a draft another model would have written
  is not counted.
- *Sample.* 20 published Positive-edition articles, ordered by hash. 11
  drafts were written, because Groq's free daily cap refused 48 attempts.
  3 drafts are scored.

**"How are grammar, style and the title judged? Is that a model too?"** (slide 9; added 14 Dec)
Yes. The review uses three kinds of judge:

| Metric | How it is judged here | In the literature | What could check it without an LLM |
|---|---|---|---|
| title, subtitle | Reviewer LLM, by a rubric (clear, true to the body, 50-70 characters, no clickbait); rules cap the score for length, a missing subtitle, a citation in the title | Headline quality: clickbait detection (Potthast et al., 2016), headlines the body does not support (Chesney et al., 2017) | A clickbait classifier; MiniCheck asked whether the body supports the headline |
| grammar | Reviewer LLM | Fluency, one of SummEval's four dimensions (Fabbri et al., 2021); grammatical error correction (Bryant et al., 2023) | LanguageTool (en, es, ca): errors per 100 words |
| style | Reviewer LLM, against the house voice (sober, constructive, active voice, for 15-30) | No standard metric; style and formality classifiers (Rao and Tetreault, 2018) | A classifier trained on the site's own posts |
| seo | Reviewer LLM, plus rules | Industry guidelines, not research | The rules themselves |
| readability | A formula, no model | Flesch, 1948; Fernández Huerta, 1959 (Spanish) | It already is one |
| factConsistency, hallucinationIndex | Reviewer LLM, capped by the checks (uncited sentences, figures in no source) | FActScore, ALCE, MiniCheck | MiniCheck (already used) |
| coverageVerification | The positive-impact score, an embedding | | |

- *LLM as a judge with a rubric* is the method of G-Eval (Liu et al., 2023)
  and Prometheus (Kim et al., 2024).
- *The judge is never the writer.* LLM judges favour text written like their
  own (Panickssery et al., 2024; Zheng et al., 2023). On Groq gpt-oss-120b
  writes and qwen3.8-27b reviews; locally qwen3.5:4b writes and gemma4:e4b
  reviews.
- *Tested by planting defects* (perturbation tests of an evaluator, as in Sai
  et al., 2021). 36 short texts (en, es); each defect version targets one
  metric; the right answer is that its score goes down. gemma4:e4b: 95%
  [90, 100], +15 points [+7, +23] over the 3B. On real seeded drafts it
  missed an "it's/its" spelling error and a changed figure.
- *Not measured:* agreement with an editor on real drafts (the standard
  test: correlation with human ratings, as G-Eval reports); the hosted
  reviewer, qwen3.8-27b, on that benchmark; and the targets, which are
  reasoned, not fitted.
- *The thesis's writing evaluation (FActScore, ALCE) measures faithfulness
  only, not form.* Grammar, style and the title rest on the review alone.

**"How many tokens did the evaluation use?"** (slide 8)
The 140 AVeriTeC claims, on the same evidence (about 4.7 sources, so 4.7 calls,
a claim):

| Reader | Calls | Prompt / completion tokens | Total | Tokens per right answer | Model time | If paid |
|---|---|---|---|---|---|---|
| llama3.2:3b (laptop) | 660 | 287,323 / 22,081 | 309,404 | 7,195 | 72 min | $0 |
| gpt-oss-120b | 685 | 337,221 / 66,562 | 403,783 | 7,917 | 8 min | $0.09 |
| gpt-oss-20b | 661 | 336,697 / 62,946 | 399,643 | 7,836 | 4.6 min | $0.04 |
| qwen3.8-27b | 668 | 288,569 / 21,236 | 309,805 | **5,633** | 5.5 min | $0.32 |
| allam-2-7b | 694 | 310,763 / 26,860 | 337,623 | 8,039 | 3.4 min | no price |
| MiniCheck-FT5 | no LLM call (a local classifier) | 0 | 0 | | | $0 |

The five LLM readers used 1.76 M tokens; with the 40-claim runs, 2.24 M. Of
those tokens, 84-93% are prompt: the reader reads the evidence and writes
little. The two gpt-oss models reason, so they write three times the tokens of
qwen3.8-27b and still get fewer right. qwen gives the most right answers per
token. In money terms the cost is negligible (under $0.35 for 140 claims at
list price, `data/evaluation/prices.json`, prices as of 29 Oct). The real limit
was the free plan's token caps: the day's AVeriTeC runs used up gpt-oss-120b's
daily tokens, and that is why the writing drafts were refused. The writing
evaluation itself uses no LLM tokens: the claim extractor uses no model, and
MiniCheck is a classifier. The drafts' own tokens were not recorded.
Source: `data/evaluation/reports/averitec_dev_balanced/*/metrics.json`
(`usage`).

---

## Final: what to read before tomorrow

`papers-to-read.md`, next to this file: the papers in the deck, in the order they
appear, with what each says, the sentence that links it to this work, and the
question it may bring. Read its first part tonight; the rest is one sentence each.
