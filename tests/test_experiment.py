"""Checks the statistics in experiment.py against hand-worked values.
Run from the project folder:  python -m pytest tests"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from experiment import mcnemar, wilson


def _pairs(a_only, b_only, both=5, neither=5):
    """Build right/wrong arrays: a_only turns where only A is right, etc."""
    a = [True] * a_only + [False] * b_only + [True] * both + [False] * neither
    b = [False] * a_only + [True] * b_only + [True] * both + [False] * neither
    return np.array(a), np.array(b)


def test_mcnemar_lopsided():
    # 10 vs 0: chance of that by coin flips = 2 * (1/2)^10
    b, c, p = mcnemar(*_pairs(10, 0))
    assert (b, c) == (10, 0)
    assert abs(p - 2 / 1024) < 1e-12


def test_mcnemar_eight_two():
    # 8 vs 2: p = 2 * (C(10,0) + C(10,1) + C(10,2)) / 2^10 = 2 * 56 / 1024
    assert abs(mcnemar(*_pairs(8, 2))[2] - 112 / 1024) < 1e-12


def test_mcnemar_even_split_is_not_significant():
    assert mcnemar(*_pairs(5, 5))[2] == 1.0


def test_turns_both_right_or_both_wrong_do_not_count():
    assert mcnemar(*_pairs(3, 1, both=100, neither=0))[:2] == (3, 1)


def test_wilson_interval_contains_estimate():
    lo, hi = wilson(0.68, 400)
    assert lo < 0.68 < hi
    assert 0.62 < lo < 0.64 and 0.72 < hi < 0.74
