"""A driver that LEARNS which way to turn, with tabular Q-learning
(the same method as Project 3's Flappy Bird agent).

The shortest-route bot always turns toward its goal. This driver instead
chooses a turn at every intersection and learns from rewards:
  + getting closer to its goal       (+1 per road tile of progress)
  + finishing a job                  (+5 / +10 / +30, scaled from the job's pay)
  - every second that passes         (-0.05)
  - every second while wanted        (-0.5 per star)
  - getting busted                   (-100)

Between intersections it drives exactly like the shortest-route bot (same
steering, same lane changes around traffic). Only the turn choice is learned.

STATE (what it sees at an intersection), built from the same recorded
features the prediction model uses:
  - which way the shortest route to the goal turns (4 options)
  - which exits are open: straight, right, left (2 x 2 x 2)
  - where the nearest police are: none / straight / right / back / left (5)
  - wanted or not (2)
ACTIONS: straight, right, left. A U-turn only at a dead end, the same rule
as traffic: at speed, a car in this game cannot turn around inside an
intersection, so a chosen U-turn would never actually happen.

The decision is made about 3 tiles BEFORE the intersection, so the planned
route already contains the turn and the car slows down for it.
"""

import random

from bot_driver import BotDriver
from decisions import (DecisionRecorder, DIR_VECTORS, TURNS, EAST, SOUTH, WEST, NORTH,
                       intersection_of, intersection_center, open_exits, relative_turn,
                       snap_direction)
from pathfinding import astar
from settings import WATER, BLOCK

REWARD_PER_TILE = 1.0
TIME_PENALTY = 0.05        # per second
WANTED_PENALTY = 0.5       # per second, per star
BUST_PENALTY = -100.0
JOB_REWARD_SCALE = 1 / 100  # a $1,000 job is worth +10


class RLDriver(BotDriver):
    corner_speed = 115          # a little slower than the bot: its turns are decided later

    def __init__(self, q=None, epsilon=0.1, alpha=0.3, gamma=0.9, learn=True, seed=0):
        super().__init__()
        self.q = q if q is not None else {}       # state -> [Q(straight), Q(right), Q(back), Q(left)]
        self.epsilon = epsilon                    # chance of trying a random turn
        self.alpha = alpha                        # learning rate (0.3 won in Project 3)
        self.gamma = gamma                        # how much future reward counts
        self.learn = learn
        self.rng = random.Random(seed)
        self._feat = DecisionRecorder()           # reuse the recorder's feature code
        self.reset_episode()

    def reset_episode(self):
        self.decided_for = None                   # intersection we've already chosen a turn for
        self.segment_goal = None                  # end of the road we chose to drive down
        self.segment_cells = set()
        self.pending = None                       # (state, action, goal, distance, jobs, cash)
        self.step_reward = 0.0
        self.total_reward = 0.0
        self.decisions = 0

    # ------------------------------------------------------------ state

    def route_turn(self, game, ij, heading, goal):
        """Which way the shortest route turns at intersection ij, measured from
        INSIDE the intersection (we decide a few tiles before reaching it)."""
        city = game.city
        center = intersection_center(ij)
        i, j = ij
        x0, y0 = WATER + i * BLOCK, WATER + j * BLOCK
        inside = [(x0, y0), (x0 + 1, y0), (x0, y0 + 1), (x0 + 1, y0 + 1)]
        start = min(inside, key=lambda c: city.center(c).distance_to(game.player.pos))
        route = astar(start, city.nearest_road(goal), city.road_neighbors)
        for cell in route:
            if intersection_of(cell) != ij:
                return relative_turn(heading, snap_direction(city.center(cell) - center))
        return 0                                   # goal is in this intersection

    def encode(self, game, ij, heading):
        goal = self.real_goal(game)
        f = self._feat.features(game, ij, heading, goal, int(game.missions.active is not None))
        path_turn = self.route_turn(game, ij, heading, goal)
        open_s, open_r, open_l = (int(v) for v in f[4:7])
        cops = f[10:14]
        cop_dir = max(range(4), key=lambda k: cops[k]) if max(cops) > 0 else 4
        return (path_turn, open_s, open_r, open_l, cop_dir, int(game.wanted > 0))

    def valid_actions(self, state):
        _, open_s, open_r, open_l, _, _ = state
        valid = [a for a, ok in ((0, open_s), (1, open_r), (3, open_l)) if ok]
        return valid or [2]                       # dead end: U-turn is the only way out

    def qvalues(self, state):
        if state not in self.q:
            self.q[state] = [0.0, 0.0, 0.0, 0.0]
        return self.q[state]

    def choose(self, state):
        valid = self.valid_actions(state)
        if self.rng.random() < self.epsilon:
            return self.rng.choice(valid)
        q = self.qvalues(state)
        best = max(q[a] for a in valid)
        return self.rng.choice([a for a in valid if q[a] == best])   # random tie-break

    # ------------------------------------------------------------ learning

    def road_distance(self, game, goal):
        city = game.city
        return len(astar(city.nearest_road(game.player.cell), city.nearest_road(goal), city.road_neighbors))

    def _close_step(self, game, next_state, terminal_reward=None):
        """Finish the previous decision: work out its reward and update Q."""
        if self.pending is None:
            return
        state, action, goal, dist_before, jobs_before, cash_before = self.pending
        r = self.step_reward
        if terminal_reward is not None:
            r += terminal_reward
        else:
            r += REWARD_PER_TILE * (dist_before - self.road_distance(game, goal))
        if game.missions.completed > jobs_before:
            r += max(0, game.cash - cash_before) * JOB_REWARD_SCALE
        if self.learn:
            q = self.qvalues(state)
            future = 0.0 if next_state is None else max(self.qvalues(next_state)[a]
                                                         for a in self.valid_actions(next_state))
            # the Q-learning update: nudge Q toward reward + discounted best future
            q[action] += self.alpha * (r + self.gamma * future - q[action])
        self.total_reward += r
        self.pending = None
        self.step_reward = 0.0

    def on_busted(self, game):
        """Call before the game respawns the player."""
        self._close_step(game, None, terminal_reward=BUST_PENALTY)
        self.decided_for = None
        self.segment_goal = None

    # ------------------------------------------------------------ driving

    def choose_goal(self, game):
        car = game.player
        heading = snap_direction(car.velocity if car.speed > 0 else car.forward)
        # the intersection we're in, or the next one within 3 tiles ahead
        upcoming = intersection_of(car.cell)
        if upcoming is None:
            dx, dy = DIR_VECTORS[heading]
            for k in (1, 2, 3):
                upcoming = intersection_of((car.cell[0] + dx * k, car.cell[1] + dy * k))
                if upcoming is not None:
                    break
        if upcoming is not None and upcoming != self.decided_for:
            self._decide(game, upcoming, heading)

        real = self.real_goal(game)
        # final approach: the goal is on the road we're driving down, or close by
        near = game.city.center(real).distance_to(car.pos) < 3 * 32
        if self.segment_goal is None or near or game.city.nearest_road(real) in self.segment_cells:
            return real
        return self.segment_goal

    def _decide(self, game, ij, heading):
        self.decided_for = ij
        state = self.encode(game, ij, heading)
        self._close_step(game, state)
        action = self.choose(state)
        self.last_action = action
        self.decisions += 1

        # plan: leave through the chosen exit and drive to the end of that road.
        # On a turn, aim for the FAR lane of the new road: that leaves the car
        # room to complete the turn inside the intersection (measured: aiming for
        # the near lane made far more turns overshoot). Straight on: stay put.
        exit_dir = (heading + action) % 4
        i, j = ij
        x0, y0 = WATER + i * BLOCK, WATER + j * BLOCK
        car = game.player
        if exit_dir in (EAST, WEST):
            near, far = {SOUTH: (y0, y0 + 1), NORTH: (y0 + 1, y0)}.get(heading, (None, None))
            row = far if action in (1, 3) else min(max(car.cell[1], y0), y0 + 1)
            if row is None:
                row = min(max(car.cell[1], y0), y0 + 1)
            first = (x0 + 2, row) if exit_dir == EAST else (x0 - 1, row)
        else:
            near, far = {EAST: (x0, x0 + 1), WEST: (x0 + 1, x0)}.get(heading, (None, None))
            col = far if action in (1, 3) else min(max(car.cell[0], x0), x0 + 1)
            if col is None:
                col = min(max(car.cell[0], x0), x0 + 1)
            first = (col, y0 + 2) if exit_dir == SOUTH else (col, y0 - 1)
        dx, dy = DIR_VECTORS[exit_dir]
        # the road to the next intersection, plus one tile INTO it, so that
        # driving there triggers the next decision
        cells = [(first[0] + dx * k, first[1] + dy * k) for k in range(BLOCK - 1)]
        cells = [c for c in cells if c in game.city.road_set]
        self.segment_cells = set(cells)
        self.segment_goal = cells[-1] if cells else None
        if exit_dir not in open_exits(game.city, ij) and action != 2:
            self.segment_goal = None              # shouldn't happen: invalid exit

        goal = self.real_goal(game)
        self.pending = (state, action, goal, self.road_distance(game, goal),
                        game.missions.completed, game.cash)

    def controls(self, game, dt):
        # ongoing penalties, accumulated until the next decision
        self.step_reward -= TIME_PENALTY * dt + WANTED_PENALTY * game.wanted * dt
        return super().controls(game, dt)

    @staticmethod
    def turn_name(action):
        return TURNS[action]

    def _rescue(self, game):
        super()._rescue(game)
        self.decided_for = None
