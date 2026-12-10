# Project04_FINAL: Can an AI trained on bots predict a human driver?

**Question:** if a model learns how drivers turn by watching a computer driver, how well does it predict what real people do? Where does it break down, and why?

The testbed is **GTA7**, a top-down city driving game I built for this project (inspired by the original 1997 Grand Theft Auto; not affiliated with Rockstar Games or Take-Two). Every time a driver goes through an intersection, the game records the situation and which way they turned. A logistic regression model learns from a bot driver's turns and is then tested on classmates' turns.

How the question developed is in [RESEARCH_LOG.md](RESEARCH_LOG.md).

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

See `results/results.md` and `results/accuracy.png`.

So far (bots only, final game version): "always straight" 71%, shortest-route rule 93%, LR trained on bots 93% on unseen bot runs.

_Human results: to be added after classmate sessions._

## Limitations

_To fill in as results come in._ Known so far:
- The bot's "goal" is a guess about what the player intends (job target or nearest payphone). Humans may have other goals, which counts against every model.
- Only one bot style (shortest route, ignores police), so a bot-trained model cannot learn anything about how drivers react to police.
- Small human sample: a few hundred decisions from a handful of classmates.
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
| `RESEARCH_LOG.md` | Dated research trail |

## AI use and other help (Honor Code disclosure)

I used **Claude (Anthropic)** throughout this project.

**What Claude did:**
- Brainstormed project ideas with me, and suggested the three candidate research questions (see the research log).
- Wrote the code: the GTA7 game (including traffic and the HUD), the decision recorder, the Q-learning driver and its training script, the bot driver, the bot data generator, the experiment script and the tests.
- Debugged the Mac drawing bug and the bot's crashing and getting stuck.
- Drafted this README and the factual parts of the research log.
- Walked me through how each part works.

**What I did:**
- Chose the game direction and the research question.
- Made the design decisions: predict turns at intersections, use logistic regression, collect data from classmates under anonymous IDs.
- Ran the game, the bot and the experiments; collected the classmate data.
- Wrote the "My thoughts" sections of the research log, the interpretation of the results, and the presentation.

**Why:** the brief asks for a project built around a question, not a coding exercise. Using Claude for the code let me spend my time on the question, the experiment design and understanding the results. I made sure I can explain every part myself.

_Update this section as the project changes._
