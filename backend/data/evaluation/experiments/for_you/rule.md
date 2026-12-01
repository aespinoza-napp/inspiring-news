# For you as a personalised PageRank: the rule

Written on 2026-12-01, **before any run**. Only the graph's structure had
been looked at (how many stories, names and topics there are, and how many
stories share each), never how either ranking does on the tags.

## Why

The author asked for it: "for recommendations of the for you use like a
page-rank algorithm based on news", in the app, "the real important part".

What For you did until now scores only direct matches: the story's own
confidence in a followed topic, a followed name it mentions, its meaning
against the saved stories, and its age. Two limits, both seen on the live
graph on 1 Dec:

- A story one step away (it shares a name with one you saved) gets nothing
  for it.
- **Saving a story changed nothing.** "Near what you saved" compares
  embeddings, and since 23 Nov the map reads the graph, which holds none
  (`vector=None` in `article_from_graph`), so that fifth of the score was
  always 0.

## The walk

A reader moves at random over the stories. From a story they pick one of
its connections, then one of the stories that share it. With probability
`restart` they go back to a story of their own instead. A story's value is
how often the walk is on it.

- **Connections and their strength** are the map's own (`index.py`, the
  weights `/graph/related` uses): a shared claim 3, an evidence page 1.5, a
  name 2, a topic 0.3 times its confidence (full at 0.5, as For you counts
  it). Only what two stories or more share.
- **Divided among the stories that share it.** 125 of 214 stories carry
  Sustainability, so sharing it says little. A name two stories share says
  a lot.
- **Where the walk starts again**, one walk per kind: the stories on a
  followed topic (by confidence; a followed section counts half), the
  stories naming a followed name (each name the same share, split among its
  stories), the saved stories.
- A story with no connection sends the walk back to the start.
- Each walk is divided by its largest value among the stories that can be
  offered, so each part stays in [0, 1], keeps its name and weight, and the
  parts still add up to the score. Freshness stays as it was.

## Test A: does a saved story bring back related ones?

- **Labels**: the tags the newsroom's editors gave its 187 published posts
  (the 3 Nov WordPress export). Neither ranking reads them. Our classifier
  gave 21 stories no topic, and the map places those by a topic worked out
  from the same tags (confidence 0). **Those topics are removed here.**
- **A tag counts** when 2 to 15 published posts carry it, leaving out the
  site's housekeeping: "Lo más leído", "Noticias destacadas", "Noticias",
  "Buenas noticias".
- **Queries**: each post with such a tag, as the only story saved.
  **Candidates**: the other posts with such a tag. **Relevant**: a candidate
  sharing one with the query.
- **Measure**: nDCG@10, each relevant post worth the same.
- **Order**: by score alone, without For you's variety rules, the same way
  for every ranking. Ties by the newest, then the id, as For you does.

Two halves, by whether the last hex digit of the query's id is even or odd.

1. **Choose on the even half**: `restart` of 0.15, 0.3 or 0.5, with or
   without dividing by the same walk started anywhere (which takes away what
   a story owes to being well connected to everything). Six settings, the
   best mean nDCG@10. Within 0.005 of the best: without the division first,
   then the smaller `restart`.
2. **Report on the odd half**, with that one setting, against:
   - **today's For you** (the code as it was on 1 Dec), and
   - **direct connections**: the map's own "related stories" score
     (`MapIndex.links`), one step and no walk.

   Paired differences, 95% bootstrap intervals over queries (10,000
   resamples, seed 20261201).

## Test B: do a topic's followers keep their topic?

A guard, since test A says nothing about following. One reader for each of
the 23 topics, following only it. Candidates: the posts in one of the
site's sections SOCIEDAD, CULTURA, MEDIO AMBIENTE, CIENCIA, TECNOLOGÍA or
SALUD. Relevant: in the section of the topic's group (Science: CIENCIA or
TECNOLOGÍA). Measure: precision@10, paired over the 23 readers, with the
setting chosen in test A. The topics taken out for test A stay out here.

## What decides

- **Saved stories**: the walk is used, as asked, unless on the odd half it
  is worse than today's For you with the whole interval below 0.
- **Topics and names**: the walk is used unless test B's whole interval
  (the walk minus today's) is below 0. If it is, those two parts keep
  their direct score and only the saved part walks.
- **Against direct connections**: reported and decides nothing. If the walk
  is not better than one step, that is said wherever the result is.

## What this cannot show

- No reader was asked. An editor's tags say two posts are related, not that
  someone who saved one wants the other.
- One site's posts, 187 of the map's 214 stories. Nothing here tests other
  outlets' stories.
- Each pair is counted from both ends, so the intervals are narrower than
  they should be.
- Names are not tested on their own. They follow test B.
