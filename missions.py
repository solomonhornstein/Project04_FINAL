"""Payphone missions.

Drive up to a ringing payphone to take a job:
- Delivery: pick up a package, drop it off before time runs out.
- Getaway:  pick up the crew (straight to 3 stars), then lose the cops
            and reach the hideout.
Rewards: rush $500, delivery $1,000, getaway $3,000.
- Rush:     cross town before the timer ends.
"""

from pathfinding import astar
from settings import PAYPHONES

REACH = 38   # pixels


class Mission:
    def __init__(self, kind, stages, time_limit, reward):
        self.kind = kind
        self.stages = stages            # list of (instruction, target cell, on_reach)
        self.stage = 0
        self.time_left = time_limit
        self.reward = reward

    @property
    def target(self):
        return self.stages[self.stage][1]

    @property
    def text(self):
        return self.stages[self.stage][0]


class MissionManager:
    def __init__(self, city, rng):
        self.city = city
        self.rng = rng
        self.spots = city.sidewalks_next_to_road()
        self.phones = rng.sample(self.spots, PAYPHONES)
        self.active = None
        self.cooldown = 0.0            # don't instantly retrigger a phone
        self.completed = 0

    def _far_spot(self, origin, min_tiles):
        for _ in range(200):
            s = self.rng.choice(self.spots)
            if abs(s[0] - origin[0]) + abs(s[1] - origin[1]) >= min_tiles:
                return s
        return self.rng.choice(self.spots)

    def start(self, phone):
        kind = self.rng.choice(["delivery", "getaway", "rush"])
        a = self._far_spot(phone, 12)
        b = self._far_spot(a, 24)
        if kind == "delivery":
            self.active = Mission(kind, [("Pick up the package", a, None),
                                         ("Deliver the package", b, None)], 80, 1000)
        elif kind == "getaway":
            self.active = Mission(kind, [("Pick up the crew", a, "heat"),
                                         ("Lose the cops, then reach the hideout", b, "clean")], 150, 3000)
        else:
            road_dist = len(astar(self.city.nearest_road(phone), self.city.nearest_road(b),
                                  self.city.road_neighbors))
            time_limit = 6 + road_dist * 32 / 300 * 1.35     # beatable, but you have to hurry
            self.active = Mission(kind, [("Get across town!", b, None)], time_limit, 500)
        return f"New job: {self.active.text}"

    def update(self, dt, player_pos, wanted):
        """Returns a list of (event, value) for the game to react to."""
        events = []
        self.cooldown = max(0.0, self.cooldown - dt)
        m = self.active
        if m is None:
            if self.cooldown == 0:
                for phone in self.phones:
                    if player_pos.distance_to(self.city.center(phone)) < REACH:
                        events.append(("message", self.start(phone)))
                        break
            return events

        m.time_left -= dt
        if m.time_left <= 0:
            self.active, self.cooldown = None, 2.0
            return [("failed", "Out of time - job failed")]

        if player_pos.distance_to(self.city.center(m.target)) < REACH:
            action = m.stages[m.stage][2]
            if action == "clean" and wanted > 0:
                return [("hint", "Lose the cops first!")]
            if action == "heat":
                events.append(("heat", 3))          # crew picked up: straight to 3 stars
            m.stage += 1
            if m.stage == len(m.stages):
                self.active, self.cooldown = None, 2.0
                self.completed += 1
                events.append(("reward", m.reward))
            else:
                events.append(("message", m.text))
        return events

    def fail(self):
        self.active, self.cooldown = None, 2.0
