"""GTA7 - a top-down city crime game.

Run:  python main.py
Record a data session (for the experiment):
      python main.py --player P1 --minutes 5
      Use an anonymous ID like P1, never a real name (the repo is public).
Keys: W/S or arrows = drive/brake, A/D = steer, SPACE = handbrake,
      E = steal a parked car, R = restart, ESC = quit.
Drive into a ringing payphone to take a job.
"""

import argparse
import math
import random
import sys
from datetime import datetime
from pathlib import Path

import pygame
from settings import (TITLE, SCREEN_W, SCREEN_H, FPS, TILE, SEED, PARKED_CARS,
                      WANTED_MAX, COPS_AT_LEVEL, WANTED_DECAY, COP_SIGHT, BUST_RANGE,
                      BUST_SPEED, BUST_TIME, START_CASH, TEXT, TEXT_DIM, CASH, ACCENT,
                      SIREN_RED, SIREN_BLUE)
from city import City
from car import Car, resolve_car_collision
from police import Cop
from missions import MissionManager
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
        self.font = pygame.font.SysFont("arial", 18, bold=True)
        self.small = pygame.font.SysFont("arial", 14, bold=True)
        self.big = pygame.font.SysFont("impact,arialblack,arial", 72, bold=True)
        self.cash_font = pygame.font.SysFont("impact,arialblack,arial", 34, bold=True)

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
        self.player = Car("sedan", self.city.center(self.station))
        self.parked = []
        for cell, angle in self.rng.sample(self.city.curb_spots, PARKED_CARS):
            if self.city.center(cell).distance_to(self.player.pos) > 80:
                kind = self.rng.choice(["sedan", "sedan", "taxi", "van", "sports"])
                self.parked.append(Car(kind, self.city.center(cell), angle + self.rng.choice((0, math.pi))))
        self.cops = []
        self.missions = MissionManager(self.city, self.rng)
        self.cash = START_CASH
        self.wanted = 0
        self.unseen = 0.0
        self.bust_meter = 0.0
        self.ram_cooldown = 0.0
        self.messages = []           # (text, color, time_left)
        self.busted_timer = 0.0
        self.session_time = 0.0
        self.camera = pygame.Vector2(self.player.pos)

    def say(self, text, color=TEXT, time=2.5):
        self.messages = [m for m in self.messages if m[0] != text][-2:]
        self.messages.append([text, color, time])

    # ---------------------------------------------------------------- loop

    def run(self):
        while True:
            dt = min(self.clock.tick(FPS) / 1000, 1 / 30)
            self.t += dt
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
                        self.try_steal()
                    if event.key == pygame.K_r:
                        self.new_game()
                        self.state = "playing"

    # ---------------------------------------------------------------- update

    def update(self, dt):
        keys = pygame.key.get_pressed()
        throttle = (keys[pygame.K_w] or keys[pygame.K_UP]) - (keys[pygame.K_s] or keys[pygame.K_DOWN])
        steer = (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT])
        self.step(dt, throttle, steer, keys[pygame.K_SPACE])

    def step(self, dt, throttle, steer, handbrake=False):
        """One frame of game logic (separate from input so tests can drive it)."""
        self.player.update(dt, throttle, steer, self.city, handbrake)
        if self.player.skidding:
            for c in self.player.circles():
                self.map.blit(self.skid, c - (2, 2), special_flags=pygame.BLEND_RGB_MULT)

        self.manage_cops()
        for cop in self.cops:
            cop.update(dt, self.city, self.player, self.wanted)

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
                self.add_heat(value, "The cops are onto you!")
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
        self.player = Car(self.player.kind, self.city.center(self.station))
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
                self.say(f"Stole a {self.player.kind}", TEXT, 2)
                if any(cop.sees(self.city, self.player, COP_SIGHT * 0.8) for cop in self.cops):
                    self.add_heat(1, "A cop saw you steal that car!")
                return
        self.say("No car close enough to steal", TEXT_DIM, 1.2)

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
        m = self.missions.active
        if m:
            graphics.draw_target(self.screen, self.city.center(m.target) - offset, self.t)
        for car in self.parked:
            if view.inflate(80, 80).collidepoint(car.pos):
                graphics.draw_car(self.screen, car, offset)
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
                self.draw_banner("BUSTED", f"Fined ${self.fine:,}", SIREN_BLUE)
            elif self.state == "done":
                n = len(self.recorder.rows) if self.recorder else 0
                self.draw_banner("TIME'S UP", f"Thanks! {n} decisions saved.  Press ESC to quit.", CASH)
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

        # cash
        self.outlined(self.cash_font, f"${self.cash:,}", CASH, (16, 10), anchor="topleft")

        # wanted level: siren lights, flashing while cops are on you
        for i in range(WANTED_MAX):
            x = SCREEN_W // 2 - (WANTED_MAX * 34) // 2 + i * 34 + 17
            lit = i < self.wanted
            flash = int(self.t * 6 + i) % 2
            col = (SIREN_RED if flash else SIREN_BLUE) if lit else (60, 60, 70)
            pygame.draw.circle(self.screen, (0, 0, 0), (x + 1, 30), 13)
            pygame.draw.circle(self.screen, col, (x, 28), 12)
            pygame.draw.circle(self.screen, (255, 255, 255) if lit else (90, 90, 100), (x - 4, 24), 3)

        # bust meter
        if self.bust_meter > 0:
            w = 160
            r = pygame.Rect(SCREEN_W // 2 - w // 2, 50, w, 8)
            pygame.draw.rect(self.screen, (0, 0, 0), r.inflate(4, 4))
            pygame.draw.rect(self.screen, SIREN_BLUE, (r.x, r.y, w * self.bust_meter / BUST_TIME, r.h))
            self.outlined(self.small, "GETTING BUSTED - MOVE!", TEXT, (SCREEN_W // 2, 70))

        # minimap
        mm = self.minimap.copy()
        k = graphics.MINI / TILE
        if m:
            pygame.draw.circle(mm, ACCENT, self.city.center(m.target) * k, 4)
        else:
            for phone in self.missions.phones:
                pygame.draw.circle(mm, (120, 220, 255), self.city.center(phone) * k, 3)
        for cop in self.cops:
            col = (SIREN_RED if int(self.t * 6) % 2 else SIREN_BLUE) if self.wanted else (200, 200, 210)
            pygame.draw.circle(mm, col, cop.car.pos * k, 2)
        pygame.draw.circle(mm, (255, 255, 255), self.player.pos * k, 3)
        mr = mm.get_rect(topright=(SCREEN_W - 12, 12))
        pygame.draw.rect(self.screen, (0, 0, 0), mr.inflate(6, 6))
        self.screen.blit(mm, mr)

        # mission text and timer
        if m:
            secs = max(0, m.time_left)
            col = SIREN_RED if secs < 10 and int(self.t * 4) % 2 else TEXT
            self.outlined(self.font, f"{m.text}   {int(secs // 60)}:{int(secs % 60):02d}", col,
                          (SCREEN_W // 2, SCREEN_H - 30))

        # speed and car
        mph = abs(self.player.speed) / 4.4
        self.outlined(self.cash_font, f"{mph:3.0f}", TEXT, (SCREEN_W - 70, SCREEN_H - 50), anchor="topright")
        self.outlined(self.small, "MPH", TEXT_DIM, (SCREEN_W - 64, SCREEN_H - 38), anchor="topleft")
        self.outlined(self.small, self.player.kind.upper(), TEXT_DIM, (SCREEN_W - 16, SCREEN_H - 62),
                      anchor="topright")

        # recording indicator for data sessions
        if self.recorder:
            dot = SIREN_RED if int(self.t * 2) % 2 else (120, 30, 30)
            pygame.draw.circle(self.screen, dot, (24, SCREEN_H - 24), 7)
            left = ""
            if self.session_limit:
                s = max(0, self.session_limit - self.session_time)
                left = f"   {int(s // 60)}:{int(s % 60):02d} left"
            self.outlined(self.small, f"REC {self.player_id}  {len(self.recorder.rows)} turns{left}",
                          TEXT, (38, SCREEN_H - 32), anchor="topleft")

        # messages
        for i, (text, col, tl) in enumerate(self.messages):
            self.outlined(self.font, text, col, (SCREEN_W // 2, 110 + i * 26))

    def draw_title(self):
        self.screen.fill((115, 115, 115), special_flags=pygame.BLEND_RGB_MULT)   # darken
        y = SCREEN_H // 2 - 70
        self.outlined(self.big, TITLE, ACCENT, (SCREEN_W // 2, y + math.sin(self.t * 2) * 4), thick=4)
        self.outlined(self.font, "Take jobs.  Steal cars.  Lose the cops.", TEXT, (SCREEN_W // 2, y + 60))
        if int(self.t * 2) % 2 == 0:
            self.outlined(self.font, "Press ENTER to start", CASH, (SCREEN_W // 2, y + 120))
        self.outlined(self.small, "W/S drive   A/D steer   SPACE handbrake   E steal a car   R restart   ESC quit",
                      TEXT_DIM, (SCREEN_W // 2, y + 160))

    def draw_banner(self, title, subtitle, color):
        self.screen.fill((135, 135, 135), special_flags=pygame.BLEND_RGB_MULT)   # darken
        self.outlined(self.big, title, color, (SCREEN_W // 2, SCREEN_H // 2 - 20), thick=4)
        self.outlined(self.font, subtitle, TEXT, (SCREEN_W // 2, SCREEN_H // 2 + 40))

    def outlined(self, font, text, color, pos, anchor="center", thick=2):
        img = font.render(text, True, color)
        out = font.render(text, True, (0, 0, 0))
        rect = img.get_rect(**{anchor: pos})
        for dx in (-thick, 0, thick):
            for dy in (-thick, 0, thick):
                if dx or dy:
                    self.screen.blit(out, rect.move(dx, dy))
        self.screen.blit(img, rect)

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
