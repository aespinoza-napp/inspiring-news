# For you as a walk over the news

The rule, written first: `../rule.md`.

214 stories on the map. 45 of the editors' tags count.

## Test A: one saved post, the posts tagged alike (nDCG@10)

42 queries to choose the setting, 42 to report it. On average 9.55 relevant posts among 83.0 candidates.

Choosing (even half):

| Restart | Mean nDCG@10 |
|---|---|
| 0.15 | 0.314 |
| 0.3 | 0.300 |
| 0.5 | 0.312 |
| 0.15/divided | 0.320 |
| 0.3/divided | 0.314 |
| 0.5/divided | 0.313 |

Chosen: restart 0.15, divided.

Reporting (odd half):

| Ranking | nDCG@10 [95%] |
|---|---|
| For you until 1 Dec | 0.200 [0.138, 0.267] |
| Direct connections, one step | 0.252 [0.185, 0.323] |
| The walk | 0.336 [0.246, 0.432] |
| **The walk minus For you until 1 Dec** | 0.136 [0.019, 0.261] |
| The walk minus direct connections | 0.084 [0.001, 0.175] |

## Test B: one followed topic, its section of the site (precision@10)

23 readers, 172 posts.

| Ranking | Precision@10 [95%] |
|---|---|
| For you until 1 Dec | 0.504 [0.417, 0.591] |
| The walk | 0.435 [0.370, 0.500] |
| **The walk minus For you until 1 Dec** | -0.070 [-0.143, 0.000] |

| Topic | Group | Until 1 Dec | The walk |
|---|---|---|---|
| education | society | 0.100 | 0.200 |
| community | society | 0.300 | 0.400 |
| employment | society | 0.400 | 0.600 |
| cities | society | 0.200 | 0.400 |
| space | science | 0.900 | 0.800 |
| technology | science | 0.600 | 0.600 |
| research | science | 0.800 | 0.500 |
| biology | science | 0.600 | 0.400 |
| climate | environment | 0.700 | 0.200 |
| nature | environment | 0.600 | 0.600 |
| energy | environment | 0.500 | 0.300 |
| sustainability | environment | 0.500 | 0.300 |
| food | environment | 0.900 | 0.500 |
| arts | culture | 0.500 | 0.600 |
| entertainment | culture | 0.600 | 0.400 |
| heritage | culture | 0.200 | 0.200 |
| literature | culture | 0.600 | 0.400 |
| inspiration | culture | 0.200 | 0.200 |
| medicine | health | 0.400 | 0.500 |
| mental_health | health | 0.500 | 0.500 |
| nutrition | health | 0.500 | 0.600 |
| fitness | health | 0.600 | 0.500 |
| public_health | health | 0.400 | 0.300 |

## By the rule

Parts that walk: topic, entity, nearness. The rest keep their direct score.
