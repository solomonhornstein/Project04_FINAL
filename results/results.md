# Results (2026-12-10)

Bot data: 1544 decisions from 8 runs. Human data: 5 player(s), 5 session file(s).

## Accuracy: how often the predicted turn was the real turn
Brackets = 95% confidence interval. Log loss in the second table (lower = better).

| Tested on | n | Always straight | Shortest route rule | LR trained on bots | LR trained on other humans |
|---|---|---|---|---|---|
| Bots (held-out runs) | 377 | 71% (66%-75%) | 93% (89%-95%) | 93% (89%-95%) | - |
| Human P1 | 89 | 60% (49%-69%) | 53% (43%-63%) | 65% (55%-74%) | 67% (57%-76%) |
| Human P2 | 57 | 60% (47%-71%) | 53% (40%-65%) | 63% (50%-74%) | 63% (50%-74%) |
| Human P3 | 111 | 71% (62%-79%) | 45% (36%-54%) | 73% (64%-80%) | 79% (71%-86%) |
| Human P4 | 42 | 64% (49%-77%) | 21% (12%-36%) | 29% (17%-44%) | 45% (31%-60%) |
| Human P5 | 101 | 62% (53%-71%) | 52% (43%-62%) | 65% (56%-74%) | 65% (56%-74%) |
| All humans | 400 | 64% (59%-69%) | 47% (42%-52%) | 63% (58%-68%) | 67% (63%-72%) |

| Tested on | LR trained on bots | LR trained on other humans |
|---|---|---|
| Bots (held-out runs) | 0.313 | - |
| Human P1 | 1.233 | 0.736 |
| Human P2 | 1.366 | 0.919 |
| Human P3 | 0.742 | 0.532 |
| Human P4 | 2.290 | 1.265 |
| Human P5 | 1.391 | 0.912 |
| All humans | 1.267 | 0.805 |

## The drivers

| Driver | Decisions | Follows shortest route | Goes straight with a cop ahead | (n) | Goes straight, no cop ahead | Turn mix |
|---|---|---|---|---|---|---|
| Bots | 1544 | 94% | 69% | 134 | 71% | straight 71%, right 15%, back 1%, left 13% |
| Humans | 400 | 47% | 66% | 35 | 64% | straight 64%, right 12%, back 6%, left 18% |

## Strongest clues each model learned (|weight|, standardized features)

- Trained on bots: open_right (1.58), open_left (1.07), path_right (0.96), open_straight (0.74), goal_right (0.69), path_left (0.64)
- Trained on humans: open_left (1.33), open_straight (1.31), on_job (0.96), open_right (0.95), speed (0.92), wanted (0.51)
