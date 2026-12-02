# Admission thresholds, replayed

Labels: 17 positive-edition rounds with the editor's choice (0 recorded on /discover, 17 by what was sent to analysis), 19 candidates marked not for us; 11 Devastating-edition rounds and 24 rounds with no choice left out of 52 read.

269 articles enriched (12 failed); 269 labelled by an editor's choice, 39 of them chosen. 31 had no topic at today's classifier floor (0.35), so today's topic filter rejects them whatever its minimum.
Defaults: topic minimum 0.35, impact minimum 0.3.
AUC, chosen against not chosen (0.5 is a coin): the positive-impact score 0.640 [0.554, 0.725], the best topic's confidence 0.648 [0.551, 0.738].
Duplicate detection is not replayed.

| Topic min | Impact min | Admitted | Rate | Precision vs editor | Recall vs editor | Picks lost | Not chosen admitted |
|---|---|---|---|---|---|---|---|
| 0.300 | 0.100 | 246 | 0.914 | 0.154 | 0.974 | 1 | 0.904 |
| 0.300 | 0.200 | 230 | 0.855 | 0.165 | 0.974 | 1 | 0.835 |
| 0.300 | 0.250 | 214 | 0.795 | 0.178 | 0.974 | 1 | 0.765 |
| 0.300 | 0.300 | 195 | 0.725 | 0.190 | 0.949 | 2 | 0.687 |
| 0.350 | 0.100 | 225 | 0.836 | 0.160 | 0.923 | 3 | 0.822 |
| 0.350 | 0.200 | 214 | 0.795 | 0.168 | 0.923 | 3 | 0.774 |
| 0.350 | 0.250 | 199 | 0.740 | 0.181 | 0.923 | 3 | 0.709 |
| 0.350 | 0.300 | 184 | 0.684 | 0.190 | 0.897 | 4 | 0.648 |
| 0.400 | 0.100 | 163 | 0.606 | 0.184 | 0.769 | 9 | 0.578 |
| 0.400 | 0.200 | 158 | 0.587 | 0.190 | 0.769 | 9 | 0.556 |
| 0.400 | 0.250 | 151 | 0.561 | 0.199 | 0.769 | 9 | 0.526 |
| 0.400 | 0.300 | 141 | 0.524 | 0.206 | 0.744 | 10 | 0.487 |
| 0.450 | 0.100 | 85 | 0.316 | 0.235 | 0.513 | 19 | 0.283 |
| 0.450 | 0.200 | 83 | 0.309 | 0.241 | 0.513 | 19 | 0.274 |
| 0.450 | 0.250 | 80 | 0.297 | 0.250 | 0.513 | 19 | 0.261 |
| 0.450 | 0.300 | 75 | 0.279 | 0.267 | 0.513 | 19 | 0.239 |

**Starting point for the tuning: topic minimum 0.3, impact minimum 0.25** (recall 0.974, 0.7652 of the not chosen admitted).

The rule, written before the run: of the cells keeping at least 95% of the picks, the one admitting the smallest share of the not chosen, ties to the nearest of today's defaults; from 100 labelled candidates and 20 picks.

## The impact score's gap

Not chosen, and rated most positive:

| Impact score | Title |
|---|---|
| 0.814 | Stroke recovery tracked with wearable device. An NIH-funded study found that wrist sensors could track improvements in arm use after stroke, potentially making rehabilitation assessments more sensitive to everyday movement. |
| 0.806 | https://www.elmundo.es/espana/2026/12/02/6b0fc2d3d458235619ec580f-directo.html |
| 0.804 | A Canadian ranch family's two-decade effort to protect native prairie now covers more than 55,000 acres; auditors have verified its first grassland carbon-credit issuance under a national protocol. |
| 0.795 | Suriname’s Saamaka tribe are using modern technology to map and document their ancestral lands in effort to protect the Amazon rainforest and strengthen their case for government recognition |
| 0.793 | Gene therapy can partly restore sight in blind people, researchers reveal |

Chosen, and rated least positive:

| Impact score | Title |
|---|---|
| 0.063 | Before Natalie Imbruglia sang ‘Torn,’ its songwriter recorded a version with a very different bite |
| 0.251 | Korea Girl was a forgotten ’90s band until Gen Zers found their song and played it 92 million times |
| 0.306 | Mom started baking Girl Scouts cookies her allergic daughter could eat. Now she’s raised $30 million. |
| 0.312 | ‘One in a Million’ Yellow Fish with Mutated Pigmentation Caught by Scientists |
| 0.321 | Life-saving cancer drug pumped out by a plant |
