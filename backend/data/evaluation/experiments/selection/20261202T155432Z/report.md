# Selection: the editor against the AI

18 of 53 rounds had both an AI selection and the editor's own picks.
The editor's picks are the choice recorded on /discover for the comparison (`recorded`, at most five, as the AI's),
else what was sent to analysis (`sent`). **Blind**: no AI proposal was on the page when the editor chose
(or the AI scored after, `blind-ai`); **assisted**: the editor saw the AI's picks first, which inflates agreement.
Precision: of the AI's picks, how many the editor chose; recall: of the editor's, how many the AI chose. Kappa is
Cohen's over every shown candidate, chosen or not by each. Means over rounds with 95% bootstrap intervals; AUC
pooled over every scored candidate.

| Mode | Rounds | Precision | Recall | Jaccard | Kappa | AUC of AI score | scored picked / skipped |
|---|---|---|---|---|---|---|---|
| blind | 18 | 0.29 [0.17, 0.41] | 0.42 [0.24, 0.60] | 0.21 [0.11, 0.33] | 0.19 [0.04, 0.34] | 0.630 | 44 / 280 |
| assisted | 0 | – | – | – | – | – | 0 / 0 |

## Why the editor chose, and whether the AI chose the same

Each reason the editor gave a recorded pick (several per pick), with how many of those picks the AI chose too.

No recorded pick gave a reason yet.

## Per round

| Round | Mode | Editor's picks | Topics | Candidates | AI proposed | Editor | Both | Precision | Recall | Kappa |
|---|---|---|---|---|---|---|---|---|---|---|
| d8a9f5d1ab8f4064 | blind | sent |  | 20 | 1 | 3 | 0 | 0.000 | 0.000 | -0.081 |
| 76fe3c7de9ed4a06 | blind | sent | environment | 14 | 2 | 2 | 0 | 0.000 | 0.000 | -0.167 |
| 10394ad365484a6a | blind | sent | science | 22 | 2 | 3 | 1 | 0.500 | 0.333 | 0.327 |
| 7609e4597d714dff | blind | sent | society | 16 | 2 | 3 | 0 | 0.000 | 0.000 | -0.176 |
| 9a60f27c596e4789 | blind | sent | health | 17 | 2 | 7 | 1 | 0.500 | 0.143 | 0.048 |
| 65ab0a6085f1494e | blind | sent |  | 20 | 1 | 1 | 1 | 1.000 | 1.000 | 1.000 |
| 4c680be815dd48b6 | blind | sent | environment | 17 | 2 | 4 | 1 | 0.500 | 0.250 | 0.209 |
| 8933fd189e504d7d | blind | sent | science | 20 | 2 | 4 | 0 | 0.000 | 0.000 | -0.154 |
| c7cc274436744b3b | blind | sent | society | 16 | 2 | 2 | 1 | 0.500 | 0.500 | 0.429 |
| c084ef3c22bc4118 | blind | sent |  | 20 | 3 | 4 | 1 | 0.333 | 0.250 | 0.138 |
| ea1cdd39ee594a38 | blind | sent |  | 20 | 5 | 2 | 1 | 0.200 | 0.500 | 0.167 |
| 17d915ffbad54fc3 | blind | sent |  | 20 | 5 | 1 | 1 | 0.200 | 1.000 | 0.273 |
| d59802050c2a4180 | blind | sent |  | 20 | 5 | 1 | 0 | 0.000 | 0.000 | -0.091 |
| a49864dd2c754f40 | blind | sent |  | 20 | 5 | 2 | 1 | 0.200 | 0.500 | 0.167 |
| ff68c10ec23d4db1 | blind | sent | health | 17 | 2 | 1 | 1 | 0.500 | 1.000 | 0.638 |
| 4a5e1dbaa4e64e8f | blind | sent | society | 16 | 2 | 1 | 1 | 0.500 | 1.000 | 0.636 |
| ccc73211e34f4f5d | blind | sent |  | 20 | 5 | 1 | 1 | 0.200 | 1.000 | 0.273 |
| e873e9fd842d4957 | blind | sent | culture | 9 | 2 | 2 | 0 | 0.000 | 0.000 | -0.286 |

0 compared rounds are in result.json whole (`compared`): every candidate shown,
both sides' picks, the editor's notes, the AI's scores and reasons, and each photo's link.
