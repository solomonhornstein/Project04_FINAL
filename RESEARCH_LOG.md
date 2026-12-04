# Research log

Dated record of how this project and its question developed. Entries marked
**My thoughts** are mine; the rest records what happened, including what I
asked Claude and what it suggested.

---

## 2026-11-30: from "a game" to GTA7

- Asked Claude for final project ideas, without reusing earlier project topics. Constraints I gave: Python, two weeks.
- Narrowed it down myself: I wanted a game, then a game with an AI opponent, then "something fun" (no board games).
- First pick: a stealth heist game ("GTA 7"), with guards that use vision cones and A* to chase the player. Claude built a first version (level loading, movement, visuals).
- Had Claude read my earlier project chats: Project 1 (A* pathfinding), Project 2 (MLB playoff model with logistic regression), Project 3 (Flappy Bird with Q-learning). Its point: the final project should connect to all three, and the stealth game only used A*.
- Scrapped the stealth game. Went through about 30 more ideas from Claude (bomb arena, submarine hunt, a pet you train with rewards, and others). None stuck.
- Asked what the first Grand Theft Auto (1997) was like: a top-down city, payphone jobs, a wanted level. Asked Claude to make a version of it. Result: GTA7, a city crime game with A* police.
- Hit the same Mac drawing bug as in Project 3 (transparent surfaces drew wrong and the screen smeared). Fixed by drawing without transparency.

**My thoughts:** _(why a game? why this one? what did you expect to learn?)_

---

## 2026-12-04: reading the rubric changed the project

- Read the Project 04 brief. It grades a research question driven by curiosity and how that question develops, not a finished product. It warns specifically against asking an AI to design the project.
- Realized GTA7 was a game with no question. Decided to keep it as a **testbed** for a question instead.
- Claude suggested three questions: (1) do smarter cops catch you more, (2) can an AI predict a real human, (3) does predictive policing feed itself.
- **Chose (2): can a model trained on computer drivers predict which way a real human turns?**
- My design decisions:
  - **What to predict:** the turn at each intersection (straight, right, left, U-turn). Each prediction is simply right or wrong, which makes it easy to score.
  - **Model:** logistic regression, because I used it in Project 2 and can explain it.
  - **Human data:** classmates playing about 5 minutes each, under anonymous IDs (P1, P2, ...) because the repo is public.
- Claude built the recorder, the bot driver and the experiment script. The bot always drives the shortest A* route and ignores the police. That is deliberate: it is the "textbook" driver.

### Surprises while building the bot
- The first bot crashed into corners and spent **40% of its time reversing**. It went full speed until the turn was right on top of it. Fixed by slowing down before visible turns and aiming at a point ahead on the route ("pure pursuit").
- Next it got stuck behind **parked cars** (55 times in 3 minutes), because its shortest route ran right through them. A human would just change lanes. Fixed by having A* plan around parked cars.
  - Thought: the "textbook" driver already needed human-like fixes just to function.
- Final bot: follows the shortest route on 94% of turns. 1,588 decisions over 8 runs of 10 game-minutes each.

### First result (bots only)
- "Always go straight" is already right **76%** of the time, because most intersections are crossed straight. Any model has to beat that to mean anything.
- Logistic regression trained on 6 bot runs predicts the 2 unseen runs at **96%** (the shortest-route rule alone gets 94%).

**My thoughts / hypothesis before collecting human data:** _(how accurate do you expect the bot-trained model to be on humans: closer to 96% or to 76%? when do you think humans leave the shortest route? what would surprise you?)_

---

## Next
- [ ] Collect classmate sessions: `python main.py --player P1 --minutes 5`
- [ ] Run `python experiment.py` and record what happened here, including anything unexpected
- [ ] Look at where the model is wrong on humans (cops ahead? no job? specific intersections?)
- [ ] Decide on a next iteration based on what the data shows
