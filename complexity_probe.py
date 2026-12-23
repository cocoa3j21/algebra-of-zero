"""数字で壊れる問題と、形で壊れる問題を、手持ちの3つの顔で実測する。

比喩で言う「買い物」「数独」「予定組」に、それぞれ測れる量を1つずつ対応させた。
新規な定理ではなく、**自分のワークスペースに既に住んでいる顔を、一回り大きくして
何が壊れるか見る**作業。`division_systems.py` が体系を跨いで壊れ方を並べたのと同じ型。

測るのは 3 本。

1. **買い物（ナップサック）**：金額の桁を 1→5 に振る。価値で作る表は桁で壊れ、
   丸めた表は桁にほぼ従わない（少しだけ損をする）。同じ盤で重みの桁を振ると
   重み側の表が壊れる。＝**数字型は「丸めて元に戻せる」**
2. **数独**：手がかりを削って唯一解が消える境を見る。盤を 4×4→6×6→9×9 に広げると
   必要な手がかりと探索手数が増える。捨てる対象が無いので丸めようがない。
   ＝**形型は「丸められない」**
3. **予定組（割当）**：n人n仕事を「順列の総当たり」と「部分集合の表計算」で比べる。
   人数を1人増やすと総当たりは n 倍、表計算は 2 倍。＝**壊れ方の形が違う**
4. **境界**：この端末で「1秒以内（と0.1秒以内）に厳密に解ける最大の盤」を4つの顔で測る。
   速い機械でも壊れ方は変わらないので、**速さの話は盤の大きさの壁に書き直して**残す

FPTAS の誤差評価、数独の 17 手がかり下限、クラス NC など既知の定理は**検証対象外**。
ここで測るのは実装が踏んだセル数・手がかり数・秒数だけ。比喩と正式名称の対応は
`hypotheses/shape-vs-digits.md` に置く。
"""

import argparse
import json
import math
import random
import time
from itertools import permutations
from pathlib import Path

# ---------------------------------------------------------------- 共通


def timed(fn):
    """返り値と、その関数が踏んだセル数ではない素朴な実測秒."""
    start = time.perf_counter()
    out = fn()
    return out, time.perf_counter() - start


# ------------------------------------------------- 1. 買い物（ナップサック）


def knapsack_value_dp(weights, values, capacity):
    """価値の合計幅で表を作る厳密計算。返り値: (最適価値, セル数)."""
    total = sum(values)
    cells = (len(values) + 1) * (total + 1)
    inf = float("inf")
    best = [inf] * (total + 1)
    best[0] = 0
    for w, v in zip(weights, values):
        for t in range(total, v - 1, -1):
            prev = best[t - v]
            if prev + w < best[t]:
                best[t] = prev + w
    for t in range(total, -1, -1):
        if best[t] <= capacity:
            return t, cells
    return 0, cells


def knapsack_weight_dp(weights, values, capacity):
    """容量幅で表を作る厳密計算。返り値: (最適価値, セル数)."""
    cells = (len(weights) + 1) * (capacity + 1)
    dp = [0] * (capacity + 1)
    for w, v in zip(weights, values):
        for c in range(capacity, w - 1, -1):
            cand = dp[c - w] + v
            if cand > dp[c]:
                dp[c] = cand
    return dp[capacity], cells


def knapsack_rounded(weights, values, capacity, eps=0.1):
    """価値を丸めて表を作り、選んだ中身を本来の金額で評価し直す.

    返り値: (本来の合計価値, 丸めた表のセル数, 選んだ個数).
    """
    n = len(values)
    scale = max(values) * eps / n
    if scale <= 0:
        scale = 1.0
    rounded = [max(1, int(v / scale + 0.5)) for v in values]
    total = sum(rounded)
    inf = float("inf")
    best = [inf] * (total + 1)
    keep = [[False] * (total + 1) for _ in range(n)]
    best[0] = 0
    for i, (w, v) in enumerate(zip(weights, rounded)):
        for t in range(total, v - 1, -1):
            if best[t - v] + w < best[t]:
                best[t] = best[t - v] + w
                keep[i][t] = True
    t = total
    while t >= 0 and best[t] > capacity:
        t -= 1
    chosen = []
    if t >= 0:
        for i in range(n - 1, -1, -1):
            if keep[i][t]:
                chosen.append(i)
                t -= rounded[i]
    cells = (n + 1) * (total + 1)
    return sum(values[i] for i in chosen), cells, len(chosen)


def probe_digits(n, digits, eps, rng):
    """金額の桁だけを振る。価値表のセル数と秒数が桁に比例して膨らむかを見る.

    厳密な最適値は重み側の表（価値の桁に依存しない）で取っておき、丸めた表の
    損を比べる基準にする。容量の締まり方でも損が変わるので2通り振る。
    """
    weights = [rng.randint(1, 12) for _ in range(n)]
    blocks = []
    for fraction in (0.5, 0.3):
        capacity = max(1, int(sum(weights) * fraction))
        rows = []
        for d in digits:
            values = [rng.randint(1, 10 ** d) for _ in range(n)]
            reference = knapsack_weight_dp(weights, values, capacity)[0]
            (exact_value, exact_cells), exact_secs = timed(
                lambda: knapsack_value_dp(weights, values, capacity)
            )
            (approx_value, approx_cells, picked), approx_secs = timed(
                lambda: knapsack_rounded(weights, values, capacity, eps)
            )
            rows.append(
                {
                    "digits": d,
                    "sum_values": sum(values),
                    "reference_value": reference,
                    "exact_value": exact_value,
                    "exact_cells": exact_cells,
                    "exact_secs": round(exact_secs, 4),
                    "approx_cells": approx_cells,
                    "approx_secs": round(approx_secs, 4),
                    "approx_ratio": round(approx_value / reference, 4) if reference else 1.0,
                    "items_picked": picked,
                }
            )
        blocks.append({"capacity": capacity, "fill": fraction, "rows": rows})
    return {"kind": "value_digits", "n": n, "eps": eps, "blocks": blocks}


def probe_capacity_digits(n, digits, rng):
    """同じ盤で重み（＝容量）の桁だけを振る。価値を丸めてもこれは消えない."""
    rows = []
    for d in digits:
        weights = [rng.randint(1, 10 ** d) for _ in range(n)]
        values = [rng.randint(1, 50) for _ in range(n)]
        capacity = sum(weights) // 2
        _, cells = knapsack_weight_dp(weights, values, capacity)
        rows.append({"digits": d, "capacity": capacity, "weight_dp_cells": cells})
    return {"kind": "weight_digits", "n": n, "rows": rows}


# ------------------------------------------------------------ 2. 数独


def make_solution(rows, cols, rng):
    """制約を満たす盤を1枚作る. 盤の縦横マス数は rows*cols.

    探索で作ると 9×9 で詰まる（ランダム順の後埋めは袋行きが多い）ので、
    定石の敷式に 数字の付け替え・段の入れ替え・段内の行入れ替え・同じく列 を掛ける。
    いずれも箱の区切りを保つので妥当性は保存される。
    """
    size = rows * cols
    base = [0] * (size * size)
    for r in range(size):
        for c in range(size):
            base[r * size + c] = (cols * (r % rows) + (r // rows) + c) % size + 1
    digits = list(range(1, size + 1))
    rng.shuffle(digits)
    grid = [digits[v - 1] for v in base]
    row_perm = []
    bands = list(range(size // rows))
    rng.shuffle(bands)
    for band in bands:
        idx = list(range(band * rows, band * rows + rows))
        rng.shuffle(idx)
        row_perm.extend(idx)
    col_perm = []
    stacks = list(range(size // cols))
    rng.shuffle(stacks)
    for stack in stacks:
        idx = list(range(stack * cols, stack * cols + cols))
        rng.shuffle(idx)
        col_perm.extend(idx)
    out = [0] * (size * size)
    for r in range(size):
        for c in range(size):
            out[r * size + c] = grid[row_perm[r] * size + col_perm[c]]
    return out


def count_solutions(grid, rows, cols, cap=2, node_budget=400_000):
    """解の個数を cap まで数える. 返り値: (個数, 節点数, 予算超限).

    手がかり自体に重複があれば個数は 0。予算を超えた場合は 3つ目を True で返す
    （＝その回は唯一解を**判定できなかった**ので、削り側は手を戻す）。
    """
    size = rows * cols
    full = (1 << size) - 1
    used_r = [0] * size
    used_c = [0] * size
    used_b = [0] * size
    empty = []
    invalid = False
    for r in range(size):
        for c in range(size):
            v = grid[r * size + c]
            if v:
                b = (r // rows) * (size // cols) + (c // cols)
                m = 1 << (v - 1)
                # 手がかり自体に矛盾（同じ値の重複）があれば解なしと数える
                if used_r[r] & m or used_c[c] & m or used_b[b] & m:
                    invalid = True
                used_r[r] |= m
                used_c[c] |= m
                used_b[b] |= m
            else:
                empty.append((r, c))
    if invalid:
        return 0, 0, False
    state = {"nodes": 0, "stop": False}

    def rec(rem):
        state["nodes"] += 1
        if state["nodes"] > node_budget:
            state["stop"] = True
            return 0
        if not rem:
            return 1
        best_i, best_cand, best_cnt = -1, 0, 99
        for i, (r, c) in enumerate(rem):
            b = (r // rows) * (size // cols) + (c // cols)
            cand = full & ~(used_r[r] | used_c[c] | used_b[b])
            cnt = bin(cand).count("1")
            if cnt < best_cnt:
                best_i, best_cand, best_cnt = i, cand, cnt
                if cnt <= 1:
                    break
        if best_cnt == 0:
            return 0
        r, c = rem[best_i]
        b = (r // rows) * (size // cols) + (c // cols)
        rest = rem[:best_i] + rem[best_i + 1:]
        found = 0
        cand = best_cand
        bit = 0
        while cand:
            if cand & 1:
                m = 1 << bit
                used_r[r] |= m
                used_c[c] |= m
                used_b[b] |= m
                found += rec(rest)
                used_r[r] &= ~m
                used_c[c] &= ~m
                used_b[b] &= ~m
                if found >= cap or state["stop"]:
                    return found
            cand >>= 1
            bit += 1
        return found

    total = rec(tuple(empty))
    return total, state["nodes"], state["stop"]


def minimize_puzzle(solution, rows, cols, rng, node_budget):
    """ランダム順に手を削り、唯一解が消えるところまで進める."""
    grid = list(solution)
    order = list(range(len(grid)))
    rng.shuffle(order)
    removed = 0
    timeouts = 0
    for i in order:
        keep = grid[i]
        grid[i] = 0
        count, _, stop = count_solutions(grid, rows, cols, cap=2, node_budget=node_budget)
        if stop:
            grid[i] = keep
            timeouts += 1
        elif count == 1:
            removed += 1
        else:
            grid[i] = keep
    _, nodes, _ = count_solutions(grid, rows, cols, cap=2, node_budget=node_budget)
    size = rows * cols
    clues = size * size - removed
    return {
        "board": f"{size}x{size}",
        "grid": grid,
        "clues": clues,
        "removed": removed,
        "clue_ratio": round(clues / (size * size), 3),
        "solve_nodes": nodes,
        "timeouts": timeouts,
    }


def probe_sudoku(shapes, trials, seed, node_budget):
    out = []
    for si, (rows, cols) in enumerate(shapes):
        rng = random.Random(seed + si * 101)
        trials_out = []
        for _ in range(trials):
            sol = make_solution(rows, cols, rng)
            trials_out.append(minimize_puzzle(sol, rows, cols, rng, node_budget))
        cells = (rows * cols) ** 2
        clues = sorted(t["clues"] for t in trials_out)
        nodes = sorted(t["solve_nodes"] for t in trials_out)
        out.append(
            {
                "board": f"{rows * cols}x{rows * cols}",
                "cells": cells,
                "trials": trials,
                "clues_min": clues[0],
                "clues_median": clues[len(clues) // 2],
                "clues_max": clues[-1],
                "clue_ratio_median": round(clues[len(clues) // 2] / cells, 3),
                "nodes_median": nodes[len(nodes) // 2],
                "nodes_max": nodes[-1],
                "timeouts": sum(t["timeouts"] for t in trials_out),
            }
        )
    return {"kind": "sudoku", "rows": out}


# ------------------------------------------------------- 3. 予定組（割当）


def assign_bruteforce(cost):
    """全順序を数え上げる. 本数は n!."""
    n = len(cost)
    best = float("inf")
    count = 0
    for perm in permutations(range(n)):
        count += 1
        total = sum(cost[i][perm[i]] for i in range(n))
        if total < best:
            best = total
    return best, count


def assign_subset_dp(cost):
    """人を固定順、仕事を部分集合で覚える表計算. 状態数は n*2**n."""
    n = len(cost)
    inf = float("inf")
    dp = [inf] * (1 << n)
    dp[0] = 0
    states = 0
    for mask in range(1 << n):
        i = bin(mask).count("1")
        if i >= n or dp[mask] == inf:
            continue
        base = dp[mask]
        for j in range(n):
            if mask >> j & 1:
                continue
            nxt = mask | (1 << j)
            cand = base + cost[i][j]
            states += 1
            if cand < dp[nxt]:
                dp[nxt] = cand
    return dp[(1 << n) - 1], states


def probe_assignment(n_max_brute, n_max_dp, seed):
    rng = random.Random(seed)
    brute = []
    for n in range(1, n_max_brute + 1):
        cost = [[rng.randint(1, 100) for _ in range(n)] for _ in range(n)]
        (best, count), secs = timed(lambda: assign_bruteforce(cost))
        brute.append({"n": n, "permutations": count, "best": best, "secs": round(secs, 5)})
    dp = []
    for n in range(1, n_max_dp + 1):
        cost = [[rng.randint(1, 100) for _ in range(n)] for _ in range(n)]
        (best, states), secs = timed(lambda: assign_subset_dp(cost))
        dp.append({"n": n, "states": states, "best": best, "secs": round(secs, 5)})
    return {"kind": "assignment", "bruteforce": brute, "subset_dp": dp}


# ------------------------------------------------------------ 境界の節


def _make_knapsack(n, rng, value_digits=3):
    weights = [rng.randint(1, 12) for _ in range(n)]
    values = [rng.randint(1, 10 ** value_digits) for _ in range(n)]
    return weights, values, max(1, sum(weights) // 2)


def _make_cost(n, rng):
    return [[rng.randint(1, 100) for _ in range(n)] for _ in range(n)]


def faces():
    """4つの顔。work は走らせる前に分かるマス目数（＝予測に使い、当てずっぽうの実行を避ける）."""
    return [
        {
            "face": "買い物/棚幅の表",
            "make": lambda n, rng: _make_knapsack(n, rng),
            "work": lambda inst: (len(inst[0]) + 1) * (inst[2] + 1),
            "run": lambda inst: knapsack_weight_dp(inst[0], inst[1], inst[2]),
        },
        {
            "face": "買い物/金額の表",
            "make": lambda n, rng: _make_knapsack(n, rng),
            "work": lambda inst: (len(inst[0]) + 1) * (sum(inst[1]) + 1),
            "run": lambda inst: knapsack_value_dp(inst[0], inst[1], inst[2]),
        },
        {
            "face": "予定組/部分集合の表",
            "make": lambda n, rng: _make_cost(n, rng),
            "work": lambda inst: len(inst[0]) * (2 ** len(inst[0])),
            "run": lambda inst: assign_subset_dp(inst),
        },
        {
            "face": "予定組/順列の総当たり",
            "make": lambda n, rng: _make_cost(n, rng),
            "work": lambda inst: math.factorial(len(inst)),
            "run": lambda inst: assign_bruteforce(inst),
        },
    ]


def largest_n_with_work(work_of, allowed, n_max=2_000_000):
    """work(n) ≤ allowed を保つ最大の n（work は単調increasing前提の二分探索）."""
    if work_of(1) > allowed:
        return 0
    lo, hi = 1, 1
    while hi < n_max and work_of(hi * 2) <= allowed:
        hi *= 2
    hi = min(hi * 2, n_max)
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if work_of(mid) <= allowed:
            lo = mid
        else:
            hi = mid
    return lo


def probe_scale(budgets, seed, names=None, calib_n=3):
    """「この端末で何秒以内に収まる最大の盤」を実測する。

    盤の大きさは work(n)（走らせる前に分かるマス目数）で予測し、予測が予算を
    超えていれば**走らせる前に**盤を縮める。縮み回数を残すので、予測がどれだけ
    楽観だったかも分かる。境界の次の盤は、予測が予算の12倍以内に収まる場合だけ
    実行して秒を残す（「n では一瞬、n+1 では壊れる」を数字で揃えるため）。
    """
    rows = []
    for spec in faces():
        if names and spec["face"] not in names:
            continue
        row = {"face": spec["face"], "budgets": []}
        rng = random.Random(seed + 17)
        # 速度較正は、呼び出し固定費が見えるほど小さい盤だと楽観的にずれる。
        # 盤を2倍ずつ上げて、少なくとも 0.03 秒かかる点まで狙う。ただし指数的に
        # 膨らむ顔（順列）では倍々が数万分の1秒から数時間に跳ねるので、
        # 前回の実測から予測して 0.3 秒を超えそうならそこまでにしておく。
        n, calib_secs, calib_work, calib_measured = calib_n, 0.0, 0, 0
        for _ in range(9):
            inst = spec["make"](n, rng)
            w = spec["work"](inst)
            if calib_work and w * calib_secs / calib_work > 0.3:
                break
            _, calib_secs = timed(lambda i=inst: spec["run"](i))
            calib_work = w
            calib_measured = n
            if calib_secs >= 0.03 or n >= 4096:
                break
            n *= 2
        rate = calib_work / max(calib_secs, 1e-9)
        row["calib_n"] = calib_measured
        row["calib_secs"] = round(calib_secs, 5)
        row["calib_cells_per_sec"] = round(rate)

        def inst_of(n, sp=spec):
            return sp["make"](n, random.Random(seed * 1000 + n))

        for budget in budgets:
            allowed = rate * budget
            n = max(1, largest_n_with_work(lambda k: spec["work"](inst_of(k)), allowed))
            row_pred = n
            secs = None
            shrinks = 0
            gave_up = False
            while shrinks <= 10 and n >= 1:
                w = spec["work"](inst_of(n))
                if w > allowed:
                    # 予測が予算を超えている。走らせて待たずに、盤を縮めてから測る
                    shrinks += 1
                    n = max(1, int(n * (allowed / w) ** 0.6) - 1)
                    continue
                _, s = timed(lambda c=n: spec["run"](inst_of(c)))
                if s <= budget:
                    secs = s
                    break
                if s > 20 * budget:
                    gave_up = True  # rate が甘く、縮めるより一旦諦める方が早い
                    break
                # 予測が楽観（rate が実測より速い）だった。実際の手応えで縮め直す
                shrinks += 1
                n = max(1, int(n * (budget / s) ** 0.55) - 1)
            nxt = {"n": n + 1, "secs": None, "skipped": True}
            if secs is not None and spec["work"](inst_of(n + 1)) <= 12 * allowed:
                _, s = timed(lambda: spec["run"](inst_of(n + 1)))
                nxt = {"n": n + 1, "secs": round(s, 4), "skipped": False}
            row["budgets"].append(
                {
                    "budget": budget,
                    "largest_n": n if secs is not None else None,
                    "predicted_n": row_pred,
                    "shrinks": shrinks,
                    "gave_up": gave_up,
                    "secs_at_n": round(secs, 4) if secs is not None else None,
                    "work_at_n": spec["work"](inst_of(n)),
                    "next": nxt,
                }
            )
        rows.append(row)
    return {"kind": "scale", "rows": rows}


# ---------------------------------------------------------------- 入口


def main():
    ap = argparse.ArgumentParser(description="数字型と形型の壊れ方の実測")
    ap.add_argument("--seed", type=int, default=20261223)
    ap.add_argument("--knapsack-items", type=int, default=16)
    ap.add_argument("--value-digits", default="1,2,3,4,5")
    ap.add_argument("--weight-digits", default="1,2,3,4")
    ap.add_argument("--eps", type=float, default=0.1)
    ap.add_argument("--sudoku-trials", type=int, default=8)
    ap.add_argument("--node-budget", type=int, default=400_000)
    ap.add_argument("--brute-max", type=int, default=8)
    ap.add_argument("--dp-max", type=int, default=14)
    ap.add_argument("--scale-budgets", default="0.1,1.0")
    ap.add_argument("--out", default=str(Path(__file__).parent / "results" / "complexity_probe.json"))
    args = ap.parse_args()

    vd = [int(x) for x in args.value_digits.split(",")]
    wd = [int(x) for x in args.weight_digits.split(",")]
    shapes = [(2, 2), (2, 3), (3, 3)]

    rng = random.Random(args.seed)
    payload = {
        "seed": args.seed,
        "digits": probe_digits(args.knapsack_items, vd, args.eps, rng),
        "capacity_digits": probe_capacity_digits(args.knapsack_items, wd, rng),
        "sudoku": probe_sudoku(shapes, args.sudoku_trials, args.seed, args.node_budget),
        "assignment": probe_assignment(args.brute_max, args.dp_max, args.seed),
        "scale": probe_scale(
            [float(x) for x in args.scale_budgets.split(",")], args.seed
        ),
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print("== 1. 買い物（金額の桁だけを振る）==")
    print(f"品数 n={payload['digits']['n']}  丸め幅 eps={args.eps}")
    for block in payload["digits"]["blocks"]:
        pct = int(round(block["fill"] * 100))
        print(f"-- 容量 {block['capacity']}（総重みの {pct}%）")
        print("桁 | 価値合計 | 厳密表セル | 厳密秒 | 丸め表セル | 丸め秒 | 丸めの損")
        for r in block["rows"]:
            loss = round(1.0 - r["approx_ratio"], 4)
            print(
                f"{r['digits']} | {r['sum_values']} | {r['exact_cells']} | {r['exact_secs']} | "
                f"{r['approx_cells']} | {r['approx_secs']} | {loss}"
            )
        print()
    print("\n== 1b. 同じ盤で重みの桁だけを振る ==")
    for r in payload["capacity_digits"]["rows"]:
        print(f"桁 {r['digits']} | 容量 {r['capacity']} | 重み表セル {r['weight_dp_cells']}")
    print("\n== 2. 数独（手を削って唯一解が消える境）==")
    print("盤 | 最大手 | 中央値 | 最少 | 手の割合 | 探索節点中央値 | 最大 | 予算超限")
    for r in payload["sudoku"]["rows"]:
        print(
            f"{r['board']} | {r['clues_max']} | {r['clues_median']} | {r['clues_min']} | "
            f"{r['clue_ratio_median']} | {r['nodes_median']} | {r['nodes_max']} | {r['timeouts']}"
        )
    print("\n== 3. 予定組（n人n仕事）==")
    print("n | 総当たり本数 | 総当たり秒 | 表計算状態数 | 表計算秒")
    for b, d in zip(payload["assignment"]["bruteforce"], payload["assignment"]["subset_dp"]):
        print(
            f"{b['n']} | {b['permutations']} | {b['secs']} | {d['states']} | {d['secs']}"
        )
    print("\n== 4. 境界（この端末で厳密に解ける最大の盤）==")
    print("顔 | 予算 | 最大の盤 | 予測/縮み | その秒 | 較正 | 次の盤")
    for row in payload["scale"]["rows"]:
        calib = f"n={row['calib_n']} {row['calib_secs']}s"
        for b in row["budgets"]:
            if b["largest_n"] is None:
                board = "計測できず"
                n_txt = f"予測 {b['predicted_n']}/諦め {b['gave_up']}"
                secs_txt = "―"
                nxt_txt = "―"
            else:
                board = f"n={b['largest_n']}"
                n_txt = f"予測 {b['predicted_n']}/縮み {b['shrinks']}"
                secs_txt = f"{b['secs_at_n']}"
                nxt = b["next"]
                nxt_txt = (
                    f"n={nxt['n']} の {nxt['secs']}s"
                    if not nxt["skipped"]
                    else f"n={nxt['n']} は実行せず（予測が予算の12倍超）"
                )
            print(f"{row['face']} | {b['budget']}s | {board} | {n_txt} | {secs_txt} | {calib} | {nxt_txt}")
    print(f"\n出力: {out}")


if __name__ == "__main__":
    main()
