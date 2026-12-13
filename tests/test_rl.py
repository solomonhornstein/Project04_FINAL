"""Tests for the Q-learning driver.
Run from the project folder:  python -m pytest tests"""
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pygame
import main as game_module
from rl_driver import RLDriver
from decisions import EAST, intersection_center, open_exits
from settings import TILE


def test_no_u_turns_unless_dead_end():
    d = RLDriver()
    #       path, open_s, open_r, open_l, cop, wanted
    assert 2 not in d.valid_actions((0, 1, 1, 1, 4, 0))
    assert d.valid_actions((0, 0, 0, 0, 4, 0)) == [2]
    assert d.valid_actions((0, 1, 0, 1, 4, 0)) == [0, 3]


def test_q_update_moves_toward_reward():
    """One Q-learning step: Q <- Q + alpha * (reward + gamma * best_next - Q)."""
    d = RLDriver(alpha=0.5, gamma=0.9)
    s, s2 = (0, 1, 1, 1, 4, 0), (1, 1, 1, 1, 4, 0)
    d.q[s2] = [2.0, 4.0, 0.0, 1.0]
    d.pending = (s, 0, None, 0, 0, 0)
    d.step_reward = 0.0

    class G:                     # just enough of a game for _close_step
        class missions:
            completed = 0
        cash = 0
    d._close_step(G, s2, terminal_reward=10.0)
    # 0 + 0.5 * (10 + 0.9 * 4 - 0) = 6.8
    assert abs(d.q[s][0] - 6.8) < 1e-9


def test_route_turn_seen_from_before_the_intersection():
    """Deciding 3 tiles early must give the same route turn as from inside."""
    game_module.COPS_AT_LEVEL[:] = [0] * 6
    g = game_module.Game(seed=1)
    g.state = "playing"
    d = RLDriver()
    ij = next((i, j) for i in range(1, 7) for j in range(1, 7) if len(open_exits(g.city, (i, j))) == 4)
    c = intersection_center(ij)
    goal = g.missions.phones[0]
    g.player.pos = c - pygame.Vector2(3 * TILE, 0)          # approaching from the west
    early = d.route_turn(g, ij, EAST, goal)
    g.player.pos = c - pygame.Vector2(0.5 * TILE, 0)        # inside
    inside = d.route_turn(g, ij, EAST, goal)
    assert early == inside
