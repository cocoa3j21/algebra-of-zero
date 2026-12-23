"""`sat_threshold_probe.py` の検査.

3-SAT の素朴なバックトラックについて、UNSAT の検出・SAT の検出・
節点の上限・再現性・密度による差の構造を固定する。
"""

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sat_threshold_probe import (  # noqa: E402
    probe_threshold,
    random_3cnf,
    sat_backtrack,
)


def test_all_eight_clauses_are_unsat():
    # 各代入を1つずつ潰す8節 → どの代入も必ず1節を満たさない
    clauses = []
    for bits in range(8):
        clause = []
        for v in range(3):
            a = (bits >> v) & 1
            clause.append((v, a == 0))
        clauses.append(tuple(clause))
    sat, nodes = sat_backtrack(3, clauses)
    assert sat is False
    assert nodes > 0


def test_trivial_clause_is_sat():
    clauses = [((0, True), (1, True), (2, True))]
    sat, nodes = sat_backtrack(3, clauses)
    assert sat is True
    assert 1 <= nodes <= 2**4


def test_nodes_bounded_by_search_tree():
    rng = random.Random(7)
    for _ in range(5):
        clauses = random_3cnf(6, 20, rng)
        sat, nodes = sat_backtrack(6, clauses)
        assert sat in (True, False)
        assert 1 <= nodes <= 2**7


def test_same_seed_same_formula():
    rng_a = random.Random(123)
    rng_b = random.Random(123)
    assert random_3cnf(8, 24, rng_a) == random_3cnf(8, 24, rng_b)


def test_probe_reports_lower_sat_rate_at_high_density():
    out = probe_threshold([6], [1.0, 8.0], 10, 5)
    rows = out["rows"]
    assert len(rows) == 2
    low, high = rows
    assert low["ratio"] == 1.0 and high["ratio"] == 8.0
    assert low["sat_rate"] >= high["sat_rate"]
    assert low["nodes_median"] >= 0 and high["nodes_median"] >= 0
    assert set(out["peak_ratio"].keys()) == {"6"}
