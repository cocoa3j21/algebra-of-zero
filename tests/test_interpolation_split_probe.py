"""`interpolation_split_probe.py` の検査.

小さな盤で「a=1 の分離計算が直接計算と一致すること」「a=0 の答えを補間で
読み戻せること」「曲線の次数は分離点 1 つでは割れないこと」を固定する。
"""

import random
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from interpolation_split_probe import (  # noqa: E402
    count_direct,
    count_sat,
    count_split,
    group_maps,
    interpolate_at_zero,
    interpolate_polynomial_degree,
    mixed_value,
    random_cnf,
)

GROUPS = [[0, 1, 2], [3, 4, 5]]


def _case(seed, m=4):
    rng = random.Random(seed)
    clauses = random_cnf(6, m, rng)
    clause_group = [rng.randrange(len(GROUPS)) for _ in clauses]
    return clauses, clause_group


def test_split_matches_direct_at_a1():
    for seed in range(5):
        clauses, cg = _case(seed)
        assert count_split(6, clauses, cg, GROUPS) == count_direct(6, clauses, cg, GROUPS, 1)


def test_interpolation_recovers_sat_count():
    for seed in range(5):
        clauses, cg = _case(seed)
        sat = count_sat(6, clauses)
        assert count_direct(6, clauses, cg, GROUPS, 0) == sat
        points = [(a, count_direct(6, clauses, cg, GROUPS, a)) for a in range(1, 3 * 4 + 2)]
        assert interpolate_at_zero(points) == sat


def test_constant_term_is_original_variable():
    """a=0 では置き換えが元の変数そのもの（定数項を元の変数にした条件）."""
    gvar = group_maps(GROUPS)
    for v in range(6):
        for gi in range(len(GROUPS)):
            assert mixed_value(v, gi, [1] * 6, [3, 3], 0, gvar) == 1
            assert mixed_value(v, gi, [0] * 6, [0, 0], 0, gvar) == 0


def test_curve_degree_is_bounded_by_3m_and_sometimes_larger_than_1():
    degrees = []
    for seed in range(5):
        clauses, cg = _case(seed)
        curve = [count_direct(6, clauses, cg, GROUPS, a) for a in range(3 * 4 + 2)]
        degree = interpolate_polynomial_degree([(a, v) for a, v in enumerate(curve)])
        assert 0 <= degree <= 12
        degrees.append(degree)
    # 次数が 1 より大きい盤がある = 分離できる 1 点だけでは曲線を読めない
    assert any(d > 1 for d in degrees)


def test_other_clause_assignment_gives_same_answer():
    clauses, _ = _case(3)
    sat = count_sat(6, clauses)
    for seed in range(4):
        cg = [random.Random(seed).randrange(len(GROUPS)) for _ in clauses]
        points = [(a, count_direct(6, clauses, cg, GROUPS, a)) for a in range(1, 3 * 4 + 2)]
        assert interpolate_at_zero(points) == sat
    assert Fraction(sat).denominator == 1
