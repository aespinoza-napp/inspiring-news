# Admission thresholds, replayed

Labels: 12 positive-edition rounds with the editor's choice (0 recorded on /discover, 12 by what was sent to analysis), 5 candidates marked not for us; 11 Devastating-edition rounds and 17 rounds with no choice left out of 40 read.

190 articles enriched (8 failed); 190 labelled by an editor's choice, 24 of them chosen. 21 had no topic at today's classifier floor (0.35), so today's topic filter rejects them whatever its minimum.
Defaults: topic minimum 0.35, impact minimum 0.3.
AUC, chosen against not chosen (0.5 is a coin): the positive-impact score 0.661 [0.551, 0.769], the best topic's confidence 0.671 [0.541, 0.792].
Duplicate detection is not replayed.

| Topic min | Impact min | Admitted | Rate | Precision vs editor | Recall vs editor | Picks lost | Not chosen admitted |
|---|---|---|---|---|---|---|---|
| 0.300 | 0.100 | 177 | 0.932 | 0.130 | 0.958 | 1 | 0.928 |
| 0.300 | 0.200 | 165 | 0.868 | 0.139 | 0.958 | 1 | 0.855 |
| 0.300 | 0.250 | 153 | 0.805 | 0.150 | 0.958 | 1 | 0.783 |
| 0.300 | 0.300 | 140 | 0.737 | 0.157 | 0.917 | 2 | 0.711 |
| 0.350 | 0.100 | 161 | 0.847 | 0.137 | 0.917 | 2 | 0.837 |
| 0.350 | 0.200 | 153 | 0.805 | 0.144 | 0.917 | 2 | 0.789 |
| 0.350 | 0.250 | 142 | 0.747 | 0.155 | 0.917 | 2 | 0.723 |
| 0.350 | 0.300 | 132 | 0.695 | 0.159 | 0.875 | 3 | 0.669 |
| 0.400 | 0.100 | 115 | 0.605 | 0.165 | 0.792 | 5 | 0.578 |
| 0.400 | 0.200 | 112 | 0.590 | 0.170 | 0.792 | 5 | 0.560 |
| 0.400 | 0.250 | 109 | 0.574 | 0.174 | 0.792 | 5 | 0.542 |
| 0.400 | 0.300 | 103 | 0.542 | 0.175 | 0.750 | 6 | 0.512 |
| 0.450 | 0.100 | 62 | 0.326 | 0.226 | 0.583 | 10 | 0.289 |
| 0.450 | 0.200 | 60 | 0.316 | 0.233 | 0.583 | 10 | 0.277 |
| 0.450 | 0.250 | 59 | 0.310 | 0.237 | 0.583 | 10 | 0.271 |
| 0.450 | 0.300 | 57 | 0.300 | 0.246 | 0.583 | 10 | 0.259 |

**Starting point for the tuning: topic minimum 0.3, impact minimum 0.25** (recall 0.958, 0.7831 of the not chosen admitted).

The rule, written before the run: of the cells keeping at least 95% of the picks, the one admitting the smallest share of the not chosen, ties to the nearest of today's defaults; from 100 labelled candidates and 20 picks.

## The impact score's gap

Not chosen, and rated most positive:

| Impact score | Title |
|---|---|
| 0.814 | Stroke recovery tracked with wearable device. An NIH-funded study found that wrist sensors could track improvements in arm use after stroke, potentially making rehabilitation assessments more sensitive to everyday movement. |
| 0.804 | A Canadian ranch family's two-decade effort to protect native prairie now covers more than 55,000 acres; auditors have verified its first grassland carbon-credit issuance under a national protocol. |
| 0.795 | Suriname’s Saamaka tribe are using modern technology to map and document their ancestral lands in effort to protect the Amazon rainforest and strengthen their case for government recognition |
| 0.793 | Gene therapy can partly restore sight in blind people, researchers reveal |
| 0.791 | Pemba's new marine protected areas show the power of collaboration to meet 30x30 goal |

Chosen, and rated least positive:

| Impact score | Title |
|---|---|
| 0.063 | Before Natalie Imbruglia sang ‘Torn,’ its songwriter recorded a version with a very different bite |
| 0.251 | Korea Girl was a forgotten ’90s band until Gen Zers found their song and played it 92 million times |
| 0.369 | Neuroscience expert explains 5 ways to become ‘unrecognizable’ 6 months from now |
| 0.378 | 1,000 Swiss volunteers buried their underwear for science. It just won an Ig Nobel Prize. |
| 0.412 | Ella Fitzgerald forgot the words to ‘Mack the Knife.’ Her improvised version earned a Grammy. |
