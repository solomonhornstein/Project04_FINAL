# Results (2026-12-04)

Bot data: 1588 decisions from 8 runs. Human data: 0 player(s), 0 session file(s).

## Accuracy: how often the predicted turn was the real turn
Brackets = 95% confidence interval. Log loss in the second table (lower = better).

| Tested on | n | Always straight | Shortest route rule | LR trained on bots | LR trained on other humans |
|---|---|---|---|---|---|
| Bots (held-out runs) | 379 | 76% (72%-80%) | 94% (91%-96%) | 96% (94%-98%) | - |

| Tested on | LR trained on bots | LR trained on other humans |
|---|---|---|
| Bots (held-out runs) | 0.112 | - |

## The drivers

| Driver | Decisions | Follows shortest route | Goes straight with a cop ahead | (n) | Goes straight, no cop ahead | Turn mix |
|---|---|---|---|---|---|---|
| Bots | 1588 | 94% | 81% | 137 | 74% | straight 75%, right 11%, back 0%, left 14% |

## Strongest clues each model learned (|weight|, standardized features)

- Trained on bots: goal_right (1.60), open_left (1.27), speed (1.08), open_right (1.02), goal_ahead (1.01), open_straight (0.99)
