"""Records every turn a driver makes at an intersection, plus what the driver
could see at that moment. Humans and bots use this SAME recorder, so the
data from both is directly comparable.

One row = one decision:
  - features: the situation when the car entered the intersection
  - label:    which way it actually went (straight, right, back, left)

Directions are relative to the car's heading when it entered, so "left"
means the driver's left no matter which way they were facing on the map.
"""

import csv
import math
import time
from pathlib import Path

import pygame
from pathfinding import astar
from settings import TILE, BLOCK, WATER, BLOCKS

# Compass directions in screen coordinates (y points down), clockwise order.
EAST, SOUTH, WEST, NORTH = range(4)
DIR_VECTORS = {EAST: (1, 0), SOUTH: (0, 1), WEST: (-1, 0), NORTH: (0, -1)}

# Turns, also clockwise: (exit - heading) mod 4 gives the turn directly.
TURNS = ["straight", "right", "back", "left"]

FEATURES = [
    # which way the shortest route to the current goal turns here (one-hot)
    "path_straight", "path_right", "path_back", "path_left",
    # which exits exist (going back is always possible)
    "open_straight", "open_right", "open_left",
    # where the goal is, relative to the car (unit vector) and how far
    "goal_ahead", "goal_right", "goal_dist",
    # police cars nearby in each relative direction
    "cops_straight", "cops_right", "cops_back", "cops_left",
    # general situation
    "wanted", "speed", "on_job",
]

COP_RADIUS = 12 * TILE      # cops within this many pixels are counted
MIN_SPEED = 25              # ignore crawling through (e.g. after a crash)


def snap_direction(vec):
    """Nearest compass direction to a vector."""
    x, y = vec
    if abs(x) >= abs(y):
        return EAST if x > 0 else WEST
    return SOUTH if y > 0 else NORTH


def relative_turn(heading, direction):
    """Turn index (0 straight, 1 right, 2 back, 3 left) from heading to direction."""
    return (direction - heading) % 4


def intersection_of(cell):
    """Intersection id (i, j) if `cell` is inside an intersection, else None.
    Every intersection is the 2x2 square where two road bands cross."""
    ox, oy = cell[0] - WATER, cell[1] - WATER
    if ox < 0 or oy < 0 or ox % BLOCK >= 2 or oy % BLOCK >= 2:
        return None
    i, j = ox // BLOCK, oy // BLOCK
    if i > BLOCKS or j > BLOCKS:
        return None
    return (i, j)


def intersection_center(ij):
    """Pixel center of an intersection's 2x2 square."""
    i, j = ij
    return pygame.Vector2((WATER + i * BLOCK + 1) * TILE, (WATER + j * BLOCK + 1) * TILE)


def open_exits(city, ij):
    """Which compass exits lead onto a road (closed roads count as blocked)."""
    i, j = ij
    x0, y0 = WATER + i * BLOCK, WATER + j * BLOCK     # top-left tile of the 2x2 square
    outside = {EAST: (x0 + 2, y0), SOUTH: (x0, y0 + 2), WEST: (x0 - 1, y0), NORTH: (x0, y0 - 1)}
    return {d for d, cell in outside.items() if cell in city.road_set}


class DecisionRecorder:
    """Watches one car. When it drives through an intersection, writes a row."""

    def __init__(self, path=None, player="unknown", source="human"):
        self.player = player
        self.source = source
        self.rows = []                 # kept in memory too, for tests and bots
        self.current = None            # decision in progress: (ij, heading, features, goal)
        self.file = None
        if path:
            path = Path(path)
            path.parent.mkdir(parents=True, exist_ok=True)
            new = not path.exists()
            self.file = open(path, "a", newline="")
            self.writer = csv.writer(self.file)
            if new:
                self.writer.writerow(["source", "player", "time"] + FEATURES + ["turn"])

    # ------------------------------------------------------------------

    def goal_of(self, game):
        """What the driver is presumably heading for: the job target, or
        the nearest payphone when there is no job."""
        m = game.missions.active
        if m:
            return m.target, 1
        phones = game.missions.phones
        nearest = min(phones, key=lambda c: game.city.center(c).distance_to(game.player.pos))
        return nearest, 0

    def update(self, game):
        car = game.player
        ij = intersection_of(car.cell)
        if self.current is None:
            if ij is not None and abs(car.speed) > MIN_SPEED:
                self._start(game, ij)
        elif ij != self.current[0]:
            self._finish(game)
            if ij is not None and abs(car.speed) > MIN_SPEED:
                self._start(game, ij)

    def cancel(self):
        """Throw away a decision in progress (e.g. the player got busted)."""
        self.current = None

    # ------------------------------------------------------------------

    def _start(self, game, ij):
        car, city = game.player, game.city
        heading = snap_direction(car.velocity if car.speed > 0 else car.forward)
        goal, on_job = self.goal_of(game)
        feats = self.features(game, ij, heading, goal, on_job)
        self.current = (ij, heading, feats)

    def _finish(self, game):
        ij, heading, feats = self.current
        self.current = None
        exit_dir = snap_direction(game.player.pos - intersection_center(ij))
        turn = TURNS[relative_turn(heading, exit_dir)]
        row = [self.source, self.player, round(time.time(), 2)] + [round(v, 4) for v in feats] + [turn]
        self.rows.append(row)
        if self.file:
            self.writer.writerow(row)
            self.file.flush()           # save every decision immediately

    def features(self, game, ij, heading, goal, on_job):
        city, car = game.city, game.player

        # 1. shortest-route turn: run A* from here to the goal, see which way it leaves
        path_turn = [0, 0, 0, 0]
        route = astar(city.nearest_road(car.cell), city.nearest_road(goal), city.road_neighbors)
        for cell in route:
            if intersection_of(cell) != ij:
                d = snap_direction(city.center(cell) - intersection_center(ij))
                path_turn[relative_turn(heading, d)] = 1
                break
        else:
            path_turn[0] = 1             # goal is inside this intersection: call it straight

        # 2. open exits, relative to heading
        exits = open_exits(city, ij)
        open_rel = [int((heading + k) % 4 in exits) for k in (0, 1, 3)]   # straight, right, left

        # 3. goal direction in the car's frame
        to_goal = city.center(goal) - car.pos
        fwd = pygame.Vector2(DIR_VECTORS[heading])
        right = pygame.Vector2(DIR_VECTORS[(heading + 1) % 4])
        dist = to_goal.length()
        unit = to_goal / dist if dist > 0 else pygame.Vector2()
        goal_feats = [unit.dot(fwd), unit.dot(right), dist / 1000]

        # 4. cops nearby, by relative direction
        cops = [0, 0, 0, 0]
        for cop in game.cops:
            v = cop.car.pos - car.pos
            if 0 < v.length() < COP_RADIUS:
                cops[relative_turn(heading, snap_direction(v))] += 1

        return path_turn + open_rel + goal_feats + cops + [game.wanted, abs(car.speed) / 400, on_job]

    def close(self):
        if self.file:
            self.file.close()
