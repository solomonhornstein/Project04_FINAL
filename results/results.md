# Results (2026-12-10)

Bot data: 1544 decisions from 8 runs. Human data: 5 player(s), 5 session file(s).

## Accuracy: how often the predicted turn was the real turn
Brackets = 95% confidence interval. Log loss in the second table (lower = better).

| Tested on | n | Always straight | Shortest route rule | LR trained on bots | LR trained on RL bot | LR trained on other humans |
|---|---|---|---|---|---|---|
| Bots (held-out runs) | 377 | 71% (66%-75%) | 93% (89%-95%) | 93% (89%-95%) | 86% (82%-89%) | - |
| RL bot (held-out runs) | 420 | 51% (47%-56%) | 58% (54%-63%) | 65% (60%-69%) | 91% (88%-93%) | - |
| Human P1 | 89 | 60% (49%-69%) | 53% (43%-63%) | 65% (55%-74%) | 66% (56%-75%) | 67% (57%-76%) |
| Human P2 | 57 | 60% (47%-71%) | 53% (40%-65%) | 63% (50%-74%) | 54% (42%-67%) | 63% (50%-74%) |
| Human P3 | 111 | 71% (62%-79%) | 45% (36%-54%) | 73% (64%-80%) | 86% (78%-91%) | 79% (71%-86%) |
| Human P4 | 42 | 64% (49%-77%) | 21% (12%-36%) | 29% (17%-44%) | 50% (36%-64%) | 45% (31%-60%) |
| Human P5 | 101 | 62% (53%-71%) | 52% (43%-62%) | 65% (56%-74%) | 63% (54%-72%) | 65% (56%-74%) |
| All humans | 400 | 64% (59%-69%) | 47% (42%-52%) | 63% (58%-68%) | 68% (63%-72%) | 67% (63%-72%) |

| Tested on | LR trained on bots | LR trained on RL bot | LR trained on other humans |
|---|---|---|---|
| Bots (held-out runs) | 0.313 | 0.414 | - |
| RL bot (held-out runs) | 0.945 | 0.328 | - |
| Human P1 | 1.233 | 1.529 | 0.736 |
| Human P2 | 1.366 | 2.217 | 0.919 |
| Human P3 | 0.742 | 0.686 | 0.532 |
| Human P4 | 2.290 | 2.447 | 1.265 |
| Human P5 | 1.391 | 1.951 | 0.912 |
| All humans | 1.267 | 1.596 | 0.805 |

## Is the difference real? Paired test on the same human turns (McNemar)
Only turns where one model was right and the other wrong count. p < 0.05: unlikely to be luck.

| A | B | A accuracy | B accuracy | A right, B wrong | B right, A wrong | p-value | Verdict |
|---|---|---|---|---|---|---|---|
| LR trained on RL bot | LR trained on bots | 68% | 63% | 51 | 34 | 0.082 | could be luck |
| LR trained on RL bot | Always straight | 68% | 64% | 42 | 28 | 0.120 | could be luck |
| LR trained on bots | Always straight | 63% | 64% | 60 | 63 | 0.857 | could be luck |
| LR trained on other humans | LR trained on RL bot | 67% | 68% | 30 | 31 | 1.000 | could be luck |
| LR trained on other humans | Always straight | 67% | 64% | 39 | 26 | 0.136 | could be luck |

## Human turns by situation

| Situation | n | Follows shortest route | Always straight | Shortest route rule | LR trained on bots | LR trained on RL bot | LR trained on other humans |
|---|---|---|---|---|---|---|---|
| On a job (destination known) | 219 | 55% | 72% (65%-77%) | 55% (49%-62%) | 76% (70%-81%) | 77% (71%-82%) | 78% (72%-83%) |
| No job (destination guessed) | 181 | 38% | 55% (47%-62%) | 38% (31%-45%) | 48% (40%-55%) | 56% (49%-63%) | 55% (47%-62%) |
| Not wanted | 212 | 52% | 64% (57%-70%) | 52% (46%-59%) | 60% (53%-66%) | 65% (58%-71%) | 62% (56%-69%) |
| Wanted (being chased) | 188 | 41% | 64% (57%-71%) | 41% (35%-49%) | 67% (60%-73%) | 71% (64%-77%) | 73% (66%-79%) |

## The drivers

| Driver | Decisions | Follows shortest route | Goes straight with a cop ahead | (n) | Goes straight, no cop ahead | Turn mix |
|---|---|---|---|---|---|---|
| Bots | 1544 | 94% | 69% | 134 | 71% | straight 71%, right 15%, back 1%, left 13% |
| RL bot | 1737 | 61% | 45% | 102 | 55% | straight 55%, right 18%, back 0%, left 27% |
| Humans | 400 | 47% | 66% | 35 | 64% | straight 64%, right 12%, back 6%, left 18% |

## Strongest clues each model learned (|weight|, standardized features)

- Trained on bots: open_right (1.58), open_left (1.07), path_right (0.96), open_straight (0.74), goal_right (0.69), path_left (0.64)
- Trained on RL bot: speed (1.75), open_left (1.64), open_right (1.49), open_straight (1.09), goal_ahead (0.84), path_right (0.59)
- Trained on humans: open_left (1.33), open_straight (1.31), on_job (0.96), open_right (0.95), speed (0.92), wanted (0.51)
