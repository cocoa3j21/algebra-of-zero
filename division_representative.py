"""実言語の数を載せたまま、0 で割った商を代表元として持つ薄い層。

`division_runtime_probe.py` は「どの実行系も `(2÷0)×0` を元の `2` に戻さない」と測った。
その対照として**戻す方**を実装する。土台は代数側の `SharedArc`（Q(t)）で、ここで
書いているのは NumPy / pandas / float / Decimal を有理数へ寄せる層だけ。

読むときの 3 点。
1. 0 で割った単独の商は数を返さない（`(2+t)/t` は極を持つ）。掛けた時点で戻る。
2. meadow の実装ではない。`0⁻¹=0` の埋め値ではなく、除数を覚えていて消える。
3. float は二進の厳密値へ寄せる（`0.1` は `0.1` のままではない）。
"""

import argparse
import json
import math
import sys
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from division_runtime_probe import attempt
from division_systems import SharedArc

NUMPY = None
PANDAS = None
try:
    import numpy as NUMPY
except ImportError:
    pass
try:
    import pandas as PANDAS
except ImportError:
    pass


class Unobservable(ValueError):
    """代表元が有限の極を持たない（数を立てられない）。"""


# ---- 実言語の値 → 有理数

def rational(value) -> Fraction:
    """載せる数を有理数にする。代数側の `as_fraction` は int / Fraction 専用なので拡張。"""
    if isinstance(value, Fraction):
        return value
    if isinstance(value, bool):
        return Fraction(int(value))
    if isinstance(value, int):
        return Fraction(value)
    if isinstance(value, Decimal):
        return Fraction(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise TypeError(f"無限大と非数は載せられない: {value!r}")
        return Fraction(value)
    if NUMPY is not None and isinstance(value, NUMPY.generic):
        return rational(value.item())
    raise TypeError(f"数として載せられない: {value!r}")


def _arc(value) -> SharedArc:
    return value.element if isinstance(value, Div) else SharedArc.of(rational(value))


# ---- 商そのものを持つ元

class Div:
    """`(a+t)/(b+t)` の形のまま商を保持する。数を立てるのは最後の 1 回だけ。

    `SharedArc.of` は表示 a を `a+t` に揺らすので、`b=0` でも分母が真の 0 に
    ならず、多項式分数として式が生き残る。
    """

    __slots__ = ("element",)

    def __init__(self, element: SharedArc):
        self.element = element

    @classmethod
    def of(cls, value) -> "Div":
        return cls(SharedArc.of(rational(value)))

    def plus(self, other) -> "Div":
        return Div(self.element.add(_arc(other)))

    def times(self, other) -> "Div":
        return Div(self.element.multiply(_arc(other)))

    def over(self, other) -> "Div":
        return Div(self.element.divide(_arc(other)))

    __add__ = plus
    __mul__ = times
    __truediv__ = over

    def number(self) -> Fraction:
        """位数比較で有限の極を出す。無い場合は `Unobservable`。"""
        try:
            return self.element.observe()
        except ValueError as exc:
            raise Unobservable(str(exc)) from exc

    def __float__(self) -> float:
        return float(self.number())

    def __repr__(self) -> str:
        return repr(self.element)


def divide(numerator, denominator) -> Div:
    """割った結果を数ではなく商として返す。0 で割っても例外にしない。"""
    return Div(_arc(numerator).divide(_arc(denominator)))


def observe(value) -> str:
    """`division_runtime_probe.attempt` と同じ形で見せる補助（表とテストで使う）。"""
    try:
        return str(value.number() if isinstance(value, Div) else Div.of(value).number())
    except Unobservable:
        return "観測不能"


# ---- 配列（実言語のまま 1 本ずつ）

def divide_each(numerators, denominators):
    """list / NumPy 配列 / pandas Series をまとめて割る。

    NumPy は `dtype=object` で返す。通常の float 配列に戻すと代表元が消えて
    0 や nan に潰れるので、そこは意図的に抽象化する。
    """
    pairs = list(zip(numerators, denominators))
    cells = [divide(a, b) for a, b in pairs]
    if PANDAS is not None and isinstance(numerators, PANDAS.Series):
        return PANDAS.Series(cells, index=numerators.index, dtype=object)
    if NUMPY is not None and isinstance(numerators, NUMPY.ndarray):
        return NUMPY.array(cells, dtype=object)
    return cells


def restore_each(numerators, denominators):
    """`a÷b` して `b` を掛け戻す。元の配列が数として戻るかを 1 本ずつ見る。"""
    rows = []
    for a, b in zip(numerators, denominators):
        quotient = divide(a, b)
        rows.append((observe(quotient), observe(quotient.times(b))))
    return rows


# ---- 実測ケース

CASES = ((2, 0), (0, 0), (3, 1), (Fraction(1, 10), 0), (2, 5), (Decimal("0.1"), 0), (0.1, 0))


def restoration_rows():
    rows = []
    for a, b in CASES:
        quotient = divide(a, b)
        restored = quotient.times(b)
        try:
            exact = restored.number() == rational(a)
        except Unobservable:
            exact = False
        rows.append({
            "a": str(a),
            "b": str(b),
            "quotient": observe(quotient),
            "after_multiply": observe(restored),
            "restores": "戻る" if exact else "戻らない",
            "element": repr(quotient),
        })
    return rows


def environment():
    return {"python": sys.version.split()[0],
            "numpy": getattr(NUMPY, "__version__", "無し"),
            "pandas": getattr(PANDAS, "__version__", "無し")}


def report():
    print(f"実測環境: {environment()}")
    print("\n代表元で商を持つ実装（同じ式を probe 側で測ると全滅する）")
    for row in restoration_rows():
        print(f"  {row['a']}÷{row['b']} = {row['quotient']} / 元 {row['element']}")
        print(f"    ×{row['b']} → {row['after_multiply']}（{row['restores']}）")
    if NUMPY is not None:
        nums = NUMPY.array([2.0, 3.0, 4.0])
        dens = NUMPY.array([0.0, 1.0, 0.0])
        print(f"\nNumPy 配列（割る側 {dens.tolist()}）: {restore_each(nums, dens)}")
        plain = attempt(lambda: nums / dens)["detail"]
        roundtrip = attempt(lambda: nums / dens * dens)["detail"]
        print(f"  素の NumPy: 商 {plain} → 掛け戻し {roundtrip}")
    print("\n注: 0 で割った単独の商は数を返さない。掛けた時点で消えるので戻る。")
    print("注: `0÷0 = 1` は Q(t) が 0 を `t` に挿げ替えた規約の帰結で、真の商の主張ではない。")


def main() -> None:
    parser = argparse.ArgumentParser(description="代表元を持つ除算の実装を測る")
    parser.add_argument("--json", type=Path, help="実測表を JSON に書き出す（表の出力は止める）")
    args = parser.parse_args()
    if args.json:
        payload = {"environment": environment(), "restoration": restoration_rows()}
        args.json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")
        print(f"書き出し: {args.json}")
        return
    report()


if __name__ == "__main__":
    main()
