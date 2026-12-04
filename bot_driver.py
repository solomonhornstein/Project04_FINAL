"""A computer driver that plays GTA7 by itself, used to make training data.

The bot is deliberately simple: it always drives the SHORTEST route (A*) to
its goal (the job target, or the nearest payphone) and ignores the police.
That is the "textbook" driver. The experiment asks whether a model that
learned from this driver can predict what real humans do.

Steering uses "pure pursuit": aim at the point on the route a fixed distance
ahead. Speed: slow down when a turn is coming up, like a real driver.
"""

import math

from pathfinding import astar
from police import angle_diff
from settings import TILE

LOOKAHEAD = 1.8 * TILE       # how far ahead on the route to aim
CORNER_SPEED = 140           # px/s to take a turn at
CRUISE_SPEED = 300


class BotDriver:
    def __init__(self):
        self.path = []
        self.goal = None
        self.repath_timer = 0.0
        self.stuck_timer = 0.0
        self.reverse_timer = 0.0

    def controls(self, game, dt):
        """Return (throttle, steer, handbrake) for this frame."""
        city, car = game.city, game.player
        m = game.missions.active
        goal = m.target if m else min(game.missions.phones,
                                      key=lambda c: city.center(c).distance_to(car.pos))

        # replan when the goal changes, and every so often in case we drifted
        self.repath_timer -= dt
        if goal != self.goal or self.repath_timer <= 0 or not self.path:
            self.goal = goal
            # parked cars block their lane, so plan around them (roads are 2 lanes wide)
            blocked = {c for p in game.parked for c in (city.cell_of(q) for q in p.circles())}
            start, end = city.nearest_road(car.cell), city.nearest_road(goal)
            blocked -= {start, end}
            self.path = astar(start, end, lambda c: (n for n in city.road_neighbors(c) if n not in blocked))
            if not self.path:                       # fully blocked: ignore parked cars
                self.path = astar(start, end, city.road_neighbors)
            self.repath_timer = 1.5
        points = [city.center(c) for c in self.path] + [city.center(goal)]

        # drop route points we've already passed: keep from the closest one on
        closest = min(range(len(points)), key=lambda i: car.pos.distance_to(points[i]))
        self.path = self.path[closest:]
        points = points[closest:]

        # pure pursuit: first route point at least LOOKAHEAD away
        target = next((p for p in points if car.pos.distance_to(p) >= LOOKAHEAD), points[-1])
        to_target = target - car.pos
        diff = angle_diff(car.angle, math.atan2(to_target.y, to_target.x))
        steer = max(-1.0, min(1.0, diff * 2.5))

        # speed: is there a corner within the next few tiles?
        want = CRUISE_SPEED
        for a, b, c in zip(points[:5], points[1:6], points[2:7]):
            if (b - a).normalize().dot((c - b).normalize()) < 0.5 if (b - a).length() and (c - b).length() else False:
                want = CORNER_SPEED
                break
        if abs(diff) > 0.8:
            want = min(want, 90)
        throttle = 1.0 if car.speed < want else -0.7

        # if pinned against something, back up for a moment
        if self.reverse_timer > 0:
            self.reverse_timer -= dt
            return -1.0, -steer, False
        if abs(car.speed) < 20:
            self.stuck_timer += dt
            if self.stuck_timer > 0.8:
                self.reverse_timer, self.stuck_timer = 0.6, 0.0
                self.repath_timer = 0
        else:
            self.stuck_timer = 0.0
        return throttle, steer, False
