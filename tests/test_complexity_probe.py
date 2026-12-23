"""`complexity_probe.py` の物差し自体の検査.

測った数字を書く前に、セル数を数える関数が正しく最適解を返すこと、
数独の「唯一解」判定が本当に唯一であることを確認する。
"""

import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from complexity_probe import (  # noqa: E402
    assign_bruteforce,
    assign_subset_dp,
    count_solutions,
    knapsack_rounded,
    knapsack_value_dp,
    knapsack_weight_dp,
    largest_n_with_work,
    make_solution,
    minimize_puzzle,
    probe_scale,
)

WEIGHTS = [2, 3, 4, 5]
VALUES = [3, 4, 5, 6]
CAPACITY = 5


def test_value_dp_known_small_case():
    # (2,3)+(3,4) が重み5で価値7、単品の (5,6) より良い。
    assert knapsack_value_dp(WEIGHTS, VALUES, CAPACITY)[0] == 7


def test_weight_dp_matches_value_dp():
    assert knapsack_weight_dp(WEIGHTS, VALUES, CAPACITY)[0] == 7


def test_rounded_never_exceeds_exact_and_stays_close():
    for seed in range(12):
        rng = random.Random(seed)
        weights = [rng.randint(1, 12) for _ in range(10)]
        values = [rng.randint(1, 500) for _ in range(10)]
        capacity = sum(weights) // 2
        exact = knapsack_weight_dp(weights, values, capacity)[0]
        approx = knapsack_rounded(weights, values, capacity, eps=0.1)[0]
        assert approx <= exact
        if exact:
            assert approx / exact >= 0.9


def test_sudoku_solution_is_valid():
    """4×4 / 6×6 / 9×9 の解盤が縦・横・箱のいずれも全値を含むこと."""
    for rows, cols in [(2, 2), (2, 3), (3, 3)]:
        size = rows * cols
        grid = make_solution(rows, cols, random.Random(7))
        assert grid is not None
        assert sorted(grid) == sorted(list(range(1, size + 1)) * size)
        for i in range(size):
            row = [grid[i * size + c] for c in range(size)]
            col = [grid[r * size + i] for r in range(size)]
            assert sorted(row) == list(range(1, size + 1)), f"{size}x{size} 行 {i}"
            assert sorted(col) == list(range(1, size + 1)), f"{size}x{size} 列 {i}"
        for br in range(size // rows):
            for bc in range(size // cols):
                box = [
                    grid[(br * rows + r) * size + (bc * cols + c)]
                    for r in range(rows)
                    for c in range(cols)
                ]
                assert sorted(box) == list(range(1, size + 1)), f"{size}x{size} 箱 {br},{bc}"
        # 解盤そのものは唯一解
        assert count_solutions(grid, rows, cols, cap=2)[0] == 1


def test_count_solutions_flags_contradiction():
    grid = make_solution(2, 2, random.Random(3))
    assert count_solutions(grid, 2, 2)[0] == 1
    # 1段目に同じ値を2つ並べると解は消える（手がかり側の矛盾を検査している）
    broken = list(grid)
    broken[0] = broken[3]
    assert count_solutions(broken, 2, 2)[0] == 0


def test_large_board_generation_is_fast():
    """9×9 の解盤作りが探索で詰まらないこと（敷式＋shuffle へ替えた根拠）."""
    for seed in range(6):
        start = time.perf_counter()
        grid = make_solution(3, 3, random.Random(seed))
        assert time.perf_counter() - start < 0.5
        assert count_solutions(grid, 3, 3, cap=2)[0] == 1


def test_empty_board_has_many_solutions():
    grid = [0] * 16
    assert count_solutions(grid, 2, 2, cap=2)[0] == 2


def test_minimized_puzzle_is_really_unique():
    rng = random.Random(11)
    for _ in range(4):
        sol = make_solution(2, 2, rng)
        result = minimize_puzzle(sol, 2, 2, rng, node_budget=200_000)
        assert result["timeouts"] == 0
        assert 1 <= result["clues"] < 16
        # 削り上がった盤を数え直して、本当に唯一解か確かめる
        assert count_solutions(result["grid"], 2, 2, cap=2)[0] == 1
        assert sum(1 for v in result["grid"] if v) == result["clues"]
        # 削り残した手に本来の値を戻しても解は一意のまま（＝手の置き方は正しい）
        empties = [i for i, v in enumerate(result["grid"]) if not v]
        probe = list(result["grid"])
        probe[empties[0]] = sol[empties[0]]
        assert count_solutions(probe, 2, 2, cap=2)[0] == 1


def test_minimized_puzzle_is_single_removal_minimal():
    """削り止めた盤は、残り手を1本抜いても唯一解に戻らないはず（飽和の確認）."""
    rng = random.Random(23)
    sol = make_solution(2, 2, rng)
    result = minimize_puzzle(sol, 2, 2, rng, node_budget=200_000)
    grid = result["grid"]
    assert count_solutions(grid, 2, 2, cap=2)[0] == 1
    for i, v in enumerate(grid):
        if not v:
            continue
        probe = list(grid)
        probe[i] = 0
        assert count_solutions(probe, 2, 2, cap=2)[0] != 1, f"手 {i} はまだ削れた"


def test_largest_n_with_work_is_exact_boundary():
    assert largest_n_with_work(lambda k: k * k, 50) == 7
    assert largest_n_with_work(lambda k: k * k, 64) == 8
    assert largest_n_with_work(lambda k: k * k, 0) == 0


def test_probe_scale_reports_measured_boundary():
    """境界は予測だけで終わらせず、実測の秒数を予算以内に持っていること."""
    result = probe_scale([0.5], 991, names=("予定組/部分集合の表",))
    assert len(result["rows"]) == 1
    row = result["rows"][0]
    assert row["calib_cells_per_sec"] > 0
    assert row["calib_secs"] > 0
    b = row["budgets"][0]
    assert b["gave_up"] is False
    assert b["largest_n"] is not None and b["largest_n"] >= 1
    assert b["secs_at_n"] is not None and b["secs_at_n"] <= 0.5
    assert b["next"]["n"] == b["largest_n"] + 1
    assert b["work_at_n"] > 0


def test_probe_scale_survives_a_huge_prediction():
    """順列の総当たりは次の盤が膨大でも待ち伏せしない（縮めるか実行を避ける）."""
    result = probe_scale([0.4], 7, names=("予定組/順列の総当たり",))
    b = result["rows"][0]["budgets"][0]
    assert b["largest_n"] is not None and 1 <= b["largest_n"] <= 12
    assert b["secs_at_n"] <= 0.4
    if b["next"]["skipped"]:
        assert b["next"]["secs"] is None


def test_probe_scale_covers_four_faces_within_budget():
    """4つの顔をまとめて走らせても、記録された実測秒は全て予算以内にあること."""
    result = probe_scale([0.1], 20261223)
    assert len(result["rows"]) == 4
    for row in result["rows"]:
        for b in row["budgets"]:
            assert b["gave_up"] is False, row["face"]
            assert b["largest_n"] is not None, row["face"]
            assert b["secs_at_n"] <= 0.1, row["face"]


def test_subset_dp_matches_bruteforce():
    rng = random.Random(5)
    for n in range(1, 7):
        cost = [[rng.randint(1, 100) for _ in range(n)] for _ in range(n)]
        assert assign_subset_dp(cost)[0] == assign_bruteforce(cost)[0]


def test_assignment_counts_match_factorial():
    total = assign_bruteforce([[1]])[1]
    assert total == 1
    assert assign_bruteforce([[1, 2], [3, 4]])[1] == 2
    assert assign_bruteforce([[i + j for j in range(4)] for i in range(4)])[1] == 24
