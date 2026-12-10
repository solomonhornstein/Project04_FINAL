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
    corner_speed = CORNER_SPEED

    def __init__(self):
        self.path = []
        self.goal = None
        self.repath_timer = 0.0
        self.stuck_timer = 0.0
        self.reverse_timer = 0.0
        self.failed_backups = 0      # back-ups in a row that didn't free the car
        self.backup_clock = 0.0
        self.rescues = 0             # times the bot had to be put back on the road

    @staticmethod
    def real_goal(game):
        """Where the driver is trying to get: the job target, or the nearest payphone."""
        m = game.missions.active
        if m:
            return m.target
        return min(game.missions.phones,
                   key=lambda c: game.city.center(c).distance_to(game.player.pos))

    def choose_goal(self, game):
        """Where to drive right now. The shortest-route bot heads straight for
        its real goal; the Q-learning driver overrides this."""
        return self.real_goal(game)

    def controls(self, game, dt):
        """Return (throttle, steer, handbrake) for this frame."""
        city, car = game.city, game.player
        goal = self.choose_goal(game)

        # replan when the goal changes, and every so often in case we drifted
        self.repath_timer -= dt
        if goal != self.goal or self.repath_timer <= 0 or not self.path:
            self.goal = goal
            # parked cars and nearby traffic block their lane, so plan around
            # them (roads are 2 lanes wide). Police are NOT avoided: by design.
            obstacles = list(game.parked) + [t.car for t in game.traffic.cars
                                             if t.car.pos.distance_to(car.pos) < 8 * TILE]
            blocked = {city.cell_of(q) for o in obstacles for q in o.circles()}
            start, end = city.nearest_road(car.cell), city.nearest_road(goal)
            blocked -= {start, end}
            self.path = astar(start, end, lambda c: (n for n in city.road_neighbors(c) if n not in blocked))
            if not self.path:                       # fully blocked: ignore parked cars
                self.path = astar(start, end, city.road_neighbors)
            near_traffic = any(t.car.pos.distance_to(car.pos) < 4 * TILE for t in game.traffic.cars)
            self.repath_timer = 0.5 if near_traffic else 1.5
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
                want = self.corner_speed
                break
        if abs(diff) > 0.8:
            want = min(want, 90)
        throttle = 1.0 if car.speed < want else -0.7

        # if pinned against something, back up for a moment
        if self.reverse_timer > 0:
            self.reverse_timer -= dt
            return -1.0, -steer, False
        self.backup_clock += dt
        if self.backup_clock > 6:            # 6 s without needing a back-up: we're fine
            self.failed_backups = 0
        if abs(car.speed) < 20:
            self.stuck_timer += dt
            if self.stuck_timer > 0.8:
                self.stuck_timer = 0.0
                self.repath_timer = 0
                self.failed_backups += 1
                self.backup_clock = 0.0
                if self.failed_backups >= 3:
                    self._rescue(game)       # wedged: a person would wiggle out; the bot can't
                else:
                    self.reverse_timer = 0.6 + 0.3 * self.failed_backups
        else:
            self.stuck_timer = 0.0
        return throttle, steer, False

    def _rescue(self, game):
        """Last resort, bot only: put the car back on the nearest road and throw
        away the turn in progress, so the data never contains a jump."""
        city, car = game.city, game.player
        road = city.nearest_road(car.cell)
        car.pos = city.center(road)
        car.speed = 0.0
        if self.path:
            nxt = city.center(self.path[min(2, len(self.path) - 1)]) - car.pos
            if nxt.length_squared():
                car.angle = math.atan2(nxt.y, nxt.x)
        if game.recorder:
            game.recorder.cancel()
        self.failed_backups = 0
        self.rescues += 1
