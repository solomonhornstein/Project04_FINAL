"""Tests for the car-switch escape and the chop shops.
Run from the project folder:  python -m pytest tests"""
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pygame
import main as game_module
from police import Cop
from settings import CAR_PRICES, SIDEWALK, CHOP_SHOPS


def _game():
    g = game_module.Game(seed=1)
    g.state = "playing"
    g.cops.clear()
    return g


def _next_to_parked(g, kind=None):
    car = next(c for c in g.parked if kind is None or c.kind == kind)
    g.player.pos = car.pos + pygame.Vector2(0, 30)
    g.player.speed = 0
    return car


def test_stealing_gets_one_star():
    g = _game()
    _next_to_parked(g)
    g.try_steal()
    assert g.wanted == 1


def test_unseen_car_switch_drops_to_one_star():
    g = _game()
    g.wanted = 3
    target = _next_to_parked(g)
    kind = target.kind
    g.try_steal()
    assert g.player.kind == kind
    assert g.wanted == 1


def test_crew_pickup_means_three_stars():
    g = _game()
    for event, value in [("heat", 3)]:
        g.raise_wanted(value, "test")
    assert g.wanted == 3
    g.raise_wanted(3, "test")          # never lowers or stacks
    assert g.wanted == 3


def test_job_pay():
    g = _game()
    pay = {}
    for _ in range(40):
        g.missions.active = None
        g.missions.start(g.missions.phones[0])
        pay[g.missions.active.kind] = g.missions.active.reward
    assert pay == {"rush": 500, "delivery": 1000, "getaway": 3000}


def test_start_and_respawn_in_a_beater():
    g = _game()
    assert g.player.kind == "beater"
    g.player.set_kind("sports")
    g.respawn()
    assert g.player.kind == "beater"


def test_stealing_in_front_of_a_cop_is_two_stars():
    g = _game()
    _next_to_parked(g)
    cop = Cop(g.city.nearest_road(g.player.cell), g.rng)
    cop.car.pos = g.player.pos + pygame.Vector2(60, 0)
    g.cops.append(cop)
    assert cop.sees(g.city, g.player, 330)
    g.try_steal()
    assert g.wanted == 2


def test_shops_exist_on_sidewalks_away_from_phones():
    g = _game()
    assert len(g.shops) == CHOP_SHOPS
    for s in g.shops:
        assert g.city.tile(s) == SIDEWALK
        assert all(abs(s[0] - p[0]) + abs(s[1] - p[1]) >= 4 for p in g.missions.phones)


def test_selling_pays_and_gives_a_beater():
    g = _game()
    g.player.set_kind("sports")
    g.player.pos = g.city.center(g.shops[0])
    assert g.near_shop()
    cash = g.cash
    g.sell_car()
    assert g.cash == cash + CAR_PRICES["sports"]
    assert g.player.kind == "beater"
    g.sell_car()                          # a beater is worthless
    assert g.cash == cash + CAR_PRICES["sports"]


def test_no_sales_while_wanted():
    g = _game()
    g.player.set_kind("van")
    g.player.pos = g.city.center(g.shops[0])
    g.wanted = 1
    cash = g.cash
    g.sell_car()
    assert g.cash == cash and g.player.kind == "van"
