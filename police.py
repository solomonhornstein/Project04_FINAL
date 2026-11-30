"""Police AI.

Two modes:
- patrol: drive to a random road tile, then pick another.
- chase:  rerun A* to the player's nearest road tile every REPATH_TIME seconds,
          follow the path, and ram the player directly once close and in sight.

Next steps for the project (yours to build):
- predict the player's route and send some cops to cut them off (Project 2 idea)
- a Q-learning "dispatcher" that learns where to send units (Project 3 idea)
"""

import math
import random

import pygame
from car import Car
from pathfinding import astar
from settings import TILE, REPATH_TIME


def angle_diff(a, b):
    """Smallest signed difference b - a, in (-pi, pi]."""
    return (b - a + math.pi) % (2 * math.pi) - math.pi


class Cop:
    def __init__(self, cell, rng):
        self.car = Car("police", (cell[0] * TILE + 16, cell[1] * TILE + 16), rng.uniform(0, 6.28))
        self.rng = rng
        self.path = []
        self.repath_timer = 0.0
        self.mode = "patrol"
        self.stuck_timer = 0.0
        self.reverse_timer = 0.0
        self.last_steer = 0.0

    def update(self, dt, city, player_car, wanted):
        car = self.car
        self.mode = "chase" if wanted > 0 else "patrol"

        # --- plan ---
        self.repath_timer -= dt
        if self.mode == "chase":
            if self.repath_timer <= 0:
                start = city.nearest_road(car.cell)
                goal = city.nearest_road(player_car.cell)
                self.path = astar(start, goal, city.road_neighbors)
                self.repath_timer = REPATH_TIME + self.rng.uniform(0, 0.2)
        elif not self.path:
            start = city.nearest_road(car.cell)
            self.path = astar(start, self.rng.choice(city.road_cells), city.road_neighbors)

        # --- choose a target point ---
        while self.path and car.pos.distance_to(city.center(self.path[0])) < TILE * 1.3:
            self.path.pop(0)
        close = car.pos.distance_to(player_car.pos)
        if self.mode == "chase" and close < 160 and city.line_of_sight(car.pos, player_car.pos):
            target = player_car.pos + player_car.velocity * 0.25      # aim slightly ahead
        elif self.path:
            target = city.center(self.path[min(1, len(self.path) - 1)])
        else:
            target = player_car.pos if self.mode == "chase" else car.pos

        # --- drive toward it ---
        to_target = target - car.pos
        if to_target.length_squared() < 4:
            throttle, steer = -0.3, 0.0
        else:
            diff = angle_diff(car.angle, math.atan2(to_target.y, to_target.x))
            steer = max(-1.0, min(1.0, diff * 2.2))
            sharp = abs(diff) > 1.0
            top = 1.0 if self.mode == "chase" else 0.55
            throttle = 0.35 if sharp else top
            if sharp and car.speed > 180:
                throttle = -0.6          # brake into tight corners

        # --- get unstuck: back up for a moment if not moving ---
        if self.reverse_timer > 0:
            self.reverse_timer -= dt
            throttle, steer = -1.0, -self.last_steer
        elif abs(car.speed) < 20 and throttle > 0:
            self.stuck_timer += dt
            if self.stuck_timer > 0.9:
                self.reverse_timer, self.stuck_timer = 0.7, 0.0
                self.repath_timer = 0
        else:
            self.stuck_timer = 0.0
        self.last_steer = steer if steer else self.last_steer
        car.update(dt, throttle, steer, city)

    def sees(self, city, player_car, sight):
        return (self.car.pos.distance_to(player_car.pos) < sight
                and city.line_of_sight(self.car.pos, player_car.pos))
