"""GTA7 - a top-down city crime game.

Run:  python main.py
Record a data session (for the experiment):
      python main.py --player P1 --minutes 5
      Use an anonymous ID like P1, never a real name (the repo is public).
Keys: W/S or arrows = drive/brake, A/D = steer, SPACE = handbrake,
      E = steal a parked car / sell at a chop shop, R = restart, ESC = quit.
Drive into a ringing payphone to take a job.
Stealing a car gets you 1 star, or 2 if a cop sees it. Switch cars while no
cop can see you and they lose you (down to 1 star, for the new theft).
You start in a beater, and get a beater again after being busted.
Sell stolen cars at a chop shop ($ on the map) - not while you're wanted.
"""

import argparse
import math
import random
import sys
from datetime import datetime
from pathlib import Path

import pygame
from settings import (TITLE, SCREEN_W, SCREEN_H, FPS, TILE, SEED, PARKED_CARS, PARK_OFFSET,
                      WANTED_MAX, COPS_AT_LEVEL, WANTED_DECAY, COP_SIGHT, BUST_RANGE,
                      BUST_SPEED, BUST_TIME, START_CASH, TEXT, TEXT_DIM, CASH, ACCENT,
                      SIREN_RED, SIREN_BLUE, CHOP_SHOPS, CAR_PRICES, SELL_RANGE)
from city import City
from car import Car, resolve_car_collision
from police import Cop
from missions import MissionManager
from traffic import Traffic
from hud import HUD
import graphics
from decisions import DecisionRecorder

DATA_DIR = Path(__file__).parent / "data" / "human"


class Game:
    def __init__(self, player=None, minutes=None, seed=None):
        self.seed = seed              # fixed seed = same parked cars, phones and jobs every run
        self.player_id = player
        self.session_limit = minutes * 60 if minutes else None
        self.recorder = None
        if player:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            self.recorder = DecisionRecorder(DATA_DIR / f"{player}_{stamp}.csv", player, "human")
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        pygame.display.set_caption(TITLE)
        self.clock = pygame.time.Clock()
        self.hud = HUD()
        self.last_dt = 1 / FPS
        self.handbrake = False

        self.city = City(SEED)
        self.base_map = graphics.build_city_surface(self.city)
        self.minimap = graphics.build_minimap(self.city)
        self.skid = graphics.skid_dot()
        self.t = 0.0
        self.state = "title"
        self.new_game()

    # ---------------------------------------------------------------- setup

    def new_game(self):
        self.rng = random.Random(self.seed)
        self.map = self.base_map.copy()        # skid marks get painted onto this copy
        self.station = self.city.nearest_road((self.city.size // 2, self.city.size // 2))
        self.player = Car("beater", self.city.center(self.station))   # everyone starts in a beater
        self.parked = []
        for cell, angle in self.rng.sample(self.city.curb_spots, PARKED_CARS):
            if self.city.center(cell).distance_to(self.player.pos) > 80:
                kind = self.rng.choice(["sedan", "sedan", "taxi", "van", "sports"])
                pos = self.city.center(cell) + self.curb_side(cell) * PARK_OFFSET
                self.parked.append(Car(kind, pos, angle + self.rng.choice((0, math.pi))))
        self.cops = []
        self.traffic = Traffic(self.city, self.rng)
        self.missions = MissionManager(self.city, self.rng)
        self.shops = self.place_shops()
        self.cars_sold = 0
        self.cash = START_CASH
        self.wanted = 0
        self.unseen = 0.0
        self.bust_meter = 0.0
        self.ram_cooldown = 0.0
        self.messages = []           # (text, color, time_left)
        self.busted_timer = 0.0
        self.session_time = 0.0
        self.camera = pygame.Vector2(self.player.pos)

    def place_shops(self):
        """Chop shop spots: sidewalk next to a road, spread out, away from the
        start and the payphones. Own random generator, so shops land in
        (almost) the same places every game and the rest of the game's
        randomness is unchanged."""
        rng = random.Random(SEED + 99)
        spots = self.missions.spots[:]
        rng.shuffle(spots)
        shops = []
        far = lambda a, b, d: abs(a[0] - b[0]) + abs(a[1] - b[1]) >= d
        for s in spots:
            if (far(s, self.station, 14) and all(far(s, p, 4) for p in self.missions.phones)
                    and all(far(s, o, 20) for o in shops)):
                shops.append(s)
                if len(shops) == CHOP_SHOPS:
                    break
        return shops

    def near_shop(self):
        return any(self.city.center(s).distance_to(self.player.pos) < SELL_RANGE for s in self.shops)

    def curb_side(self, cell):
        """Unit vector from a curb-lane road tile toward its sidewalk."""
        x, y = cell
        for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
            if (x + dx, y + dy) not in self.city.road_set and not self.city.is_solid((x + dx, y + dy)):
                return pygame.Vector2(dx, dy)
        return pygame.Vector2()

    def say(self, text, color=TEXT, time=2.5):
        self.messages = [m for m in self.messages if m[0] != text][-2:]
        self.messages.append([text, color, time])

    # ---------------------------------------------------------------- loop

    def run(self):
        while True:
            dt = min(self.clock.tick(FPS) / 1000, 1 / 30)
            self.t += dt
            self.last_dt = dt
            self.handle_events()
            if self.state == "playing":
                self.update(dt)
            elif self.state == "busted":
                self.busted_timer -= dt
                if self.busted_timer <= 0:
                    self.respawn()
            self.draw()

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.quit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.quit()
                if self.state == "title" and event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    self.state = "playing"
                    self.say("Find a ringing payphone to get a job", (120, 220, 255), 4)
                elif self.state == "playing":
                    if event.key == pygame.K_e:
                        if self.near_shop():
                            self.sell_car()
                        else:
                            self.try_steal()
                    if event.key == pygame.K_r:
                        self.new_game()
                        self.state = "playing"

    # ---------------------------------------------------------------- update

    def update(self, dt):
        keys = pygame.key.get_pressed()
        throttle = (keys[pygame.K_w] or keys[pygame.K_UP]) - (keys[pygame.K_s] or keys[pygame.K_DOWN])
        steer = (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT])
        self.handbrake = bool(keys[pygame.K_SPACE])
        self.step(dt, throttle, steer, self.handbrake)

    def step(self, dt, throttle, steer, handbrake=False):
        """One frame of game logic (separate from input so tests can drive it)."""
        self.player.update(dt, throttle, steer, self.city, handbrake)
        if self.player.skidding:
            for c in self.player.circles():
                self.map.blit(self.skid, c - (2, 2), special_flags=pygame.BLEND_RGB_MULT)

        self.manage_cops()
        for cop in self.cops:
            cop.update(dt, self.city, self.player, self.wanted)
        self.traffic.update(dt, self.player, [self.player] + [c.car for c in self.cops] + self.parked)

        # collisions between cars
        self.ram_cooldown = max(0.0, self.ram_cooldown - dt)
        for car in self.parked:
            resolve_car_collision(self.player, car, b_static=True)
            for cop in self.cops:
                resolve_car_collision(cop.car, car, b_static=True)
        for i, cop in enumerate(self.cops):
            impact = resolve_car_collision(self.player, cop.car)
            if impact > 140 and self.ram_cooldown == 0 and self.wanted == 0:
                self.add_heat(1, "You hit a cop car!")
                self.ram_cooldown = 1.5
            for other in self.cops[i + 1:]:
                resolve_car_collision(cop.car, other.car)
        traffic = [t.car for t in self.traffic.cars]
        for i, car in enumerate(traffic):
            resolve_car_collision(self.player, car)
            for cop in self.cops:
                resolve_car_collision(cop.car, car)
            for other in traffic[i + 1:]:
                resolve_car_collision(car, other)
            for p in self.parked:
                resolve_car_collision(car, p, b_static=True)

        self.update_wanted(dt)
        self.update_bust(dt)
        if self.state != "playing":
            if self.recorder:
                self.recorder.cancel()      # don't count a turn that ended in a bust
            return
        if self.recorder:
            self.recorder.update(self)
        self.session_time += dt
        if self.session_limit and self.session_time >= self.session_limit:
            self.state = "done"

        for event, value in self.missions.update(dt, self.player.pos, self.wanted):
            if event == "message":
                self.say(value, ACCENT, 3)
            elif event == "hint":
                self.say(value, SIREN_RED, 0.5)
            elif event == "heat":
                self.raise_wanted(value, "The cops are onto you!")
            elif event == "reward":
                self.cash += value
                self.say(f"Job done!  +${value:,}", CASH, 3)
            elif event == "failed":
                self.say(value, SIREN_RED, 3)

        self.messages = [[txt, col, tl - dt] for txt, col, tl in self.messages if tl - dt > 0]
        look_ahead = self.player.velocity * 0.35
        self.camera += (self.player.pos + look_ahead - self.camera) * min(1.0, dt * 4)

    def add_heat(self, amount, text):
        before = self.wanted
        self.wanted = min(WANTED_MAX, self.wanted + amount)
        self.unseen = 0.0
        if self.wanted > before:
            self.say(text, SIREN_RED, 2.5)

    def raise_wanted(self, level, text):
        """Set the wanted level to at least `level`."""
        if self.wanted < level:
            self.wanted = level
            self.say(text, SIREN_RED, 2.5)
        self.unseen = 0.0

    def update_wanted(self, dt):
        if self.wanted == 0:
            return
        if any(cop.sees(self.city, self.player, COP_SIGHT) for cop in self.cops):
            self.unseen = 0.0
        else:
            self.unseen += dt
            if self.unseen > WANTED_DECAY:
                self.wanted -= 1
                self.unseen = 0.0
                self.say("Wanted level down" if self.wanted else "You lost them!", CASH, 2)

    def update_bust(self, dt):
        near = any(cop.car.pos.distance_to(self.player.pos) < BUST_RANGE for cop in self.cops)
        if self.wanted > 0 and near and abs(self.player.speed) < BUST_SPEED:
            self.bust_meter += dt
        else:
            self.bust_meter = max(0.0, self.bust_meter - dt * 0.7)
        if self.bust_meter >= BUST_TIME:
            self.state = "busted"
            self.busted_timer = 3.0
            fine = self.cash // 4
            self.cash -= fine
            self.fine = fine
            self.missions.fail()

    def respawn(self):
        self.player = Car("beater", self.city.center(self.station))   # busted: back to a beater
        self.camera = pygame.Vector2(self.player.pos)
        self.cops.clear()
        self.wanted = 0
        self.bust_meter = 0.0
        self.state = "playing"

    def manage_cops(self):
        """Keep the right number of cops on the map for the wanted level."""
        want = COPS_AT_LEVEL[self.wanted]
        # remove extras that are far away and out of sight
        if len(self.cops) > want:
            for cop in list(self.cops):
                if len(self.cops) <= want:
                    break
                if cop.car.pos.distance_to(self.player.pos) > 700:
                    self.cops.remove(cop)
        # spawn new ones on a road just off screen
        tries = 0
        while len(self.cops) < want and tries < 40:
            tries += 1
            cell = self.rng.choice(self.city.road_cells)
            d = self.city.center(cell).distance_to(self.player.pos)
            if 600 < d < 1100:
                self.cops.append(Cop(cell, self.rng))

    def try_steal(self):
        if abs(self.player.speed) > 40:
            return
        for car in self.parked:
            if car.pos.distance_to(self.player.pos) < 52:
                # swap: your old car stays parked where you left it
                old_kind, old_pos, old_angle = self.player.kind, pygame.Vector2(self.player.pos), self.player.angle
                self.player.set_kind(car.kind)
                self.player.pos, self.player.angle, self.player.speed = car.pos, car.angle, 0.0
                car.set_kind(old_kind)
                car.pos, car.angle = old_pos, old_angle
                # Every theft is reported: 1 star, or 2 if a cop saw it.
                seen = any(cop.sees(self.city, self.player, COP_SIGHT) for cop in self.cops)
                if seen:
                    self.raise_wanted(2, "A cop saw you steal that car!")
                elif self.wanted > 1:
                    # nobody saw the switch: the cops lose the old car,
                    # but the new one is reported stolen
                    self.wanted = 1
                    self.unseen = 0.0
                    self.bust_meter = 0.0
                    self.say("Car switch! They lost you, but this car was reported", CASH, 3)
                else:
                    self.raise_wanted(1, f"Stole a {self.player.kind}: it's been reported!")
                    self.unseen = 0.0
                return
        self.say("No car close enough to steal", TEXT_DIM, 1.2)

    def sell_car(self):
        kind = self.player.kind
        if self.wanted > 0:
            self.say("No buyers while the cops are on you", SIREN_RED, 2)
        elif kind not in CAR_PRICES:
            self.say("Nobody buys a beater. Steal something better", TEXT_DIM, 2)
        else:
            price = CAR_PRICES[kind]
            self.cash += price
            self.cars_sold += 1
            self.player.set_kind("beater")
            self.player.speed = 0.0
            self.say(f"Sold the {kind} for ${price:,}!  Here's a beater", CASH, 3)

    def stealable_car(self):
        if abs(self.player.speed) > 40:
            return None
        return next((c for c in self.parked if c.pos.distance_to(self.player.pos) < 52), None)

    # ---------------------------------------------------------------- drawing

    def draw(self):
        view = pygame.Rect(0, 0, SCREEN_W, SCREEN_H)
        size = self.city.pixel_size
        if self.state == "title":
            # slow pan across the city behind the title
            view.center = (size / 2 + math.sin(self.t * 0.15) * 500, size / 2 + math.cos(self.t * 0.11) * 400)
        else:
            view.center = (round(self.camera.x), round(self.camera.y))
        view.clamp_ip(pygame.Rect(0, 0, size, size))
        offset = pygame.Vector2(view.topleft)
        self.screen.fill((0, 0, 0))
        self.screen.blit(self.map, (0, 0), view)

        for phone in self.missions.phones:
            p = self.city.center(phone) - offset
            if view.inflate(80, 80).collidepoint(p + offset):
                graphics.draw_payphone(self.screen, p, self.t, self.missions.active is None)
        for shop in self.shops:
            p = self.city.center(shop)
            if view.inflate(80, 80).collidepoint(p):
                graphics.draw_chop_shop(self.screen, p - offset, self.t, self.wanted == 0, self.hud.label)
        m = self.missions.active
        if m:
            graphics.draw_target(self.screen, self.city.center(m.target) - offset, self.t)
        for car in self.parked:
            if view.inflate(80, 80).collidepoint(car.pos):
                graphics.draw_car(self.screen, car, offset)
        for t in self.traffic.cars:
            if view.inflate(80, 80).collidepoint(t.car.pos):
                graphics.draw_car(self.screen, t.car, offset)
        if self.state != "title":
            graphics.draw_car(self.screen, self.player, offset, highlight=True)
        for cop in self.cops:
            if view.inflate(120, 120).collidepoint(cop.car.pos):
                graphics.draw_car(self.screen, cop.car, offset, self.t, siren=self.wanted > 0)

        if self.state == "title":
            self.draw_title()
        else:
            self.draw_hud(offset)
            if self.state == "busted":
                self.hud.banner(self.screen, "BUSTED", f"Fined ${self.fine:,}", SIREN_BLUE)
            elif self.state == "done":
                n = len(self.recorder.rows) if self.recorder else 0
                self.hud.banner(self.screen, "TIME'S UP", f"Thanks! {n} decisions saved.  Press ESC to quit.", CASH)
        pygame.display.flip()

    def draw_hud(self, offset):
        player_screen = self.player.pos - offset
        m = self.missions.active
        # arrow toward the mission target, or the nearest payphone
        if m:
            graphics.draw_arrow(self.screen, player_screen, self.city.center(m.target) - self.player.pos, ACCENT)
        else:
            nearest = min(self.missions.phones, key=lambda c: self.city.center(c).distance_to(self.player.pos))
            graphics.draw_arrow(self.screen, player_screen, self.city.center(nearest) - self.player.pos,
                                (120, 220, 255))

        hud, s = self.hud, self.screen
        hud.cash(s, self.cash)
        hud.wanted(s, self.wanted, self.t)
        if self.bust_meter > 0:
            hud.bust_meter(s, self.bust_meter, self.t)

        # minimap
        mm = self.minimap.copy()
        k = graphics.MINI / TILE
        if m:
            pygame.draw.circle(mm, ACCENT, self.city.center(m.target) * k, 4)
        else:
            for phone in self.missions.phones:
                pygame.draw.circle(mm, (120, 220, 255), self.city.center(phone) * k, 3)
        for shop in self.shops:
            c = self.city.center(shop) * k
            pygame.draw.rect(mm, (90, 235, 130) if self.wanted == 0 else (150, 60, 60), (c.x - 3, c.y - 3, 7, 7))
        for cop in self.cops:
            col = (SIREN_RED if int(self.t * 6) % 2 else SIREN_BLUE) if self.wanted else (200, 200, 210)
            pygame.draw.circle(mm, col, cop.car.pos * k, 2)
        pygame.draw.circle(mm, (255, 255, 255), self.player.pos * k, 3)
        mr = mm.get_rect(topright=(SCREEN_W - 17, 17))
        hud.minimap_frame(s, mr)
        s.blit(mm, mr)

        if m:
            hud.mission(s, m.text, max(0, m.time_left), self.t)
        hud.speedometer(s, abs(self.player.speed) / 4.4, self.player.max_speed / 4.4,
                        self.player.kind, self.last_dt, self.handbrake, CAR_PRICES.get(self.player.kind))
        # context prompt: sell at a chop shop, or steal a nearby car
        if self.state == "playing":
            if self.near_shop():
                kind = self.player.kind
                if self.wanted > 0:
                    hud.prompt(s, None, "Chop shop: no buyers while you're wanted", SIREN_RED)
                elif kind not in CAR_PRICES:
                    hud.prompt(s, None, "Chop shop: nobody buys a beater", TEXT_DIM)
                else:
                    hud.prompt(s, "E", f"Sell {kind} for ${CAR_PRICES[kind]:,}", CASH)
            else:
                target = self.stealable_car()
                if target:
                    worth = CAR_PRICES.get(target.kind)
                    hud.prompt(s, "E", f"Steal {target.kind}" + (f"  (worth ${worth:,})" if worth else ""), TEXT)
        if self.recorder:
            left = ""
            if self.session_limit:
                sec = max(0, self.session_limit - self.session_time)
                left = f"{int(sec // 60)}:{int(sec % 60):02d} left"
            hud.recording(s, self.player_id, len(self.recorder.rows), left, self.t)
        hud.messages(s, self.messages)

    def draw_title(self):
        self.hud.title(self.screen, TITLE, self.t)

    def quit(self):
        if self.recorder:
            self.recorder.close()
        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="GTA7")
    parser.add_argument("--player", help="anonymous ID to record a data session, e.g. P1")
    parser.add_argument("--minutes", type=float, help="end the session after this many minutes")
    args = parser.parse_args()
    Game(args.player, args.minutes).run()
