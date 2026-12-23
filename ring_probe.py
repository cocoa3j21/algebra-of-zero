"""台が体のときにだけ成り立つ同値性を、体でない環で測る。

「0 でない」と「割っても戻る」の間に **取消可能**（掛けた後に区別が消えない）という
第三の条件がある。可算な環を全列挙して、この 3 条件がどこで分離するかを実測する。

`division_systems.py` が「値を立てる 5 系」の比較なら、これは **立っている値が
その系自身の乗法で戻るかどうかを、台の側の条件として**見る。だから 7 系の表と直交し、
どの系を借りても同じ結果になる（`zero_division_two_hints.division_solutions` と同じ軸）。

`Z` の元は範囲を切って全列挙する。有限 `Z/n` と違い `Z` は閉ではないので、
「範囲内に解が無い」は標本結論であり証明ではない（docstring の注とテストに固定）。
"""

from dataclasses import dataclass, field
from itertools import product


@dataclass(frozen=True)
class Ring:
    """可換単位環の最小記述。`elements` を全列挙して総当たりする。

    取消可能性と単元性は乗法だけを見るので、加法は持たせない。
    """

    name: str
    elements: tuple
    zero: object
    one: object
    mul: object = field(repr=False)
    closed: bool = True

    def multiply(self, left, right):
        return self.mul(left, right)


def integers(bound=4):
    """`Z` を `-bound..bound` で切ったもの。閉でないので `closed=False`。"""
    return Ring("Z", tuple(range(-bound, bound + 1)), 0, 1,
                lambda x, y: x * y, closed=False)


def modulo(n):
    """`Z/n`。n が素数なら体、合成数なら零因子が出る。"""
    return Ring(f"Z/{n}", tuple(range(n)), 0, 1 % n,
                lambda x, y: (x * y) % n)


def duals(mod):
    """`Z/mod[ε]/(ε²)`。元は `p + qε` を組で持つ（`ε²=0`）。

    `ε` は 0 でないのに `ε·ε=0` なので零因子。「0 でないのに割れない元」が
    出る最小の台のひとつで、`Z/4` の 2 と同じ位置に `ε` が並ぶ。
    """
    coords = list(range(mod))
    zero, one, reduce = 0, 1 % mod, lambda v: v % mod
    return Ring(
        f"Z/{mod}[ε]/(ε²)", tuple(product(coords, coords)), (zero, zero), (one, zero),
        lambda x, y: (reduce(x[0] * y[0]),
                      reduce(x[0] * y[1] + x[1] * y[0])),
    )


PROBE_RINGS = (integers(4), modulo(5), modulo(4), modulo(6), modulo(8),
               duals(mod=3), duals(mod=4))

# ---- 3 条件

def solutions(ring, a, b):
    """`b·x=a` を台の元だけで総当たりした解集合。"""
    return [x for x in ring.elements if ring.multiply(b, x) == a]


def is_nonzero(ring, b):
    return b != ring.zero


def is_cancellative(ring, b):
    """掛けた後に区別が消えないか。`b·x=0` が `x=0` 以外に解を持つかで見る。

    有限環ではこれは「単位元である」と同値になるが、`Z` では分離する
    （`2` は零因子でないが `2·x=1` を解かない）。
    """
    return solutions(ring, ring.zero, b) == [ring.zero]


def is_unit(ring, b):
    """掛けて `1` に戻せる元（＝いつでも割って元に戻せる元）。"""
    return bool(solutions(ring, ring.one, b))


def conditions(ring):
    """台の各元について 3 条件を評価して、成り立つ元を分類する。"""
    rows = {}
    for b in ring.elements:
        rows[b] = {"nonzero": is_nonzero(ring, b),
                   "cancellative": is_cancellative(ring, b),
                   "unit": is_unit(ring, b)}
    return rows


def separations(ring):
    """3 条件の集合が一致するか。ずれている元だけを抜き出す。

    `nonzero == cancellative` の崩れは**零因子**（有限環側）、
    `cancellative == unit` の崩れは**台が閉でない／逆数が載らない**（`Z` 側）。
    両方が同時に崩れる台もある（`Z` の 0 除外は崩れないが、範囲切りで擬似零因子が出る）。
    """
    rows = conditions(ring)
    nonzero = [b for b, r in rows.items() if r["nonzero"]]
    cancel = [b for b, r in rows.items() if r["cancellative"]]
    units = [b for b, r in rows.items() if r["unit"]]
    return {
        "counts": (len(ring.elements), len(nonzero), len(cancel), len(units)),
        "nonzero_eq_cancellative": set(nonzero) == set(cancel),
        "cancellative_eq_unit": set(cancel) == set(units),
        "zero_is_cancellative": any(b == ring.zero for b in cancel),
        "zero_factors": [b for b in nonzero if b not in cancel],
        "not_units": [b for b in cancel if b not in units],
    }


def failure_kinds(ring, pairs=None):
    """`b≠0` の割算が壊れる 3 種のどれが、この台に実際に起きるか（排他分類）。

    - `unique`: ちょうど 1 解で、除数が取消可能（台が体のセルと同じ振る舞い）
    - `no_solution`: 解が無い。`Z` で `1÷2`、`Z/6` で `1÷2`
    - `many_solutions`: 解が 2 個以上（零因子による分裂。`0÷0` の全域性とは違う機構）

    壊れた組は除数が零因子か否かで分けられる（`*_by_zero_factor`）。`Z/6` の 18 組は
    全部が零因子側、`Z` の 32 組は全部が「零因子でなく台が載らない」側に出る。
    可換環では**取消可能な除数で解が複数にはならない**（`b·x=b·y` の区別が消えないので）
    ——試した全台で `many_solutions` は零因子からのみ出た（テストで固定）。

    `b=0` の列は `0÷0` の全域性を含むので別枠（`zero_column`）で数える。
    """
    pairs = pairs or list(product(ring.elements, ring.elements))
    out = {"unique": [], "no_solution": [], "many_solutions": [], "zero_column": 0}
    for a, b in pairs:
        if b == ring.zero:
            out["zero_column"] += 1
            continue
        sols = solutions(ring, a, b)
        if len(sols) == 0:
            out["no_solution"].append((a, b))
        elif len(sols) == 1:
            out["unique"].append((a, b))
        else:
            out["many_solutions"].append((a, b, len(sols)))
    out["many_by_zero_factor"] = sum(1 for _, b, _ in out["many_solutions"]
                                     if not is_cancellative(ring, b))
    out["no_solution_by_zero_factor"] = sum(1 for a, b in out["no_solution"]
                                            if not is_cancellative(ring, b))
    return out


def show(value):
    """元を表示用の文字列に落とす（双数環の組は `p+qε` に並べる）。"""
    if isinstance(value, tuple):
        return f"{value[0]}+{value[1]}ε"
    return str(value)


def report():
    print("台が体でないとき「0 でない」は割れることと同値か（全列挙）")
    print("  環                 元数  0でない  取消可能  単元  nonzero=cancel  cancel=unit")
    for ring in PROBE_RINGS:
        s = separations(ring)
        total, nonzero, cancel, units = s["counts"]
        print(f"  {ring.name:<17} {total:>5}  {nonzero:>8}  {cancel:>8}  {units:>5}"
              f"       {str(s['nonzero_eq_cancellative']):<5}       "
              f"{str(s['cancellative_eq_unit']):<5}")
    print("どの環でも 0 が取消可能な側に回ることはない（`zero_is_cancellative` は全台 False）。")

    print("\n3 条件が分離する元")
    for ring in PROBE_RINGS:
        s = separations(ring)
        zf = ", ".join(show(b) for b in s["zero_factors"]) or "なし"
        nu = ", ".join(show(b) for b in s["not_units"]) or "なし"
        print(f"  {ring.name}: 0でないのに割れない（零因子）= {zf}")
        if s["not_units"]:
            print(f"    取消可能なのに 1 に戻せない = {nu}")
    print("`Z` の 2,3,4 は零因子でない（掛けても区別は消えない）が単元でもない。")
    print("`Z/n`（合成数）は零因子が出て、`Z` とは逆に「0 でない」が先に壊れる。")

    print("\n割算の壊れ方の種類（a を全元、b を 0 以外の元で振った組の数）")
    for ring in PROBE_RINGS:
        k = failure_kinds(ring)
        print(f"  {ring.name:<17} 一意 {len(k['unique']):>4}組 / 解ゼロ {len(k['no_solution']):>4}組"
              f" / 解複数 {len(k['many_solutions']):>4}組 / b=0 列 {k['zero_column']:>4}組")
    print("`Z/5`（体）は「解ゼロ」と「解複数」が 0 組。`Z` は「解ゼロ」だけが大量に出る。")
    print("`Z/6` 以降は「解複数」も出る＝零因子の分裂で、`0÷0` の全域性とは違う機構。")

    print("\n壊れ方の機構（0 以外で割ったのに壊れる組を、除数で分ける）")
    for ring in PROBE_RINGS:
        k = failure_kinds(ring)
        broken = len(k["no_solution"]) + len(k["many_solutions"])
        if not broken:
            continue
        zf = k["no_solution_by_zero_factor"] + k["many_by_zero_factor"]
        print(f"  {ring.name:<17} 壊れる {broken:>4}組"
              f"（零因子が原因 {zf:>4}組 / 零因子でなく**台が足りない** {broken - zf:>4}組）")
    print("`Z` は壊れる組が全部「零因子でなく台が足りない」側＝`1÷2` が載らない。")
    print("`Z/n` 合成数と双数環は零因子側が混じる。体の `Z/5` だけこの行に出ない。")

    print("\n最小の反例（体でないと一意性そのものが壊れる）")
    for ring in (modulo(6), integers(4)):
        for a, b in ((2, 2), (4, 2), (3, 3), (1, 2), (2, 4)):
            sols = solutions(ring, a, b)
            if len(sols) == 1:
                continue
            why = ("b は零因子" if not is_cancellative(ring, b)
                   else "b は零因子でない（0 でもない）のに台が足りない")
            print(f"  {ring.name}: {show(a)}÷{show(b)} の解 {len(sols)} 個"
                  f" {[show(x) for x in sols]} — {why}")
    print("`Z/6` の `2÷2` は 0 でない元で割ったのに 2 解、`Z` の `1÷2` は 1 解も無い。")


if __name__ == "__main__":
    report()
