"""Arcade top-down car physics, shared by the player, police and parked cars."""

import math

import pygame
from settings import CAR_TYPES, BRAKE, DRAG, REVERSE_FACTOR


class Car:
    def __init__(self, kind, pos, angle=0.0):
        self.set_kind(kind)
        self.pos = pygame.Vector2(pos)
        self.angle = angle          # radians, 0 = facing right, clockwise on screen
        self.speed = 0.0            # px/s along the facing direction (negative = reversing)
        self.last_impact = 0.0      # speed lost in the last wall hit (for effects)
        self.skidding = False

    def set_kind(self, kind):
        self.kind = kind
        stats = CAR_TYPES[kind]
        self.max_speed = stats["max_speed"]
        self.accel = stats["accel"]
        self.turn_rate = stats["turn"]
        self.length = stats["length"]
        self.width = stats["width"]
        self.radius = self.width / 2
        self.half = self.length / 2 - self.radius   # distance from center to each collision circle

    @property
    def forward(self):
        return pygame.Vector2(math.cos(self.angle), math.sin(self.angle))

    @property
    def velocity(self):
        return self.forward * self.speed

    def update(self, dt, throttle, steer, city, handbrake=False):
        """throttle and steer are in [-1, 1]."""
        self.unstick(city)
        # --- speed ---
        if throttle > 0:
            self.speed += self.accel * throttle * dt
        elif throttle < 0:
            if self.speed > 0:
                self.speed -= BRAKE * -throttle * dt
            else:
                self.speed -= self.accel * 0.6 * -throttle * dt
        else:
            self.speed -= math.copysign(min(abs(self.speed), DRAG * dt), self.speed)
        if handbrake:
            self.speed -= math.copysign(min(abs(self.speed), DRAG * 2.2 * dt), self.speed)
        self.speed = max(-self.max_speed * REVERSE_FACTOR, min(self.max_speed, self.speed))

        # --- steering: no turning when stopped, sharper with the handbrake ---
        grip = min(1.0, abs(self.speed) / 110)
        turn = steer * self.turn_rate * grip * (1.6 if handbrake else 1.0)
        new_angle = self.angle + turn * dt * (1 if self.speed >= 0 else -1)
        if not self._blocked(self.pos, new_angle, city):
            self.angle = new_angle
        self.skidding = abs(self.speed) > 200 and (handbrake or abs(steer) > 0.9)

        # --- move, sliding along walls one axis at a time ---
        step = self.velocity * dt
        self.last_impact = 0.0
        if not self._blocked(self.pos + step, self.angle, city):
            self.pos += step
            return
        moved = False
        for part in (pygame.Vector2(step.x, 0), pygame.Vector2(0, step.y)):
            if part.length_squared() and not self._blocked(self.pos + part, self.angle, city):
                self.pos += part
                moved = True
        self.last_impact = abs(self.speed)
        # scraping a wall slows you; a head-on hit bounces you back
        self.speed = self.speed * 0.55 if moved else -self.speed * 0.25

    def unstick(self, city):
        """If a bump from another car pushed us into a wall, move to the nearest
        free spot. Otherwise every move would count as blocked and the car
        would be frozen in place."""
        if not self._blocked(self.pos, self.angle, city):
            return
        for r in range(2, 26, 2):
            for k in range(16):
                a = k * math.pi / 8
                p = self.pos + pygame.Vector2(math.cos(a), math.sin(a)) * r
                if not self._blocked(p, self.angle, city):
                    self.pos = p
                    return

    def circles(self, pos=None, angle=None):
        """Two collision circles along the car's length (front and back)."""
        pos = self.pos if pos is None else pos
        angle = self.angle if angle is None else angle
        f = pygame.Vector2(math.cos(angle), math.sin(angle)) * self.half
        return (pos + f, pos - f)

    def _blocked(self, pos, angle, city):
        return any(city.collides(c, self.radius) for c in self.circles(pos, angle))

    @property
    def cell(self):
        return (int(self.pos.x // 32), int(self.pos.y // 32))


def resolve_car_collision(a, b, a_static=False, b_static=False):
    """Push two overlapping cars apart. Returns the impact speed (0 if no contact)."""
    if a.pos.distance_squared_to(b.pos) > 2500:      # more than 50 px apart: can't touch
        return 0.0
    best = None
    for ca in a.circles():
        for cb in b.circles():
            d = ca - cb
            overlap = a.radius + b.radius - d.length()
            if overlap > 0 and (best is None or overlap > best[0]):
                best = (overlap, d)
    if best is None:
        return 0.0
    overlap, d = best
    normal = d.normalize() if d.length_squared() > 0 else pygame.Vector2(1, 0)
    closing = (a.velocity - b.velocity).dot(normal)    # negative = moving into each other
    impact = abs(closing)
    if a_static:
        b.pos -= normal * overlap
    elif b_static:
        a.pos += normal * overlap
    else:
        a.pos += normal * overlap / 2
        b.pos -= normal * overlap / 2
    if closing < 0:
        # lose only the part of your speed aimed into the other car,
        # so a glancing scrape barely slows you but a head-on hit stops you
        for car, static in ((a, a_static), (b, b_static)):
            if not static:
                car.speed *= 1 - 0.8 * abs(car.forward.dot(normal))
    return impact
