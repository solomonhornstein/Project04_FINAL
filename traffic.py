"""Civilian traffic: cars that drive around the city on their own.

They keep to the right-hand lane of each 2-lane road, pick a random exit at
every intersection (never a U-turn unless it is a dead end), and stop for
anything in front of them.

Lanes (right-hand traffic, screen y points down):
  eastbound -> lower row of a horizontal road     westbound -> upper row
  southbound -> left column of a vertical road     northbound -> right column
"""

import math

import pygame
from car import Car
from decisions import EAST, SOUTH, WEST, NORTH, DIR_VECTORS, intersection_of, open_exits
from police import angle_diff
from settings import TILE, BLOCK, WATER, TRAFFIC_CARS

CRUISE = (150, 195)        # cruising speed range, px/s
TURN_SPEED = 95
LOOKAHEAD = 1.5 * TILE
OPPOSITE = {EAST: WEST, WEST: EAST, NORTH: SOUTH, SOUTH: NORTH}


def lane_of(cell):
    """Direction of travel for a non-intersection road cell, or None."""
    ox, oy = (cell[0] - WATER) % BLOCK, (cell[1] - WATER) % BLOCK
    if oy < 2 and ox >= 2:                 # horizontal road
        return WEST if oy == 0 else EAST
    if ox < 2 and oy >= 2:                 # vertical road
        return SOUTH if ox == 0 else NORTH
    return None


def _step(cell, d):
    dx, dy = DIR_VECTORS[d]
    return (cell[0] + dx, cell[1] + dy)


def _on_exit_line(cell, e, x0, y0):
    """Is `cell` on the lane line that leaves the intersection in direction e?"""
    return {EAST: cell[1] == y0 + 1, WEST: cell[1] == y0,
            SOUTH: cell[0] == x0, NORTH: cell[0] == x0 + 1}[e]


def route_through(ij, d, e):
    """Cells a car drives through: entering the intersection going d, leaving going e."""
    i, j = ij
    x0, y0 = WATER + i * BLOCK, WATER + j * BLOCK
    entry = {EAST: (x0, y0 + 1), WEST: (x0 + 1, y0), SOUTH: (x0, y0), NORTH: (x0 + 1, y0 + 1)}[d]
    cells = [entry]
    cell = entry
    if e == OPPOSITE[d]:                   # dead end: swing across to the other lane
        cell = {EAST: (cell[0], y0), WEST: (cell[0], y0 + 1),
                SOUTH: (x0 + 1, cell[1]), NORTH: (x0, cell[1])}[d]
        cells.append(cell)
    else:
        while not _on_exit_line(cell, e, x0, y0):
            cell = _step(cell, d)
            cells.append(cell)
    while intersection_of(_step(cell, e)) == ij:
        cell = _step(cell, e)
        cells.append(cell)
    cells.append(_step(cell, e))           # first cell outside, in the exit lane
    return cells


class TrafficCar:
    def __init__(self, cell, rng, city):
        self.rng = rng
        self.dir = lane_of(cell)
        angle = {EAST: 0.0, SOUTH: math.pi / 2, WEST: math.pi, NORTH: -math.pi / 2}[self.dir]
        self.car = Car(rng.choice(["sedan", "sedan", "taxi", "van", "sports"]), city.center(cell), angle)
        self.cruise = rng.uniform(*CRUISE)
        self.points = []           # upcoming pixel waypoints
        self.cells = [cell]        # upcoming cells (same order)
        self.wait = 0.0            # how long we've been stopped behind something
        self._extend(city)

    def _extend(self, city):
        """Plan more lane cells ahead, choosing random turns at intersections."""
        cell, d = self.cells[-1], self.dir
        while len(self.cells) < 12:
            nxt = _step(cell, d)
            ij = intersection_of(nxt)
            if ij is not None:
                exits = open_exits(city, ij)
                choices = [e for e in exits if e != OPPOSITE[d]] or [OPPOSITE[d]]
                e = self.rng.choice(choices)
                path = route_through(ij, d, e)
                self.cells += path
                cell, d = path[-1], e
            elif nxt in city.road_set:
                self.cells.append(nxt)
                cell = nxt
            else:                               # should not happen; turn around
                d = OPPOSITE[d]
                cell = self.cells[-1]
        self.dir = d
        self.points = [city.center(c) for c in self.cells]

    def update(self, dt, city, others):
        car = self.car
        # drop waypoints we've passed, keep the plan long enough
        while len(self.points) > 2 and car.pos.distance_to(self.points[0]) < TILE * 0.9:
            self.points.pop(0)
            self.cells.pop(0)
        if len(self.cells) < 8:
            self._extend(city)

        target = next((p for p in self.points if car.pos.distance_to(p) >= LOOKAHEAD), self.points[-1])
        to_t = target - car.pos
        diff = angle_diff(car.angle, math.atan2(to_t.y, to_t.x))
        steer = max(-1.0, min(1.0, diff * 2.5))

        want = self.cruise
        pts = self.points[:5]
        for a, b, c in zip(pts, pts[1:], pts[2:]):     # slow for an upcoming turn
            u, v = b - a, c - b
            if u.length() and v.length() and u.normalize().dot(v.normalize()) < 0.5:
                want = TURN_SPEED
                break

        # stop for anything just ahead in our path
        fwd = car.forward
        blocked = False
        for other in others:
            if other is car:
                continue
            rel = other.pos - car.pos
            ahead = rel.dot(fwd)
            if 0 < ahead < 46 and abs(rel.dot(pygame.Vector2(-fwd.y, fwd.x))) < 16:
                blocked = True
                break
        if blocked and self.wait < 3.0:
            want = 0
            self.wait += dt
        elif not blocked:
            self.wait = 0.0                  # after 3 s stuck, nudge forward (avoids gridlock)

        throttle = 0.8 if car.speed < want - 10 else (-1.0 if car.speed > want + 15 else 0.0)
        car.update(dt, throttle, steer, city)


class Traffic:
    """Keeps TRAFFIC_CARS civilian cars around the player."""

    def __init__(self, city, rng):
        self.city = city
        self.rng = rng
        self.cars = []
        self.spawn_cells = [c for c in city.road_cells if lane_of(c) is not None]

    def update(self, dt, player, other_cars):
        # replace cars that wandered far away with new ones just off screen
        self.cars = [t for t in self.cars if t.car.pos.distance_to(player.pos) < 1400]
        tries = 0
        while len(self.cars) < TRAFFIC_CARS and tries < 30:
            tries += 1
            cell = self.rng.choice(self.spawn_cells)
            p = self.city.center(cell)
            near = p.distance_to(player.pos)
            clear = all(p.distance_to(c.pos) > 70 for c in other_cars + [t.car for t in self.cars])
            if 520 < near < 1100 and clear:
                self.cars.append(TrafficCar(cell, self.rng, self.city))
        everyone = other_cars + [t.car for t in self.cars]
        for t in self.cars:
            t.update(dt, self.city, everyone)

    def reset(self):
        self.cars.clear()
