"""Checks that the recorder labels turns correctly.
Run from the project folder:  python -m pytest tests"""
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pygame
import main as game_module
from decisions import (DecisionRecorder, EAST, SOUTH, WEST, NORTH, TURNS, FEATURES,
                       relative_turn, snap_direction, intersection_of, intersection_center,
                       open_exits)
from settings import WATER, BLOCK, TILE


def test_relative_turns():
    assert TURNS[relative_turn(EAST, EAST)] == "straight"
    assert TURNS[relative_turn(EAST, SOUTH)] == "right"     # facing east, south is your right
    assert TURNS[relative_turn(EAST, NORTH)] == "left"
    assert TURNS[relative_turn(EAST, WEST)] == "back"
    assert TURNS[relative_turn(NORTH, EAST)] == "right"
    assert TURNS[relative_turn(SOUTH, EAST)] == "left"


def test_snap_direction():
    assert snap_direction((5, 1)) == EAST
    assert snap_direction((-1, -9)) == NORTH


def test_intersection_ids():
    x0, y0 = WATER + 3 * BLOCK, WATER + 2 * BLOCK
    for dx in (0, 1):
        for dy in (0, 1):
            assert intersection_of((x0 + dx, y0 + dy)) == (3, 2)
    assert intersection_of((x0 + 2, y0)) is None        # road, but not an intersection
    assert intersection_of((x0 + 3, y0 + 3)) is None    # inside a block


def _game():
    game_module.COPS_AT_LEVEL[:] = [0] * 6               # no cops: keep the test deterministic
    g = game_module.Game()
    g.state = "playing"
    return g


def _drive_through(g, rec, ij, heading, exit_dir):
    """Teleport the car: approach from `heading`, sit in the middle, leave toward `exit_dir`."""
    c = intersection_center(ij)
    hv = pygame.Vector2({EAST: (1, 0), SOUTH: (0, 1), WEST: (-1, 0), NORTH: (0, -1)}[heading])
    ev = pygame.Vector2({EAST: (1, 0), SOUTH: (0, 1), WEST: (-1, 0), NORTH: (0, -1)}[exit_dir])
    car = g.player
    car.angle = hv.as_polar()[1] * 3.14159265 / 180
    car.speed = 200
    car.pos = c - hv * 2.5 * TILE
    rec.update(g)                       # approaching: not in an intersection yet
    car.pos = c - hv * 0.5 * TILE
    rec.update(g)                       # entered
    car.pos = c + ev * 2.5 * TILE
    rec.update(g)                       # left
    return rec.rows[-1][-1]


def test_recorder_labels_real_turns():
    g = _game()
    rec = DecisionRecorder()
    # an inner intersection with all four exits open, so every case really runs
    ij = next((i, j) for i in range(1, 7) for j in range(1, 7) if len(open_exits(g.city, (i, j))) == 4)
    cases = [(EAST, EAST, "straight"), (EAST, SOUTH, "right"),
             (NORTH, WEST, "left"), (SOUTH, NORTH, "back")]
    for heading, exit_dir, expected in cases:
        assert _drive_through(g, rec, ij, heading, exit_dir) == expected
    assert len(rec.rows) == 4
    assert len(rec.rows[0]) == 3 + len(FEATURES) + 1


def test_path_feature_points_toward_goal():
    """With a job target, exactly one path_* feature is set."""
    g = _game()
    g.missions.start(g.missions.phones[0])
    rec = DecisionRecorder()
    _drive_through(g, rec, (3, 3), EAST, EAST)
    row = dict(zip(["source", "player", "time"] + FEATURES + ["turn"], rec.rows[-1]))
    assert sum(row[f] for f in ("path_straight", "path_right", "path_back", "path_left")) == 1
    assert row["on_job"] == 1
