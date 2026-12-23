"""表示値と演算履歴を分けたモデル。

`GateCalculator` だけが 2026-12-20 に実電卓（Windows 電卓 標準モード）で実測した
挙動準拠で、それ以外は自分で定めたモデルの検証。

`solution_kind` の語（unique / all / none）は `zero_division_two_hints.division_solutions`
が返す `DivisionSolutions.kind` と同じ。
"""

import math
from collections import defaultdict
from fractions import Fraction
from itertools import product

OPS = [("add", 1), ("add", 2), ("add", -5), ("sub", 1), ("mul", 0), ("mul", 3)]
N = 60

GATE_EMPTY = "0 で割ることはできません"
GATE_ALL = "結果が定義されていません"
OVERFLOW_GATE = "オーバーフロー"
# 実電卓の観測ではなく toy の語。台を Z に削ったとき、`3÷2` の一意解が載らない。
NOT_IN_BASE = "その台に載せられません"
GATED_BUTTONS = ("op", "save", "recall", "pow2")
# 実測（2026-12-20）：入力は 16 桁で黙って頭打ちになる（17 桁目はエラーなく無視）。
MAX_INPUT_DIGITS = 16
# 実電卓では 2 乗連打で e+8191 まで生き、e+16382 で溢れた（境界は 2 進指数 2^15−1 相当か）。
# toy は 2 乗の連鎖を数ステップで観測できるよう、ずっと小さい閾値を選ぶ（指数は倍々になる）。
MAX_DECIMAL_EXPONENT = 6


def solution_kind(a, b):
    """`b·x=a` が台 Q で解をいくつか持つか。系の規約に依存しない軸。"""
    if b != 0:
        return "unique"
    return "all" if a == 0 else "none"


def gate_text(kind):
    """解集合の形を実電卓の 2 種の文言へ写す（unique は値を返すので文言なし）。"""
    return {"unique": None, "none": GATE_EMPTY, "all": GATE_ALL}[kind]


def _ge_pow10(num, den, exp):
    """`num/den >= 10**exp` を整数演算だけで判定する（exp は負もあり）。"""
    return num >= den * 10 ** exp if exp >= 0 else num * 10 ** -exp >= den


def decimal_exponent(value):
    """`Fraction` を 10 進科学記法に書いたときの指数。float に落とさない。

    2 乗を繰り返すと 1e8191 を超えるので `math.log10` は使えない（float の上限は 1.8e308）。
    ビット長で見積もって 10 の冪で補正する。
    """
    value = Fraction(value)
    if value == 0:
        return 0
    num, den = abs(value.numerator), value.denominator
    exp = (num.bit_length() - den.bit_length()) * 3 // 10
    while _ge_pow10(num, den, exp + 1):
        exp += 1
    while not _ge_pow10(num, den, exp):
        exp -= 1
    return exp


class GateCalculator:
    """ゼロ除算を「値でも盤面消去でもなく、原因つきの表示で入力を塞ぐ」と実装した電卓。

    実測（2026-12-20）で再現したかったのは次の 4 点。
    1. `1÷0=` と `0÷0=` は**別の文言**になる（空と全域の区別）
    2. ゲート中は演算子もメモリ操作も**無効**で、`=`・数字・C・CE・⌫ だけが効く
    3. ゲート中に `=` を押し直すと **0** に着地して演算子が復活する
    4. ゲート中に数字を入力すると**新しい計算**になり、式は消える
    5. 入力は 16 桁で**何も言わず打ち切られる**（17 桁目は文言もゲートも生まれない）

    溢れ（`オーバーフロー`）は代数の失敗ではなく表現域の超過だが、**同じ `self.gate` スロット**に
    書く。ここでも`=` は 0 に着地して演算子が復活する（実測 2026-12-20、閾値のみ toy の値）。
    """

    def __init__(self, integer_only=False, max_digits=MAX_INPUT_DIGITS):
        self.integer_only = integer_only   # 台を Z に削る（Q のtoy既定は False）
        self.max_digits = max_digits
        self.acc = None          # 確定した左辺
        self.pending = None      # 待ち受けている演算子
        self.entry = "0"         # 入力中の列
        self.typed = False       # 現在の入力を一桁でも打ったか
        self.display = "0"
        self.gate = None         # 立っているゲート（文言そのもの）
        self.memory = None
        self.history = []
        self.log = []

    # ---- 入力の受け渡し

    def press(self, key, value=None):
        if key in GATED_BUTTONS and self.gate is not None:
            self.log.append(f"rejected:{key}")
            return self.view()
        if key == "digit":
            return self._digit(value)
        if key == "op":
            return self._op(value)
        handlers = {"eq": self._eq, "clear": self._clear, "ce": self._clear_entry,
                    "save": self._save, "recall": self._recall, "pow2": self._pow2}
        if key in handlers:
            return handlers[key]()
        raise ValueError(f"未知のキー: {key}")

    def press_all(self, keys):
        for key in keys:
            self.press(*key)
        return self.view()

    def _digit(self, value):
        if self.gate is not None:
            self.log.append("gate_released_by_digit")
            self._reset()
        entry = value if not self.typed else self.entry + value
        if len(entry) > self.max_digits:
            self.log.append(f"digits_cut({self.max_digits})")
            entry = entry[:self.max_digits]
        self.entry = entry
        self.typed = True
        self.display = self.entry
        return self.view()

    def _op(self, name):
        if self.pending is not None:
            value = self._evaluate()
            if value is None:
                return self.view()
            self.acc = value
        else:
            self.acc = self._entry_value()
        self.pending = name
        self._forget_entry()
        return self.view()

    def _eq(self):
        if self.gate is not None:
            self.log.append("gate_released_by_equal")
            self._reset()
            return self.view()
        if self.pending is None:
            value = self._entry_value()
            self.history.append(f"{_show(value)}=")
            self.display = _show(value)
            return self.view()
        value = self._evaluate()
        if value is None:
            return self.view()
        self.acc = None
        self.pending = None
        self.entry = _show(value)
        self.typed = False
        return self.view()

    def _clear(self):
        self._reset()
        return self.view()

    def _clear_entry(self):
        if self.gate is not None:
            self.log.append("gate_released_by_ce")
        self._forget_entry()
        self.display = "0"
        return self.view()

    def _save(self):
        self.memory = self._entry_value()
        return self.view()

    def _recall(self):
        if self.memory is None:
            self.log.append("rejected:recall(空)")
            return self.view()
        self.entry = _show(self.memory)
        self.typed = True
        self.display = self.entry
        return self.view()

    def _pow2(self):
        """実電卓の `2 乗`。pending を置かずに即評価し、台に載らなければゲートへ書く。"""
        base = self._entry_value()
        value = self._accept(base ** 2, f"{_show(base)}^2=")
        if value is None:
            return self.view()
        self.entry = _show(value)
        self.typed = False
        return self.view()

    def _reset(self):
        self.acc = None
        self.pending = None
        self.entry = "0"
        self.typed = False
        self.gate = None
        self.display = "0"

    def _forget_entry(self):
        self.entry = "0"
        self.typed = False

    # ---- 評価

    def _gate(self, text, reason):
        """原因を問わず同じゲート機構に通す（ゼロ除算と溢れが同じスロットを書く）。"""
        self.gate = text
        self.display = text
        self.log.append(f"gate:{reason}")

    def _accept(self, value, label):
        """値を台に載せる。載らなければ同じゲート機構で塞ぐ。

        溢れは実電卓で観測した挙動（`=` で 0 着地）。`Z` 台に分数が載らないのは toy 側の設計で、
        **「解が一意でも台に載らない」が溢れと同一の経路に乗る**ことを見る。
        """
        if self.integer_only and value.denominator != 1:
            self._gate(NOT_IN_BASE, "not_in_base")
            return None
        if abs(decimal_exponent(value)) > MAX_DECIMAL_EXPONENT:
            self._gate(OVERFLOW_GATE, "overflow")
            return None
        self.history.append(label)
        self.display = _show(value)
        return value

    def _entry_value(self):
        return Fraction(int(self.entry))
    def _evaluate(self):
        """`acc pending entry` を 1 回評価する。ゲートが立ったら None を返す。"""
        right = self._entry_value()
        left = self.acc if self.acc is not None else right
        if self.pending == "÷":
            kind = solution_kind(left, right)
            text = gate_text(kind)
            if text is not None:
                self._gate(text, kind)
                return None
            value = left / right
        else:
            value = {"+": left + right, "-": left - right, "×": left * right}[self.pending]
        return self._accept(value, f"{_show(left)} {self.pending} {_show(right)}=")

    # ---- 観測

    def _expression(self):
        if self.pending is None:
            return f"{self.display}="
        left = _show(self.acc) if self.acc is not None else "0"
        # 実電卓はゲート中に除数を式から落とす（`5 ÷ 0` でなく `5 ÷` として出る）。
        if self.gate is not None or not self.typed:
            return f"{left} {self.pending}"
        return f"{left} {self.pending} {self.entry}"

    def view(self):
        return {"expression": self._expression(), "display": self.display,
                "gate": self.gate, "op_enabled": self.gate is None,
                "memory": None if self.memory is None else _show(self.memory),
                "history": list(self.history)}

    def enabled(self, key):
        """そのキーが今受け付けられるか（実電卓の `disabled` 表記に対応）。"""
        return not (key in GATED_BUTTONS and self.gate is not None)


def _show(value):
    """整数は `6`、分数は `7/2`。電卓の表示と同じ形に寄せる。"""
    value = Fraction(value)
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def gate_walkthrough():
    """実測準拠の経路とモデル内の C/CE 比較を、表示・式・ボタン状態で並べる。"""
    scenarios = {
        "1÷0 後に =（押し直し）": [("clear",), ("digit", "1"), ("op", "÷"), ("digit", "0"),
                          ("eq",), ("eq",)],
        "0÷0 後に =（押し直し）": [("clear",), ("digit", "0"), ("op", "÷"), ("digit", "0"),
                          ("eq",), ("eq",)],
        "エラー後に = → + 6 =": [("clear",), ("digit", "4"), ("op", "÷"), ("digit", "0"),
                       ("eq",), ("eq",), ("op", "+"), ("digit", "6"), ("eq",)],
        "エラー中に +（棄却）": [("clear",), ("digit", "1"), ("op", "÷"), ("digit", "0"),
                         ("eq",), ("op", "+")],
        "エラー中に数字（新規計算）": [("clear",), ("digit", "1"), ("op", "÷"), ("digit", "0"),
                            ("eq",), ("digit", "3"), ("op", "+"), ("digit", "4"), ("eq",)],
        "エラー中に MR（棄却）": [("clear",), ("digit", "7"), ("save",), ("clear",),
                          ("digit", "5"), ("op", "÷"), ("digit", "0"), ("eq",), ("recall",)],
        "C 経由なら MR が戻る": [("clear",), ("digit", "7"), ("save",), ("clear",),
                          ("digit", "5"), ("op", "÷"), ("digit", "0"), ("eq",),
                          ("clear",), ("recall",)],
        "5 + 123 で CE": [("clear",), ("digit", "5"), ("op", "+"), ("digit", "1"),
                    ("digit", "2"), ("digit", "3"), ("ce",)],
        "5 + 123 → C → 3 =": [("digit", "5"), ("op", "+"), ("digit", "123"),
                             ("clear",), ("digit", "3"), ("eq",)],
        "5 + 123 → CE → 3 =": [("digit", "5"), ("op", "+"), ("digit", "123"),
                              ("ce",), ("digit", "3"), ("eq",)],
        "0÷3 は正常に 0": [("clear",), ("digit", "0"), ("op", "÷"), ("digit", "3"), ("eq",)],
        "桁入力 123 で 123": [("clear",), ("digit", "1"), ("digit", "2"), ("digit", "3"),
                        ("eq",)],
        # 2 乗の連鎖で表現域を外れると溢れになる（閾値は toy の値、機構は実測準拠）
        "2 乗連打でオーバーフロー": [("clear",), ("digit", "9"), ("pow2",), ("pow2",), ("pow2",)],
        "オーバーフロー後に =（押し直し）": [("clear",), ("digit", "9"), ("pow2",), ("pow2",),
                                  ("pow2",), ("eq",)],
        "オーバーフローから計算を続ける": [("clear",), ("digit", "9"), ("pow2",), ("pow2",),
                                 ("pow2",), ("eq",), ("op", "+"), ("digit", "2"), ("eq",)],
    }
    return {name: GateCalculator().press_all(keys) for name, keys in scenarios.items()}


def apply(acc, op, x):
    if op == "add":
        return acc + x
    if op == "sub":
        return acc - x
    if op == "mul":
        return acc * x
    raise ValueError(f"未知の演算: {op}")


def run(seq, initial=0):
    acc, ledger = initial, []
    for op, x in seq:
        before = acc
        acc = apply(acc, op, x)
        ledger.append((op, x, before, acc))
    return acc, ledger


def undo_depth():
    return {"a=0": sum(x * 0 == 0 for x in range(-N, N + 1)),
            "a=1": sum(x * 0 == 1 for x in range(-N, N + 1))}


def div_by_zero_as_subtraction(a, cap=200):
    steps, cur = 0, a
    while cur >= 0 and steps < cap:
        cur -= 0
        steps += 1
    return {"a": a, "steps": steps, "stopped": cur < 0}


def states(depth):
    seqs = list(product(OPS, repeat=depth))
    by_acc = defaultdict(set)
    for seq in seqs:
        acc, ledger = run(seq)
        by_acc[acc].add(tuple(ledger))
    return seqs, by_acc


def constant_repeat(depth):
    groups = defaultdict(list)
    for seq in product(OPS, repeat=depth):
        acc, ledger = run(seq)
        if acc == 0:
            repeated = apply(acc, *ledger[-1][:2]) if ledger else acc
            groups[repeated].append(seq)
    return sum(map(len, groups.values())), groups


def report():
    print("表示0と演算履歴を分けたモデル（最後の節だけ実電卓の実測準拠）")
    for label, seq in (("初期化直後", ()),
                       ("1 - 1", (("add", 1), ("sub", 1))),
                       ("5 * 0", (("add", 5), ("mul", 0)))):
        display, ledger = run(seq)
        print(f"  {label}: 表示={display}, 演算済み={bool(ledger)}")

    counts = undo_depth()
    print(f"\nx*0=a の候補 x=-{N}..{N}: a=0 は {counts['a=0']} 個、a=1 は {counts['a=1']} 個")
    print("これは候補域内の方程式の解数。標準の商を定義したものではない。")

    for depth in (0, 1, 2, 3, 4):
        seqs, by_acc = states(depth)
        k = len(by_acc.get(0, set()))
        print(f"  深さ{depth}: 全{len(seqs)}列、表示0の履歴{k}通り、"
              f"一様入力で H(履歴 | 表示=0)={math.log2(k):.6f} bit")
    print("以前の 1/k を『残る情報の割合』とした表示は撤回。")

    for depth in (2, 3):
        total, groups = constant_repeat(depth)
        print(f"  定数反復モデル: 深さ{depth}の表示0は{total}列、再演算後は{sorted(groups)}")
    print("分岐は演算レジスタの違いによる。数値0自体に履歴があるという証拠ではない。")

    for a in (0, 1, 7):
        result = div_by_zero_as_subtraction(a)
        print(f"  0減算の試行: a={a}, {result['steps']}回、停止={result['stopped']}")
    print("非負aでは cur=a が不変なのでこのループは停止しない。")
    print("特定アルゴリズムの性質であり、ゼロ除算や電卓のエラー一般の説明ではない。")

    print("\n実電卓準拠の入力ゲート（GateCalculator、2026-12-20 実測準拠／C・CE 比較はモデル検証）")
    for name, view in gate_walkthrough().items():
        print(f"  {name}\n    式={view['expression']} 表示={view['display']} "
              f"演算子={'有効' if view['op_enabled'] else '無効'} "
              f"メモリ={view['memory']} 履歴={view['history']}")
    print("ゲートは値ではなく入力の状態。演算子とメモリ操作が無効になり、"
          "`=` で 0 に着地、数字で新規計算、`C` で全消し（メモリは残る）。")
    print("溢れも同じゲートスロットに書く。原因は方程式の解と表現域の超過で別だが、"
          "塞ぐ入力と脱出経路は同じ。")
    print(f"ただし入力が {MAX_INPUT_DIGITS} 桁を超えると何も言わず切る（ゲートは立たない）。")


if __name__ == "__main__":
    report()
