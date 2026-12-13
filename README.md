# Project04_FINAL: Can an AI trained on bots predict a human driver?

**Question:** if a model learns how drivers turn by watching a computer driver, how well does it predict what real people do? Where does it break down, and why?

The testbed is **GTA7**, a top-down city driving game I built for this project (inspired by the original 1997 Grand Theft Auto; not affiliated with Rockstar Games or Take-Two). Every time a driver goes through an intersection, the game records the situation and which way they turned. A logistic regression model learns from a bot driver's turns and is then tested on classmates' turns.

How the question developed is in [How the project developed](#how-the-project-developed) below.

## How the project developed

- **Nov 30:** I asked Claude for final project ideas and wanted to build a game with an AI opponent. I started a stealth heist game with guards that chase you using A*, then scrapped it because it only used one thing from the course. I switched to GTA7, a top-down city game inspired by the original Grand Theft Auto.
- **Dec 4:** I read the project brief and realized I had a game but no research question. Claude suggested three questions that could use GTA7 as a testbed (do smarter cops catch you more, can an AI predict a real human, does predictive policing feed itself). I chose predicting human drivers, and decided to predict turns at intersections, to use logistic regression (as in my MLB project), and to collect data from classmates under anonymous IDs. Building the shortest-route bot exposed problems: it crashed into corners (40% of its time reversing) and got stuck behind parked cars, so it needed to slow before turns and plan around obstacles.
- **Dec 8:** I added traffic, chop shops and new wanted-level rules, then froze the game. Two early sessions recorded without traffic were discarded, because the driving conditions had changed.
- **Dec 10:** I recorded five classmates (P1-P5). Round 1: the bot-trained model did no better than guessing "straight", and humans followed the shortest route far less often than the bot. That led to a new question: does a bot that learns from rewards drive more like a person? I added a Q-learning driver. Its first training run learned nothing, because its route clue was measured from the wrong spot; after the fix it learned. Round 2 compared it against the original bot, and round 3 split the human turns by situation to find out why the models fail.
- **Dec 13:** Final results, README and presentation.

## How to run

```
pip install -r requirements.txt
python main.py                          # play
python main.py --player P1 --minutes 5  # play and record a data session
python generate_bot_data.py             # bot plays 8 x 10 game-minutes, writes data/bot/bot_data.csv
python train_rl.py                      # trains the Q-learning driver (~4 min), writes q_table.pkl
python generate_bot_data.py --driver rl # Q-learning bot plays, writes data/rlbot/rl_data.csv
python experiment.py                    # trains and evaluates, writes results/
python -m pytest tests                  # tests
```

Uses `pygame-ce`, the community edition of pygame, because standard pygame has no Python 3.14 build. The code still uses `import pygame`.

**Controls:** W/S drive and brake, A/D steer, Space handbrake, E steal a parked car (or sell at a chop shop), R restart, Esc quit. Drive into a ringing payphone to take a job.

You start in a worthless **beater**, and get one again after being busted.

**Jobs:** rush $500, delivery $1,000, getaway $3,000. Picking up the crew on a getaway puts you at 3 stars.

**Stealing cars** gets you 1 star (every theft is reported), or 2 stars if a cop sees it. Switch cars while no cop can see you and they lose you, down to 1 star for the new theft. **Chop shops** (green `$` on the minimap) buy stolen cars: sports $1,000, van $450, taxi $350, sedan $250. After a sale you get a worthless beater. Shops won't buy while you're wanted.

**Privacy:** record sessions under anonymous IDs (P1, P2, ...), never real names. The repo is public.

## Method

**One data point = one turn at an intersection.** When a car enters an intersection, the recorder (`decisions.py`) saves what the driver could know at that moment. When it leaves, it saves which way the car went, relative to the car (straight, right, left, back). Humans and bots go through the **same recorder**, so their data is directly comparable.

Features recorded at each decision:

| Feature | Meaning |
|---|---|
| `path_straight/right/back/left` | which way the shortest A* route to the goal turns here |
| `open_straight/right/left` | which exits exist (some roads are closed) |
| `goal_ahead`, `goal_right`, `goal_dist` | direction and distance to the goal, relative to the car |
| `cops_straight/right/back/left` | police cars within 12 tiles in each direction |
| `wanted`, `speed`, `on_job` | wanted level, speed, whether the driver is on a job |

The goal is the current job target, or the nearest payphone when there is no job.

**Bot driver** (`bot_driver.py`): always drives the shortest A* route to its goal and ignores the police. It never steals cars, so it always drives the starting beater, while humans can switch to faster cars. This is a deliberate "textbook driver". It steers around parked cars and traffic by changing lanes, as any driver must. If it wedges itself somewhere it cannot back out of (about once a minute), it is put back on the nearest road and the turn in progress is discarded. Those "rescues" are counted in `generate_bot_data.py`'s output.

**Traffic** (`traffic.py`): 16 civilian cars drive in the right-hand lane, pick random turns at intersections, and stop for cars ahead. Traffic was added on Dec 8. Every dataset used in the final results was recorded with traffic on.

**Q-learning driver** (`rl_driver.py`, `train_rl.py`): a second bot that *learns* which way to turn, with tabular Q-learning (the method from Project 3). It was added after the first results showed humans follow the shortest route only 47% of the time, versus 94% for the shortest-route bot. The question: does a bot that learns from rewards drive more like a person?
- *State* at each intersection: which way the shortest route turns, which exits are open, where the nearest police are, and whether it is wanted.
- *Actions:* straight, right or left (a U-turn only at a dead end).
- *Rewards:* +1 per road tile closer to its goal, +5/+10/+30 for finishing a job (scaled from the pay), -0.05 per second, -0.5 per second per wanted star, -100 for getting busted.
- Trained for 40 episodes of 5 game-minutes, exploration falling from 0.3 to 0.05, alpha 0.3 (the best value from Project 3), gamma 0.9. Learning curve: `results/rl_training.png`.
- Between intersections it drives exactly like the shortest-route bot; only the turn choice is learned. It decides about 3 tiles before each intersection so it can slow down for the turn, and it makes the turn it chose about 93% of the time.
- What it learned: it gets busted about 2.5x less often than the shortest-route bot, but finishes fewer jobs. When wanted, it usually leaves the shortest route.

**Model** (`experiment.py`): multinomial logistic regression on standardized features (scikit-learn). Turns that are impossible at an intersection are given probability 0.

**Comparisons:**
- *Always straight*: baseline, since most turns are straight
- *Shortest route rule*: predict the A* route's turn
- *LR trained on bots*: trained on 6 bot runs; tested on 2 unseen bot runs and on every human
- *LR trained on RL bot*: the same, using the Q-learning bot's runs
- *LR trained on other humans*: leave-one-player-out (train on everyone except one player, test on that player)

**Scoring:** accuracy with 95% Wilson confidence intervals, plus log loss (lower is better; random guessing among 4 turns = 1.39).

**Is a difference real?** Two models are compared on the *same* human turns with an exact McNemar test. Only turns where one model was right and the other wrong count. If the models were equally good, each such turn would be a coin flip, so the p-value is the chance of a split at least that lopsided by luck alone.

**By situation:** human turns are also scored separately on a job (destination known) versus not on a job (destination guessed: the nearest payphone), and wanted versus not wanted. This tests whether the models fail because they cannot know where a person is going.

## Results

Full tables: `results/results.md`. Chart: `results/accuracy.png`.

Accuracy on 400 human turns (5 players), with 95% confidence intervals:

| Model | Accuracy | Log loss |
|---|---|---|
| Always straight (baseline) | 64% (59-69%) | - |
| LR trained on shortest-route bot | 63% (58-68%) | 1.27 |
| LR trained on Q-learning bot | 68% (63-72%) | 1.60 |
| LR trained on other humans (leave-one-out) | 67% (63-72%) | 0.81 |

- The model trained on the shortest-route bot scores 93% on unseen bot runs but 63% on humans: no better than always guessing "straight".
- Humans follow the shortest route on 47% of turns; the shortest-route bot on 94% and the Q-learning bot on 61%.
- The Q-learning-bot model is the most accurate on humans, but the paired test against the shortest-route model gives p = 0.08: suggestive, not proven. No model beats "always straight" significantly (all p >= 0.12).
- It is also the most confidently wrong (worst log loss), likely because it leans on speed, a clue that is sharper in bot data than in human data.
- By situation: humans follow the shortest route 55% of the time on a job (destination known) but 38% with no job (destination guessed), and 41% when chased versus 52% when not. Off a job, the shortest-route model drops to 48%, below "always straight" (55%).

**Conclusion:** a model trained on a rule-following bot cannot predict these drivers. A bot that learns from rewards does somewhat better, but not provably. Two causes: the model often does not know where people are going, and even when it does, people take the shortest route only about half the time.

## Limitations

- Small sample: 5 players, 400 turns, one session each. The 68% vs 63% difference is not statistically significant (p = 0.08).
- P1 and P2 had played the game before their recorded sessions.
- The bot's "goal" is a guess about what the player intends (job target or nearest payphone). Humans may have other goals, which counts against every model.
- Only one bot style (shortest route, ignores police), so a bot-trained model cannot learn anything about how drivers react to police.
- The bot always drives the slow beater; humans often steal faster cars. Speed is one of the model's inputs, so this is a difference between the two datasets.
- The Q-learning driver's behavior depends on the rewards I chose. Different rewards (for example a bigger penalty for being wanted) would make it drive differently.
- The Q-learning driver cannot make U-turns except at dead ends; humans made U-turns on 6% of turns.
- The bot is occasionally "rescued" from tight spots; a human would wiggle out instead. The turn in progress is discarded, so it never enters the data.

## Files

| File | What it does |
|---|---|
| `main.py` | Game loop and recording mode (`--player`, `--minutes`) |
| `hud.py` | On-screen display: speedometer, cash, wanted level, job bar, messages |
| `traffic.py` | Civilian traffic |
| `decisions.py` | Records each intersection decision and its features |
| `bot_driver.py` | Shortest-route bot that plays by itself |
| `generate_bot_data.py` | Runs a bot without a window and saves its decisions (`--driver rl` for the Q-learning bot) |
| `rl_driver.py` | Q-learning driver: chooses turns, learns from rewards |
| `train_rl.py` | Trains the Q-learning driver, saves `q_table.pkl` and the learning curve |
| `experiment.py` | Training, evaluation, results table and chart |
| `city.py`, `car.py`, `police.py`, `missions.py`, `pathfinding.py`, `graphics.py`, `settings.py` | The game |
| `tests/` | Tests for the city, A*, the turn labels, car-switch escapes and chop shops |
| `data/bot/`, `data/rlbot/`, `data/human/` | Recorded decisions |
| `q_table.pkl` | The trained Q-learning driver |

## AI use and other help (Honor Code disclosure)

I used **Claude (Anthropic)** throughout this project.

**What Claude did:**
- Brainstormed project ideas with me, and suggested the three candidate research questions (see "How the project developed").
- Wrote the code: the GTA7 game (including traffic and the HUD), the decision recorder, the Q-learning driver and its training script, the bot driver, the bot data generator, the experiment script and the tests.
- Debugged the Mac drawing bug and the bot's crashing and getting stuck.
- Drafted this README, including the results summary, and the presentation slides.
- Walked me through how each part works and what the results mean.

**What I did:**
- Chose the game direction and the research question.
- Made the design decisions: predict turns at intersections, use logistic regression, collect data from classmates under anonymous IDs, freeze the game before collecting final data.
- Decided what to test after each round: adding the Q-learning driver after round 1, and splitting the results by situation after round 2.
- Ran the game, the bots and the experiments; collected the classmate data.
- Checked the results and will present and defend the project.

**Why:** the brief asks for a project built around a question, not a coding exercise. Using Claude for the code let me spend my time on the question, the experiment design and understanding the results. I made sure I can explain every part myself.