"""3-SAT の探索手数が「節の密度」で山になるかを小さな盤で測る。

文献で言われる easy-hard-easy（節が少なければ易しく、多すぎても易しい）を、
変数 n を 6→12 に振りながら素朴なバックトラックの節点数で見る。
節と変数の比（密度）を 2 から 6 まで動かすと、途中に手数の山ができるかを数える。

この実測で測るのは「節点数と秒」だけ。閾値の正確な値や無限極限の話は
**検証対象外**（原典未取得の数値を書かないため、山の位置はこの盤の実測として報告する）。
"""

import argparse
import json
import random
import statistics
import time
from pathlib import Path

RESULTS = Path(__file__).parent / "results" / "sat_threshold_probe.json"


def random_3cnf(n, m, rng):
    """各節が3変数（重複なし）・符号ランダムの 3-CNF."""
    clauses = []
    for _ in range(m):
        vs = rng.sample(range(n), 3)
        clauses.append(tuple((v, rng.random() < 0.5) for v in vs))
    return clauses


def sat_backtrack(n, clauses, node_limit=2_000_000):
    """素朴なバックトラック（単位伝播なし）で SAT 判定し、節点数を返す.

    最初の1つの解が見つかった時点で True を返す。節点は部分代入のノードを1つ数える。
    上限に達した場合は (None, node_limit) を返す（この盤では未判定扱い）。
    """
    nodes = 0

    def rec(idx, assign):
        nonlocal nodes
        nodes += 1
        if nodes > node_limit:
            return None
        undecided = False
        for clause in clauses:
            satisfied = False
            all_false = True
            for v, positive in clause:
                a = assign[v]
                if a is None:
                    all_false = False
                    continue
                lit = a if positive else 1 - a
                if lit:
                    satisfied = True
                    break
            if satisfied:
                continue
            if all_false:
                return False
            undecided = True
        if not undecided:
            return True
        v = idx
        while v < n and assign[v] is not None:
            v += 1
        if v == n:
            return True
        for val in (0, 1):
            assign[v] = val
            got = rec(v + 1, assign)
            assign[v] = None
            if got is True:
                return True
            if got is None:
                return None
        return False

    return rec(0, [None] * n), nodes


def _rng_for(seed, n, ratio):
    return random.Random(seed * 1_000_003 + n * 1009 + round(ratio * 1000))


def probe_threshold(ns, ratios, trials, seed):
    rows = []
    for n in ns:
        for ratio in ratios:
            m = max(1, round(ratio * n))
            rng = _rng_for(seed, n, ratio)
            sats = 0
            nodes_list = []
            start = time.perf_counter()
            for _ in range(trials):
                clauses = random_3cnf(n, m, rng)
                sat, nodes = sat_backtrack(n, clauses)
                if sat is True:
                    sats += 1
                nodes_list.append(nodes)
            secs = time.perf_counter() - start
            rows.append(
                {
                    "n": n,
                    "ratio": ratio,
                    "clauses": m,
                    "trials": trials,
                    "sat_rate": round(sats / trials, 3),
                    "nodes_median": statistics.median(nodes_list),
                    "nodes_max": max(nodes_list),
                    "secs": round(secs, 4),
                }
            )
    # 各 n で節点数中央値が最大の密度（山の位置）
    peaks = {}
    for n in ns:
        sub = [r for r in rows if r["n"] == n]
        peaks[str(n)] = max(sub, key=lambda r: r["nodes_median"])["ratio"]
    return {"ratio_unit": "clauses / variables", "rows": rows, "peak_ratio": peaks}


def main():
    ap = argparse.ArgumentParser(description="3-SAT の探索手数の密度依存を測る")
    ap.add_argument("--seed", type=int, default=20261223)
    ap.add_argument("--ns", default="4,6,8,10,12")
    ap.add_argument("--ratios", default="2,3,4,4.5,5,6")
    ap.add_argument("--trials", type=int, default=60)
    ap.add_argument("--out", default=str(RESULTS))
    args = ap.parse_args()

    ns = [int(x) for x in args.ns.split(",")]
    ratios = [float(x) for x in args.ratios.split(",")]
    payload = probe_threshold(ns, ratios, args.trials, args.seed)
    payload["seed"] = args.seed

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print("== 3-SAT（変数 n・節数/変数の比）==")
    print("n | 密度 | 節数 | SAT率 | 節点中央値 | 節点最大 | 秒")
    for r in payload["rows"]:
        print(
            f"{r['n']} | {r['ratio']} | {r['clauses']} | {r['sat_rate']} | "
            f"{r['nodes_median']} | {r['nodes_max']} | {r['secs']}"
        )
    print("\n山の位置（節点中央値が最大の密度）:",
          ", ".join(f"n={n}: {v}" for n, v in payload["peak_ratio"].items()))
    print(f"\n出力: {out}")


if __name__ == "__main__":
    main()
