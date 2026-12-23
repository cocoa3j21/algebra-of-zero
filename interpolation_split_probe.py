"""補間と「目印で群に分ける」の最小実演（2026-10 の ETH 反証の手筋の縮小版）.

本物は行列と符号で「目印」を作り、番号の次数 R と目印の桁 D を釣り合わせて
準指数にする。ここでは目印を「群の変数の和」1つに縮め、小さな 3-CNF で

  1. 混ぜ具合 a=0 では元の式（答えは素直な #SAT）
  2. a=1 では、他の群の依存が群の和だけになり、群ごとに分けて掛け算できる
  3. a を動かすと答えの曲線になり、番号 0 の値を補間で読み戻せる

の 3 点だけを、実際に数えて確かめる。分離できる点は a=1 の 1 つだけなので、
曲線の次数（節の数に比例）を 1 点で割ることはできない。本物はそこを
「分離できる点を Q 個、次数を R まで」と設計している。ここが数の壁そのもの。
"""

from fractions import Fraction
import itertools
import json
import random
from pathlib import Path

RESULTS = Path(__file__).with_name("results") / "interpolation_split_probe.json"


def clause_satisfaction(clause, values):
    prod = 1
    for v, positive in clause:
        lit = values[v] if positive else 1 - values[v]
        prod *= 1 - lit
    return 1 - prod


def random_cnf(n, m, rng):
    clauses = []
    for _ in range(m):
        vs = rng.sample(range(n), 3)
        clauses.append([(v, rng.random() < 0.5) for v in vs])
    return clauses


def count_sat(n, clauses):
    total = 0
    for bits in itertools.product((0, 1), repeat=n):
        if all(clause_satisfaction(c, bits) == 1 for c in clauses):
            total += 1
    return total


def group_maps(groups):
    gvar = {v: gi for gi, g in enumerate(groups) for v in g}
    return gvar


def mixed_value(v, clause_group, x, group_sum, a, gvar):
    """節の群と違う群の変数だけ、a の重さで群の和へ混ぜる."""
    if gvar[v] == clause_group:
        return x[v]
    return (1 - a) * x[v] + a * group_sum[gvar[v]]


def count_direct(n, clauses, clause_group, groups, a):
    gvar = group_maps(groups)
    total = 0
    for bits in itertools.product((0, 1), repeat=n):
        gsum = [sum(bits[v] for v in g) for g in groups]
        prod = 1
        for ci, clause in enumerate(clauses):
            gi = clause_group[ci]
            vals = {v: mixed_value(v, gi, bits, gsum, a, gvar) for v, _ in clause}
            prod *= clause_satisfaction(clause, vals)
        total += prod
    return total


def count_split(n, clauses, clause_group, groups):
    """a=1 のとき、目印（群の和）を固定して群ごとに掛け算する版."""
    gvar = group_maps(groups)
    ranges = [range(len(g) + 1) for g in groups]
    total = 0
    for ys in itertools.product(*ranges):
        prod = 1
        for gi, g in enumerate(groups):
            sub = [c for ci, c in enumerate(clauses) if clause_group[ci] == gi]
            acc = 0
            for bits in itertools.product((0, 1), repeat=len(g)):
                if sum(bits) != ys[gi]:
                    continue
                vals = dict(zip(g, bits))
                local = 1
                for clause in sub:
                    cvals = {
                        v: (vals[v] if gvar[v] == gi else ys[gvar[v]])
                        for v, _ in clause
                    }
                    local *= clause_satisfaction(clause, cvals)
                acc += local
            prod *= acc
        total += prod
    return total


def interpolate_at_zero(points):
    """(a, H(a)) の列から a=0 の値をラグランジュ補間で読む."""
    total = Fraction(0)
    for i, (xi, yi) in enumerate(points):
        num, den = Fraction(1), Fraction(1)
        for j, (xj, _) in enumerate(points):
            if i == j:
                continue
            num *= -xj
            den *= xi - xj
        total += Fraction(yi) * num / den
    return total


def interpolate_polynomial_degree(points):
    """等間隔の点の列から曲線の次数を有限差分で返す（全部0になる段の1つ前）."""
    assert all((x - points[0][0]) == i * (points[1][0] - points[0][0]) for i, (x, _) in enumerate(points))
    diffs = [Fraction(y) for _, y in points]
    for k in range(len(points)):
        if all(d == 0 for d in diffs):
            return k - 1
        diffs = [diffs[i + 1] - diffs[i] for i in range(len(diffs) - 1)]
    return len(points) - 1


def run_case(n, m, seed, groups):
    rng = random.Random(seed)
    clauses = random_cnf(n, m, rng)
    clause_group = [rng.randrange(len(groups)) for _ in clauses]
    sat = count_sat(n, clauses)
    curve = [count_direct(n, clauses, clause_group, groups, a) for a in range(0, 3 * m + 2)]
    # 補間の点は a=1 以降だけを使う（a=0 は答えそのものなので使わない）
    points = [(a, curve[a]) for a in range(1, 3 * m + 2)]
    recovered = interpolate_at_zero(points)
    split_at_1 = count_split(n, clauses, clause_group, groups)
    direct_at_1 = curve[1]
    degree = interpolate_polynomial_degree(
        [(a, curve[a]) for a in range(3 * m + 2)]
    )
    return {
        "n": n,
        "m": m,
        "seed": seed,
        "sat": sat,
        "h0_direct": curve[0],
        "h1_direct": direct_at_1,
        "h1_split": split_at_1,
        "split_matches_direct": split_at_1 == direct_at_1,
        "interpolated_at_zero": int(recovered) if recovered.denominator == 1 else str(recovered),
        "interpolation_matches_sat": recovered == sat,
        "curve_degree": degree,
        "separable_points": 1,
    }


def main():
    groups = [[0, 1, 2], [3, 4, 5]]
    rows = [run_case(6, 4, seed, groups) for seed in range(3)]
    print("補間と分離の最小実演（n=6, m=4, 2群 3+3, 各 seed）")
    print("seed | #SAT | H(0)直接 | H(1)直接 | H(1)分割 | 補間のH(0) | 曲線の次数 | 分離できる点")
    for r in rows:
        print(
            f"{r['seed']} | {r['sat']} | {r['h0_direct']} | {r['h1_direct']} | "
            f"{r['h1_split']} | {r['interpolated_at_zero']} | {r['curve_degree']} | {r['separable_points']}"
        )
    print()
    print("読み方: H(1) は分割版と直接版が一致したか:",
          [r["split_matches_direct"] for r in rows])
    print("補間で a=0 に戻ったか:", [r["interpolation_matches_sat"] for r in rows])
    print("曲線の次数（この盤では約 3×節数）:", [r["curve_degree"] for r in rows])
    print("分離できる点は a=1 の 1 つだけ。次数 d の曲線を 1 点で割ることはできない。")
    RESULTS.parent.mkdir(exist_ok=True)
    RESULTS.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
