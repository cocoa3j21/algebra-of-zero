"""
division_systems — 0で割る8つの答え方を同じ二式で並べる

概要
----
「6÷3=2 は保ったまま 0÷0=1 を言いたい」という要求を、既存の代数体系4つと
自モデル1つ、対照2つ（非標準解析と盤面全消し）、外部の約定1つ（Lean 4 の Mathlib）に
それぞれ投げた結果を並べる実験用モジュールです。物理や数学の新規結果ではなく、
**借りた体系で何が起きて何が落ちるかの整理**として読んでください。

八体系
------
- `InvolutiveMeadow` … 可換環＋逆元を総定義し `0⁻¹=0`（Bergstra らの 𝖬𝖽, Table 1）
- `GroupWithZero` … Lean 4 Mathlib の `GroupWithZero` が課す総除算（`inv_zero` と
  `div_eq_mul_inv` と `mul_inv_cancel` が型クラスの member で、最後だけ `a ≠ 0` 付き）
- `CommonMeadow` … 追加値 a を置き `0⁻¹=a`（𝖬𝖽_a, Table 2）
- `Wheel` … 元を分数の組 `[x,y]` とし `/[x,y]=[y,x]`（Carlström の `⊙_S A`）
- `Transreal` … 台 Q に `−∞, ∞, Φ` を足した総算術（Anderson/Völker/Adams）
- `SharedArc` … 表示 a を `a+t` の有理関数状態として保ち、最後だけ観測する Q(t) 型
- `HyperReal` … `*ℝ`+sh の有理関数限定モデル。**体なので 0 割りが元を作らない**。
  `PolyFraction` の位数比較を Q(t) と共有するので、対称平均 `R` と sh の差が実装レベルで見える
- `ClearBoard` … ゼロ除算を吸収状態へ送る方式。値でも例外でもなく**別の sort**（C/AC と異なる）

得られる形
----------
八体系すべてで **6÷3=2 は規約なしに成立**し、**0÷0 は 1 になりません**
（Q₀ と Mathlib は 0、Q_a は a、wheels は ⊥、transreal は Φ、Q(t) は共有揺らぎ t を同一弧に選んだときだけ 1、
`*ℝ`+sh と clear は 0÷0 に値を立てない）。
`0÷0=1` を要求すると、値を立てる四系（Q₀・Mathlib・Q_a・wheels）は系が自明化するか
追加値を 1 と同一視することになる。
transreal は 0÷0 を 0 でも 1 でもない別元 Φ に置く点で wheels の ⊥ と同じ立場だが、
`Φ = k/0 (k=0)` として**規約なしに**決まる（原典 §4）。
値を**立てない**二系は空セルの埋め方が違う：sh は「元が存在しない」、clear は「盤面消去」で、
`returned_value_solves_equation` もそれぞれ `値を返さない` / `満たさない` に分かれる。
第 9 セル `representative_restoration` は `(a·x)÷x` の復元率で、**0 の代表元を持つ
Q(t)（x=t）と sh（x=ε）の 2 系だけが 2/2 を返す**（他は真の 0 を割るので 0/2）。
戻る元は Q(t) が `2+t`（揺らぎごと）、sh が `2`（数そのもの）で違う。

原典
----
- Bergstra & Ponse, *Division by Zero in Common Meadows*, arXiv:1406.6878v4（Table 1・Table 2）
- Carlström, *Wheels – On Division by Zero*, Math. Struct. Comp. Sci. 14(1):143–184 (2004)
- Anderson, Völker & Adams, *Perspex Machine VIII: Axioms of Transreal Arithmetic*,
  Proc. SPIE 6499 (Vision Geometry XV, 2007)。公理 [A1]–[A32] と定理 [T1]–[T81] を直接引いた
- `*ℝ`+sh は Katz 講義の standard part（多項式の位数比較で実装）。**原典の完全な再現ではなく、
  位数が有限の元だけを扱う標本**（超積・Leibniz 原則は入れていない）
- Mathlib 行は `Mathlib.Algebra.Field.Defs` のクラス定義と Implementation notes を
  そのまま写した（2026-12-22 閲覧、docs に張られたソースの commit `5159a472`）。
  実装しているのは `inv_zero` と `div_eq_mul_inv` の 2 条文だけで、`mul_inv_cancel` は
  仮定付きの定理側なので値の定義には入らない

本番利用
--------
数値計算の本体に組み込まないでください。検証済みの範囲は本モジュールの
`tests/test_division_systems.py` に固定した期待値どおりに限ります。
"""

from __future__ import annotations

import argparse
import json
from fractions import Fraction
from pathlib import Path

Number = Fraction | int

#: 比較対象の系。表の行・ラベル・未知名のエラーメッセージが同じ一覧を引く。
SYSTEMS: tuple[str, ...] = ("Q0", "mathlib", "Qa", "wheel", "transreal", "Q(t)", "sh", "clear")


def as_fraction(value: Number) -> Fraction:
    if isinstance(value, Fraction):
        return value
    if isinstance(value, int):
        return Fraction(value)
    raise TypeError(f"有理数だけ受け取る: {value!r}")


# ---------------------------------------------------------------- Q₀ / Q_a


class InvolutiveMeadow:
    """台 Q に `0⁻¹=0` を足した meadow。÷ は `x/y := x·y⁻¹`。"""

    __slots__ = ("value",)

    def __init__(self, value: Number):
        self.value = as_fraction(value)

    @classmethod
    def of(cls, value: Number) -> InvolutiveMeadow:
        return cls(value)

    def inverse(self) -> InvolutiveMeadow:
        return InvolutiveMeadow(Fraction(0) if self.value == 0 else 1 / self.value)

    def multiply(self, other: InvolutiveMeadow) -> InvolutiveMeadow:
        return InvolutiveMeadow(self.value * other.value)

    def divide(self, other: InvolutiveMeadow) -> InvolutiveMeadow:
        return self.multiply(other.inverse())

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, InvolutiveMeadow):
            return NotImplemented
        return self.value == other.value

    def __repr__(self) -> str:
        return f"{self.value}"


class GroupWithZero:
    """Lean 4 の数学ライブラリ Mathlib の `GroupWithZero` が課す総除算を台 Q で再現した系。

    実装しているのは一次資料で確認した条文だけ（`Mathlib.Algebra.GroupWithZero.Defs`
    と `Mathlib.Algebra.Field.Defs`、2026-12-22 閲覧）。このファイル自身の先頭に
    「型クラスの定義と、その member を expose する projection lemma だけを提供する」と
    書かれているので、member か lemma かを区別して列挙する。

    - `inv_zero : (0 : G₀)⁻¹ = 0` … **クラス member（公理）**・仮定なし
    - `mul_inv_cancel (a : G₀) : a ≠ 0 → a * a⁻¹ = 1` … **クラス member（公理）で仮定付き**
      （無条件の定理ではなく、`mul_inv_cancel₀` という lemma が仮定 `h : a ≠ 0` を受けて expose する）
    この 2 本が `Defs.lean` の `where` 節に並ぶ唯一の member で、`protected` 付きの宣言そのものである。
    継承側から来るのが：
    - `div_eq_mul_inv (a b : G₀) : a / b = a * b⁻¹` … `DivInvMonoid` 由来の member
    - `mul_div_cancel (a b : M₀) : b ≠ 0 → a * b / b = a` … `MulDivCancelClass` の member
      （`GroupWithZero` はこのクラスの instance を持つ）

    型の要求として `Nontrivial` を extends している（`exists_pair_ne : ∃ x y, x ≠ y`）。
    クラス説明の原文は「a monoid with zero element (distinct from `1`) … and the inverse
    of `0` must be `0`」で、`0⁻¹ = 0` が規約であることを明示している。

    型クラスの外側（`GroupWithZero.Basic`）には、0 を仮定で避けない帰結が並ぶ。
    `div_zero : a / 0 = 0`、`mul_self_mul_inv : a * a * a⁻¹ = a`、
    `mul_inv_mul_cancel : a * a⁻¹ * a = a`、`inv_mul_mul_self : a⁻¹ * a * a = a` は
    いずれも仮定なしで、証明は `by_cases h : a = 0` して 0 側を `inv_zero` と `mul_zero`
    に落としている。コメントの原文は「whether or not `a` is zero」。
    対照的に `mul_inv_cancel_right₀` は `b ≠ 0` を要求するので、Mathlib が 0 で手放すのは
    「1 に戻す」式だけだと分かる。`(x⁻¹)⁻¹ = x`（`inv_inv`）は member ではなく、
    `GroupWithZero.toDivisionMonoid : DivisionMonoid G₀` という instance が供給する。

    meadow との違いは要求している式の「層」にある：`x·(x·x⁻¹) = x` は Mathlib では
    型クラスの member ではなく定理である。その差を法則検査側に測らせるため、
    ここでは値を立てる 3 演算だけを持つ。
    """

    __slots__ = ("value",)

    def __init__(self, value: Number):
        self.value = as_fraction(value)

    @classmethod
    def of(cls, value: Number) -> GroupWithZero:
        return cls(value)

    def inverse(self) -> GroupWithZero:
        return GroupWithZero(Fraction(0) if self.value == 0 else 1 / self.value)

    def multiply(self, other: GroupWithZero) -> GroupWithZero:
        return GroupWithZero(self.value * other.value)

    def divide(self, other: GroupWithZero) -> GroupWithZero:
        return self.multiply(other.inverse())

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, GroupWithZero):
            return NotImplemented
        return self.value == other.value

    def __repr__(self) -> str:
        return f"{self.value}"


_ADDITIONAL = "<a>"


class CommonMeadow:
    """台 Q ∪ {a} に `0⁻¹=a` を足した common meadow。

    a は加算・乗法・逆元・符号反転のすべてに伝播する（原典の公理 (14) と
    派生則 e14–e16）。そのため `0·x=0` は a について成り立たない。
    """

    __slots__ = ("value",)

    def __init__(self, value: Number | str):
        self.value = _ADDITIONAL if value == _ADDITIONAL else as_fraction(value)

    @classmethod
    def of(cls, value: Number) -> CommonMeadow:
        return cls(value)

    @property
    def is_additional(self) -> bool:
        return self.value == _ADDITIONAL

    def inverse(self) -> CommonMeadow:
        if self.is_additional:
            return CommonMeadow(_ADDITIONAL)
        return CommonMeadow(_ADDITIONAL if self.value == 0 else 1 / self.value)

    def add(self, other: CommonMeadow) -> CommonMeadow:
        if self.is_additional or other.is_additional:
            return CommonMeadow(_ADDITIONAL)
        return CommonMeadow(self.value + other.value)

    def multiply(self, other: CommonMeadow) -> CommonMeadow:
        if self.is_additional or other.is_additional:
            return CommonMeadow(_ADDITIONAL)
        return CommonMeadow(self.value * other.value)

    def divide(self, other: CommonMeadow) -> CommonMeadow:
        return self.multiply(other.inverse())

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, CommonMeadow):
            return NotImplemented
        return self.value == other.value

    def __repr__(self) -> str:
        return "a" if self.is_additional else f"{self.value}"


# ---------------------------------------------------------------- wheels


class Wheel:
    """Carlström の wheel of fractions `⊙_S Q`（S = Q の非零元）。

    元は `[x, y]`、`/[x,y]=[y,x]`、`a/b := a·/b` で常に定義される。
    同値は `(x,y) ~ (x',y') ⟺ ∃s,s'∈S: (sx,sy)=(s'x',s'y')`。
    **交差積 `xy'=x'y` へ単純化してはいけない** — `0·1=1·0` で `[0,0]=[1,1]` に
    潰れてしまい、0÷0=1 が同値関係から出てしまったように見える。
    """

    __slots__ = ("numerator", "denominator")

    def __init__(self, numerator: Number, denominator: Number):
        self.numerator = as_fraction(numerator)
        self.denominator = as_fraction(denominator)

    @classmethod
    def of(cls, value: Number) -> Wheel:
        return cls(value, 1)

    @classmethod
    def nullity(cls) -> Wheel:
        """`⊥ := 0/0`。1 でも ∞ でもない元として残る。"""
        return cls(0, 0)

    @classmethod
    def infinity(cls) -> Wheel:
        """`∞ := 1/0`。"""
        return cls(1, 0)

    def equivalent(self, other: Wheel) -> bool:
        if self.is_nullity or other.is_nullity:
            return self.is_nullity and other.is_nullity
        return self.numerator * other.denominator == other.numerator * self.denominator

    @property
    def is_nullity(self) -> bool:
        return self.numerator == 0 and self.denominator == 0

    def reciprocal(self) -> Wheel:
        return Wheel(self.denominator, self.numerator)

    def multiply(self, other: Wheel) -> Wheel:
        return Wheel(self.numerator * other.numerator, self.denominator * other.denominator)

    def divide(self, other: Wheel) -> Wheel:
        return self.multiply(other.reciprocal())

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Wheel):
            return NotImplemented
        return self.equivalent(other)

    @property
    def zero_annihilates(self) -> bool:
        """`0·x = 0` がこの元で保つか。⊥ と ∞ で壊れる。"""
        return Wheel.of(0).multiply(self) == Wheel.of(0)

    def __repr__(self) -> str:
        return f"[{self.numerator},{self.denominator}]"


# ---------------------------------------------------------------- 台（transreal 用）


class Quad:
    """`a + b√2` を厳密に保つ Q(√2) の元。

    台拡法の効果を見るために置く。float は 0 判定と符号判定を汚すので使わない
    （transreal の [A23]/[A24] は `a>0` と `a=0` を引く）。
    """

    __slots__ = ("a", "b")

    def __init__(self, a: Number, b: Number = 0):
        self.a = as_fraction(a)
        self.b = as_fraction(b)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Quad):
            return self.a == other.a and self.b == other.b
        if isinstance(other, (Fraction, int)):
            return self.a == as_fraction(other) and self.b == 0
        return NotImplemented

    def __hash__(self) -> int:
        return hash((self.a, self.b))

    def __repr__(self) -> str:
        if self.b == 0:
            return f"{self.a}"
        if self.a == 0:
            return "√2" if self.b == 1 else f"({self.b})√2"
        return f"{self.a}+({self.b})√2"


class RationalField:
    """台 Q。既存の比較表が使う側。"""

    name = "Q"

    @staticmethod
    def number(value) -> Fraction:
        return as_fraction(value)

    @staticmethod
    def add(left, right):
        return left + right

    @staticmethod
    def multiply(left, right):
        return left * right

    @staticmethod
    def negate(value):
        return -value

    @staticmethod
    def inverse(value):
        return 1 / value

    @staticmethod
    def is_zero(value) -> bool:
        return value == 0

    @staticmethod
    def positive(value) -> bool:
        return value > 0

    @staticmethod
    def less(left, right) -> bool:
        return left < right

    @staticmethod
    def show(value) -> str:
        return f"{value}"


class QuadraticField:
    """台 Q(√2)。`R` の代数的部分体として、台を有理数から拡げた場合の実測用。

    原典 §2.2 は `R = Rᵀ \\ {−∞, ∞, Φ}` を実数に取るが、Q(√2) で閉じる演算だけなら
    台を拡げても同じ規則が走る。ここは**真の R ではない**（可算・非完備）ので、
    極限・順序完備性・超越関数はこの台では測れない。
    """

    name = "Q(√2)"

    @staticmethod
    def number(value):
        return value if isinstance(value, Quad) else Quad(value)

    @staticmethod
    def add(left, right):
        left, right = QuadraticField.number(left), QuadraticField.number(right)
        return Quad(left.a + right.a, left.b + right.b)

    @staticmethod
    def multiply(left, right):
        left, right = QuadraticField.number(left), QuadraticField.number(right)
        return Quad(left.a * right.a + 2 * left.b * right.b,
                    left.a * right.b + left.b * right.a)

    @staticmethod
    def negate(value):
        return Quad(-value.a, -value.b)

    @staticmethod
    def inverse(value):
        # `1/(a+b√2) = (a−b√2)/(a²−2b²)`。分母は √2 が無理数なので非零。
        norm = value.a * value.a - 2 * value.b * value.b
        if norm == 0:
            raise ValueError("ノルムがゼロ")
        return Quad(value.a / norm, -value.b / norm)

    @staticmethod
    def is_zero(value) -> bool:
        return value.a == 0 and value.b == 0

    @staticmethod
    def positive(value) -> bool:
        """`a + b√2 > 0` を二乗比較で厳密に決める（両辺が正のときだけ二乗してよい）。"""
        a, b = value.a, value.b
        if b == 0:
            return a > 0
        if a == 0:
            return b > 0
        if a > 0 and b > 0:
            return True
        if a < 0 and b < 0:
            return False
        if a > 0:  # b < 0: a > −b√2 ⟺ a² > 2b²
            return a * a > 2 * b * b
        return 2 * b * b > a * a  # a < 0, b > 0: b√2 > −a ⟺ 2b² > a²

    @staticmethod
    def less(left, right) -> bool:
        return QuadraticField.positive(QuadraticField.add(left, QuadraticField.negate(right)))

    @staticmethod
    def show(value) -> str:
        return f"{value}"


class IntegerField:
    """台 Z（**体ではない**）。Q 選びの必然性がどこにあるかを見る対照。

    transreal の除算は [A17] `a÷b = a×b⁻¹` なので、台に `b⁻¹` が無いと閉じない。
    原典が台を実数にしているのは R が体だからで、**必要なのは R でなく体の側**。
    """

    name = "Z"

    @staticmethod
    def number(value):
        fraction = as_fraction(value)
        if fraction.denominator != 1:
            raise ValueError(f"台 Z に無い元: {fraction}")
        return fraction

    @staticmethod
    def add(left, right):
        return left + right

    @staticmethod
    def multiply(left, right):
        return left * right

    @staticmethod
    def negate(value):
        return -value

    @staticmethod
    def inverse(value):
        if value in (Fraction(1), Fraction(-1)):
            return value
        raise ValueError(f"台 Z に逆元が無い: 1/{value}")

    @staticmethod
    def is_zero(value) -> bool:
        return value == 0

    @staticmethod
    def positive(value) -> bool:
        return value > 0

    @staticmethod
    def less(left, right) -> bool:
        return left < right

    @staticmethod
    def show(value) -> str:
        return f"{value}"


# ---------------------------------------------------------------- transreal


class Transreal:
    """Anderson/Völker/Adams の transreal 数 `台 ∪ {−∞, ∞, Φ}`。

    原典 *Perspex Machine VIII: Axioms of Transreal Arithmetic*（SPIE 6499, 2007）の
    公理をそのまま移す。既定の台は Q で、§2.2 の `R = Rᵀ \\ {−∞, ∞, Φ}` に対応させ、
    他の三体系と標本を揃えるため。`field=` で台を差し替えられる
    （`QuadraticField` は Q(√2)、**真の R ではない**点はそちらの docstring 参照）。

    割当元は `kind` で判別する（`q` = 台の元, `inf`, `ninf`, `phi` = nullity）。
    使う公理・定理:
      - [A17] `a÷b = a×b⁻¹`（除算は逆元で定義、部分演算にしない）
      - [A20] `0⁻¹ = ∞`、[T69] `∞⁻¹ = 0`（[T73] は [A20]+[A19] からの導出を示す）、
        [A21] `(−∞)⁻¹ = 0`、[A22] `Φ⁻¹ = Φ`
      - [A16] `∞×0 = Φ`、[A15] `Φ×a = Φ`、[A23] `∞×a = ∞ ⇔ a>0`、
        [A24] `∞×a = −∞ ⇔ 0>a`、[T38] `−∞×∞ = −∞`
      - [A4] `Φ+a = Φ`、[A5] `a+∞ = ∞ : a≠−∞,Φ`、[A9] `−Φ = Φ`、
        [A11] `∞−∞ = Φ`、[T54]/[T55] で場合分けを閉じる
    §4 は等価な与え方を明示している: `∞ = k/0 (k>0)`、`−∞ = k/0 (k<0)`、
    **`Φ = k/0 (k=0)`** — これが `0÷0 = Φ` の原典文言。
    """

    __slots__ = ("kind", "value", "field")

    def __init__(self, kind: str, value: Number = 0, field=RationalField):
        if kind not in ("q", "inf", "ninf", "phi"):
            raise ValueError(f"未知の transreal 元 {kind!r}")
        self.kind = kind
        self.field = field
        self.value = field.number(value) if kind == "q" else Fraction(0)

    @classmethod
    def of(cls, value: Number, field=RationalField) -> Transreal:
        return cls("q", value, field)

    @classmethod
    def zero(cls, field=RationalField) -> Transreal:
        return cls.of(0, field)

    @classmethod
    def one(cls, field=RationalField) -> Transreal:
        return cls.of(1, field)

    @classmethod
    def nullity(cls) -> Transreal:
        """`Φ := 0/0`（§4）。[T19] `0 ≠ Φ`, [T28] `1 ≠ Φ` で 0 とも 1 とも別の元。"""
        return cls("phi")

    @classmethod
    def infinity(cls) -> Transreal:
        return cls("inf")

    @classmethod
    def negative_infinity(cls) -> Transreal:
        return cls("ninf")

    @property
    def is_phi(self) -> bool:
        return self.kind == "phi"

    @property
    def is_infinite(self) -> bool:
        return self.kind in ("inf", "ninf")

    def negate(self) -> Transreal:
        if self.kind == "q":
            return Transreal("q", self.field.negate(self.value), self.field)
        if self.kind == "inf":
            return Transreal("ninf")
        if self.kind == "ninf":
            return Transreal("inf")
        return Transreal("phi")  # [A9]

    def reciprocal(self) -> Transreal:
        if self.kind == "phi":
            return Transreal("phi")  # [A22]
        if self.kind in ("inf", "ninf"):
            return Transreal("q", 0, self.field)  # [T69] / [A21]
        if self.field.is_zero(self.value):
            return Transreal("inf")  # [A20]
        return Transreal("q", self.field.inverse(self.value), self.field)

    def add(self, other: Transreal) -> Transreal:
        if self.is_phi or other.is_phi:
            return Transreal("phi")  # [A4]
        if self.is_infinite and other.is_infinite:
            # [A5] 同種はそのまま、[A11]/[T52] ∞ と −∞ の和は Φ。
            return Transreal("phi" if self.kind != other.kind else self.kind)
        if self.is_infinite or other.is_infinite:
            return Transreal(self.kind if self.is_infinite else other.kind)  # [A5]
        return Transreal("q", self.field.add(self.value, other.value), self.field)

    def multiply(self, other: Transreal) -> Transreal:
        if self.is_phi or other.is_phi:
            return Transreal("phi")  # [A15]
        if self.is_infinite and other.is_infinite:
            # [A23] ∞×∞=∞（[A25] ∞>0）、[T38] −∞×∞=−∞、(−∞)×(−∞)=∞（[A13] で (−1)²×∞×∞）。
            return Transreal("inf" if self.kind == other.kind else "ninf")
        if self.is_infinite or other.is_infinite:
            inf, finite = (self, other) if self.is_infinite else (other, self)
            if finite.field.is_zero(finite.value):
                return Transreal("phi")  # [A16] / [T8]
            # [A23]/[A24] を有限元の符号で引き、[T30] −∞ = (−1)×∞ で反転させる。
            agrees = (inf.kind == "inf") == finite.field.positive(finite.value)
            return Transreal("inf" if agrees else "ninf")
        return Transreal("q", self.field.multiply(self.value, other.value), self.field)

    def subtract(self, other: Transreal) -> Transreal:
        return self.add(other.negate())  # [A6]

    def divide(self, other: Transreal) -> Transreal:
        return self.multiply(other.reciprocal())  # [A17]

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Transreal):
            return NotImplemented
        if self.kind != other.kind:
            return False
        return self.kind != "q" or self.value == other.value

    def __hash__(self) -> int:
        return hash((self.kind, self.value))

    def __lt__(self, other: Transreal) -> bool:
        """[A26] `a−b>0 ⇔ a>b` を quadrachotomy [A30] で読む。Φ はどちらでもない。"""
        if self.is_phi or other.is_phi:
            return False  # [T48]/[T49]
        order = {"ninf": 0, "q": 1, "inf": 2}
        if order[self.kind] != order[other.kind]:
            return order[self.kind] < order[other.kind]
        if self.kind == "q":
            return self.field.less(self.value, other.value)
        return False

    def positive(self) -> bool:
        """[A30] の 4 分岐のうち `a>0` に立つかな（Φ は立たない）。"""
        if self.kind == "inf":
            return True  # [A25]
        if self.kind != "q":
            return False
        return self.field.positive(self.value)

    def __repr__(self) -> str:
        if self.kind == "q":
            return self.field.show(self.value)
        return {"inf": "∞", "ninf": "−∞", "phi": "Φ"}[self.kind]


# ---------------------------------------------------------------- Q(t) 共有揺らぎ


Poly = tuple[Fraction, ...]


def poly_trim(poly: tuple[Fraction | int, ...]) -> Poly:
    out = tuple(as_fraction(coef) for coef in poly)
    while len(out) > 1 and out[-1] == 0:
        out = out[:-1]
    return out


def poly_add(left: Poly, right: Poly) -> Poly:
    width = max(len(left), len(right))
    return poly_trim([(left[k] if k < len(left) else Fraction(0))
                      + (right[k] if k < len(right) else Fraction(0)) for k in range(width)])


def poly_multiply(left: Poly, right: Poly) -> Poly:
    out = [Fraction(0)] * (len(left) + len(right) - 1)
    for i, a in enumerate(left):
        for j, b in enumerate(right):
            out[i + j] += a * b
    return poly_trim(out)


def poly_is_zero(poly: Poly) -> bool:
    return all(coef == 0 for coef in poly)


def poly_valuation(poly: Poly) -> int:
    """t で何回割れるか（最初の非零係数の次数）。ゼロ多項式は inf 扱いにしない。"""
    for power, coef in enumerate(poly):
        if coef != 0:
            return power
    raise ValueError("ゼロ多項式")


class PolyFraction:
    """多項式の比 `num/den` で元を持つ土台（`t` は未確定の揺らぎ／無限小）。

    Q(t) の対称平均 `R(f)` と非標準解析の `sh(f)` は**同じ位数比較**で決まる
    （主部の係数比）。だから `principal_part()` を共有し、系の違いは
    「表示 a をどの元で保持するか」と「0 で割れるか」の 2 点に落ちる。
    """

    def __init__(self, numerator: Poly, denominator: Poly):
        self.numerator = poly_trim(numerator)
        self.denominator = poly_trim(denominator)
        if self.denominator == (Fraction(0),):
            raise ValueError("真のゼロ（定数0多項式）で割っている")

    def add(self, other: PolyFraction) -> PolyFraction:
        return self.__class__(
            poly_add(poly_multiply(self.numerator, other.denominator),
                     poly_multiply(other.numerator, self.denominator)),
            poly_multiply(self.denominator, other.denominator),
        )

    def multiply(self, other: PolyFraction) -> PolyFraction:
        return self.__class__(poly_multiply(self.numerator, other.numerator),
                              poly_multiply(self.denominator, other.denominator))

    def divide(self, other: PolyFraction) -> PolyFraction:
        return self.__class__(poly_multiply(self.numerator, other.denominator),
                              poly_multiply(other.numerator, self.denominator))

    def is_zero_element(self) -> bool:
        return poly_is_zero(self.numerator)

    def evaluate_at(self, value: Number) -> Fraction:
        """代表式へ厳密代入する。分母の零点では、約分後に穴が埋まっても未定義。"""
        value = as_fraction(value)
        evaluated = []
        for poly in (self.numerator, self.denominator):
            result = Fraction(0)
            for coef in reversed(poly):
                result = result * value + coef
            evaluated.append(result)
        numerator, denominator = evaluated
        if denominator == 0:
            raise ValueError("代入点で分母が 0 になる")
        return numerator / denominator

    def principal_part(self) -> Fraction:
        """位数比較で主部を出す。厳密ゼロ分子は valuation を見ずに 0。

        `0/t` は極を持たないので観測できる。これを `poly_valuation` の例外に
        混ぜると「観測拒否」と区別できなくなる。
        """
        if poly_is_zero(self.numerator):
            return Fraction(0)
        order_n = poly_valuation(self.numerator)
        order_d = poly_valuation(self.denominator)
        if order_n > order_d:
            return Fraction(0)
        if order_n < order_d:
            raise ValueError("両標本が有限極限を持たない（対称平均だけでは有限に出る）")
        return self.numerator[order_n] / self.denominator[order_d]

    @property
    def observable(self) -> bool:
        try:
            self.principal_part()
        except ValueError:
            return False
        return True

    def __eq__(self, other: object) -> bool:
        """比較は**同一の系の中**でだけ行う（Q(t) と `*ℝ` を同じ土台で混ぜない）。"""
        if type(other) is not type(self):
            return NotImplemented
        return poly_multiply(self.numerator, other.denominator) == \
            poly_multiply(other.numerator, self.denominator)

    def __repr__(self) -> str:
        return f"({self._show(self.numerator)})/({self._show(self.denominator)})"

    @staticmethod
    def _show(poly: Poly) -> str:
        terms = [f"{coef}" if power == 0 else f"{coef}*t^{power}"
                 for power, coef in enumerate(poly) if coef != 0]
        return " + ".join(terms) if terms else "0"


class SharedArc(PolyFraction):
    """表示 a を `a+t` の有理関数状態として保つ Q(t) 型。

    観測は対称平均 `R(f)=lim[ε→0⁺](f(ε)+f(−ε))/2` を、**両標本がそれぞれ有限極限を
    持つときだけ** Adopt する。`1/t` の対称平均は 0 に有限で出るが、片側ずつは発散する
    ので採用しない。この安定条件は対称平均とは別の規約である点に注意。
    """

    __slots__ = ()

    @classmethod
    def of(cls, value: Number) -> SharedArc:
        """a ↦ a + t。表示0も非零元 t として入る。"""
        return cls((as_fraction(value), Fraction(1)), (Fraction(1),))

    @classmethod
    def constant(cls, value: Number) -> SharedArc:
        return cls((as_fraction(value),), (Fraction(1),))

    @classmethod
    def variable(cls) -> SharedArc:
        return cls((Fraction(0), Fraction(1)), (Fraction(1),))

    def observe(self) -> Fraction:
        """対称平均 `R(f)`。`principal_part()` と同じ位数比較で決まる（土台を共有）。"""
        return self.principal_part()


class HyperReal(PolyFraction):
    """sh を有理係数の有理関数で模した限定モデル。超実数全体は構成しない。"""

    __slots__ = ()

    @classmethod
    def of(cls, value: Number) -> HyperReal:
        """a ↦ 定数多項式 `a`（標準元）。無限小は混じらない。"""
        return cls((as_fraction(value),), (Fraction(1),))

    @classmethod
    def variable(cls) -> HyperReal:
        """無限小 `ε`（0 でないのに任意の正の実数より小さい元）。"""
        return cls((Fraction(0), Fraction(1)), (Fraction(1),))

    def divide(self, other: HyperReal) -> HyperReal:
        if other.is_zero_element():
            raise ValueError("*ℝ は体なので 0 で割れない（sh の話以前に元が無い）")
        return super().divide(other)

    def sh(self) -> Fraction:
        """standard part。無限大の元は ValueError（`sh` が有限元専用であることが設計）。"""
        return self.principal_part()


class ClearBoard:
    """ゼロ除算を吸収状態 None に送る対照。0 に戻して再入力できる C/AC とは異なる。"""

    __slots__ = ("value",)

    def __init__(self, value: Number | None):
        self.value = None if value is None else as_fraction(value)

    @classmethod
    def of(cls, value: Number) -> ClearBoard:
        return cls(value)

    @property
    def cleared(self) -> bool:
        return self.value is None

    def _combine(self, other: ClearBoard, both) -> ClearBoard:
        if self.value is None or other.value is None:
            return ClearBoard(None)
        return ClearBoard(both(self.value, other.value))

    def add(self, other: ClearBoard) -> ClearBoard:
        return self._combine(other, lambda x, y: x + y)

    def multiply(self, other: ClearBoard) -> ClearBoard:
        return self._combine(other, lambda x, y: x * y)

    def divide(self, other: ClearBoard) -> ClearBoard:
        """0 で割ったら盤面を捨てる。消えた盤面での演算も捨てたまま。"""
        if other.value is None or other.value == 0:
            return ClearBoard(None)
        return self._combine(other, lambda x, y: x / y)

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, ClearBoard):
            return NotImplemented
        return self.value == other.value

    def __repr__(self) -> str:
        return "盤面消去" if self.value is None else str(self.value)


# ---------------------------------------------------------------- 比較表


_SYSTEM_CLASSES = {"Q0": InvolutiveMeadow, "mathlib": GroupWithZero, "Qa": CommonMeadow,
                   "wheel": Wheel, "transreal": Transreal, "Q(t)": SharedArc,
                   "sh": HyperReal, "clear": ClearBoard}


def _system_class(system: str):
    try:
        return _SYSTEM_CLASSES[system]
    except KeyError:
        raise ValueError(
            f"未知の系 {system!r}。使えるのは {', '.join(SYSTEMS)}") from None


def of(system: str, value: Number):
    return _system_class(system).of(value)


def multiply(system: str, left, right):
    return left.multiply(right)


def divide(system: str, left, right):
    return left.divide(right)


def describe(system: str, element) -> str:
    if isinstance(element, InvolutiveMeadow):
        return f"{element.value}"
    if isinstance(element, CommonMeadow):
        return "a" if element.is_additional else f"{element.value}"
    return f"{element}"


def inverse_holds_for_nonzero_divisors(system: str) -> bool:
    """b≠0 の範囲で `(a·b)÷b=a` と `(a÷b)·b=a` が厳密に戻るか。

    標本は `n/2`（n = −6..6）の有理数だけで、**b に ∞ や Φ は含まない**。
    transreal では b をそのどちらかに選ぶと逆演算が Φ に潰れるので、このセルが
    「無限大を除数にしない範囲での成立」を意味している点に注意
    （`tests/test_division_systems.py::TestTransreal` にその実測を固定した）。
    """
    values = [Fraction(n, 2) for n in range(-6, 7)]
    for a in values:
        for b in values:
            if b == 0:
                continue
            left, right = of(system, a), of(system, b)
            if divide(system, multiply(system, left, right), right) != left:
                return False
            if multiply(system, divide(system, left, right), right) != left:
                return False
    return True


def _suspicious_elements(system: str) -> tuple[tuple[str, object], ...]:
    """`0·x=0` を疑う元。標本の割り算では現れない元だけを挙げる。

    Q₀ は追加元を持たないので空。Q(t) の `t` は表示0を担う非零元で、
    状態のままでは `0·t` が t を共有した別の有理関数になる（観測すると 0）。
    transreal の `±∞, Φ` は原典 [T78] が「`0×a = Φ : a = ±∞, Φ`」で明示している。
    """
    if system == "Q0":
        return ()
    if system == "Qa":
        return (("a", CommonMeadow(_ADDITIONAL)),)
    if system == "wheel":
        return (("⊥", Wheel.nullity()), ("∞", Wheel.infinity()))
    if system == "transreal":
        return (("∞", Transreal.infinity()), ("−∞", Transreal.negative_infinity()),
                ("Φ", Transreal.nullity()))
    if system == "Q(t)":
        return (("t", SharedArc.variable()),)
    if system == "sh":
        # 無限小 ε と無限大 1/ε。`sh` は有限元専用なので 1/ε はそれ自体が観測外。
        return (("ε", HyperReal.variable()),
                ("1/ε", HyperReal.of(1).divide(HyperReal.variable())))
    return ()


def zero_annihilation_breaks_at(system: str) -> list[str]:
    """`0·x=0` が壊れる元を実測して並べる。Q₀ と Q(t) は壊れない（空列表）。

    transreal は `∞, −∞, Φ` の三つで壊れ、壊れた値は Φ になる。これは原典 [T78]
    「`0×a = a×0 = Φ : a = ±∞, Φ`」そのもので、wheels が ⊥ で見る構造と同じ。

    比較は表の他セルと同じ**観測レイヤー**で行う。Q(t) は状態の厳密等式では
    壊れて見えるが、それは `observe()` を通さない比較なので使わない。
    """
    _system_class(system)
    zero = of(system, 0)
    broken = []
    for name, element in _suspicious_elements(system):
        product = multiply(system, zero, element)
        if observe_or_name(system, product) != observe_or_name(system, zero):
            broken.append(name)
    return broken


EQUATION_CASES = ((6, 3), (0, 3), (3, 0), (0, 0))


def equation_solution_sets() -> list[str]:
    """台 Q で `b·x=a` を解いたときの解の個数。**どの系の規約にも依存しない軸**。

    割算を `b·x=a` に書き直すと、起きていることは `b=0 かつ a≠0`（解がない）と
    `b=0 かつ a=0`（全元が解）の非対称だけになる。系同士の差は「この二つのセルに
    値を割り当ててよいか」の規約として現れる。
    """
    rows = []
    for a, b in EQUATION_CASES:
        if b != 0:
            kind = "一意"
        elif a != 0:
            kind = "空"
        else:
            kind = "全域"
        rows.append(f"{a}÷{b}:{kind}")
    return rows


def returned_value_solves_equation(system: str) -> list[str]:
    """系が返した値 `v` をその系内の乗法で代入し、`b·v=a` が成立するか。

    比較は**型の等値**（wheels は交差積、Q(t) は多項式の同値）。交差積でも `⊥` と `0`
    は区別される（`Wheel.of(0).divide(Wheel.of(0)) != Wheel.of(0)`）ので、この列は読める。

    実測では**解集合が空のセルで、値を立てた四系は例外なく解でない値を返す**。
    Q(t) の `3÷0` が「満たす」なのは、商の状態 `(3+t)/t` に 0 を掛けると `3+t` に
    厳密に戻って観測できるからで、値を立てていることではない。
    """
    rows = []
    for a, b in EQUATION_CASES:
        try:
            quotient = divide(system, of(system, a), of(system, b))
        except Exception:
            rows.append(f"{a}÷{b}:値を返さない")
            continue
        solves = multiply(system, of(system, b), quotient) == of(system, a)
        hidden = hasattr(quotient, "observable") and not quotient.observable
        rows.append(f"{a}÷{b}:{'満たす' if solves else '満たさない'}"
                    + ("(商は観測拒否)" if hidden else ""))
    return rows


def observe_or_name(system: str, element) -> str:
    """表に出す値。`None` は「その系が元を作らない」ことを意味する。"""
    if element is None:
        return "値を返さない"
    if system == "Q(t)":
        return describe(system, element.observe()) if element.observable else "観測拒否"
    if system == "sh":
        return describe(system, element.sh()) if element.observable else "sh 無し（無限大）"
    return describe(system, element)


def transreal_inverse_holds(field, samples: list) -> bool:
    """指定した台で `b≠0` の逆演算を測る。標本に台固有の元を混ぜられる。

    既存の `inverse_holds_for_nonzero_divisors` は標本が有理数固定なので、
    **台を拡げた効果をこの関数で見る**（同じ `n/2` に √2 系を足して走る）。
    台が体のときだけ使うこと。逆元を持たない台では `divide` が ValueError を落とす
    （閉じなさは `transreal_closure` 側が数える）。
    """
    for a in samples:
        for b in samples:
            if field.is_zero(field.number(b)):
                continue
            left, right = Transreal.of(a, field), Transreal.of(b, field)
            if left.divide(right).multiply(right) != left:
                return False
            if left.multiply(right).divide(right) != left:
                return False
    return True


def sh_standard_part_probe() -> dict:
    """第六の系 `*ℝ`+sh が**通すものと潰すもの**を測る。

    `sh` は環準同型だが単射ではない：`0 ≠ ε ≠ 2ε` なのに 3 つとも 0 に送る。
    0 割りを避けた代価として、無限小の階層を捨てている。`ring_probe.py` の語で
    言えば **sh の核が無限小全体**で、その範囲では区別が消える。
    """
    eps = HyperReal.variable()
    try:
        HyperReal.of(1).divide(eps).sh()
        infinite_has_sh = True
    except ValueError:
        infinite_has_sh = False
    return {
        "epsilon_is_nonzero": not eps.is_zero_element(),
        "epsilon_differs_from_zero": eps != HyperReal.of(0),
        "sh_epsilon_over_epsilon": eps.divide(eps).sh(),
        "sh_of_multiples": [str(HyperReal.of(k).multiply(eps).sh()) for k in (0, 1, 2)],
        "infinite_element_has_no_sh": not infinite_has_sh,
    }


def sh_sequence_probe() -> dict:
    """ε=1/n の厳密な有限標本と主部を照合する。標本だけで収束は証明しない。"""
    eps = HyperReal.variable()
    two_eps = HyperReal.of(2).multiply(eps)
    square = eps.multiply(eps)
    cases = {
        "ε÷ε": eps.divide(eps),
        "ε÷(2ε)": eps.divide(two_eps),
        "ε²÷ε": square.divide(eps),
        "(2+ε)÷(1+ε)": HyperReal.of(2).add(eps).divide(HyperReal.of(1).add(eps)),
        "1÷ε": HyperReal.of(1).divide(eps),
    }
    ns = (10, 100, 1000)
    return {
        "n": list(ns),
        "rows": {
            name: {
                "samples": [str(element.evaluate_at(Fraction(1, n))) for n in ns],
                "sh": str(element.sh()) if element.observable else None,
            }
            for name, element in cases.items()
        },
    }


def zero_representative(system: str) -> tuple[str, object] | None:
    """系が「表示 0 の代わりに割ってよい」と認める元。**持たない系は None**。

    Q(t) は表示 a を `a+t` に揺らすので `t` が 0 の代表、sh は標準元 a のまま別に
    無限小 `ε` を置く。残る 5 系は挿げ替え先を持たないので、真の 0 を割った結果を
    そのまま数えることになる。
    """
    if system == "Q(t)":
        return ("t", SharedArc.variable())
    if system == "sh":
        return ("ε", HyperReal.variable())
    return None


REPRESENTATION_SAMPLES = (2, 3)


def representative_restoration(system: str, samples=REPRESENTATION_SAMPLES) -> dict:
    """`(a·x)÷x` が `a` を取り戻すか。x を 0 の代表に挿げ替えた利益を 1 セルに落とす。

    比較は 2 段ある。`strict` は**元の厳密一致**（`of(system, a)` と交差積で同値）、
    `rows` に出す値は他セルと同じ観測レイヤー。逆順 `(a÷x)·x` は sh で `a÷ε` が無限大に
    なって `sh` が無いので測らない（`sh_standard_part_probe` 側で確認済み）。
    """
    rep = zero_representative(system)
    name, x = rep if rep else ("0", of(system, 0))
    rows, hits, strict = [], 0, 0
    for a in samples:
        target = of(system, a)
        try:
            restored = divide(system, multiply(system, target, x), x)
        except ValueError:
            rows.append(f"{a}: 元を作らない")
            continue
        landed = observe_or_name(system, restored)
        exact = restored == target
        hits += landed == observe_or_name(system, target)
        strict += bool(exact)
        rows.append(f"{a}: 元 {restored!r} → {landed}"
                    + ("（厳密一致）" if exact else ""))
    return {
        "representative": name,
        "has_representative": rep is not None,
        "rows": rows,
        "rate": f"{hits}/{len(samples)}",
        "strict_rate": f"{strict}/{len(samples)}",
    }


def transreal_cells(field=RationalField, extra: list | None = None) -> dict:
    """transreal の表のセルを指定した台で実測する（`build_matrix` と同じ規則）。

    `extra` は台固有の標本。Q(√2) なら `[√2]` を渡すと、有理数標本だけでは
    見えない閉包性が逆演算のセルに効くかを確認できる。
    """
    samples = [Fraction(n, 2) for n in range(-6, 7)] + list(extra or [])
    six = Transreal.of(6, field).divide(Transreal.of(3, field))
    zero_over_zero = Transreal.of(0, field).divide(Transreal.of(0, field))
    one_over_zero = Transreal.of(1, field).divide(Transreal.of(0, field))
    restored = Transreal.of(2, field).multiply(Transreal.of(0, field)).divide(Transreal.of(0, field))
    broken = []
    for name, element in (("∞", Transreal.infinity()), ("−∞", Transreal.negative_infinity()),
                          ("Φ", Transreal.nullity())):
        if Transreal.of(0, field).multiply(element) != Transreal.of(0, field):
            broken.append(name)
    return {
        "field": field.name,
        "six_divided_by_three": repr(six),
        "six_divided_by_three_is_two": six == Transreal.of(2, field),
        "zero_divided_by_zero": repr(zero_over_zero),
        "zero_divided_by_zero_is_one": zero_over_zero == Transreal.of(1, field),
        "one_divided_by_zero": repr(one_over_zero),
        "two_times_zero_over_zero": repr(restored),
        "inverse_holds_for_nonzero_divisors": transreal_inverse_holds(field, samples),
        "zero_annihilation_breaks_at": broken,
    }


def transreal_closure(field, pairs: list[tuple[Number, Number]]) -> list[str]:
    """[A17] の割り算が台で閉じるか。閉じない式を `a÷b: 理由` で並べる。

    台が体のときは空列表。`IntegerField`（Z）では 6÷3 ですら落ちる —
    transreal が要求するのは台が R であることではなく**体であること**だとわかる。
    """
    broken = []
    for a, b in pairs:
        try:
            Transreal.of(a, field).divide(Transreal.of(b, field))
        except ValueError as exc:
            broken.append(f"{a}÷{b}: {exc}")
    return broken


def _divide_from(system: str, left, b: Number):
    """既に作った元 `left` を `b` で割り、元が作れなければ None を返す。

    例外を握り潰すのではなく、**系が元を立てない**というセルの第 4 の状態として扱う
    （`*ℝ` は体なので 0 割りが元を作らない）。
    """
    try:
        return divide(system, left, of(system, b))
    except ValueError:
        return None


def _divide_or_none(system: str, a: Number, b: Number):
    return _divide_from(system, of(system, a), b)


def build_matrix() -> dict[str, dict[str, str | bool | list[str]]]:
    check_system_registry()
    matrix: dict[str, dict[str, str | bool | list[str]]] = {}
    for system in SYSTEMS:
        six = _divide_or_none(system, 6, 3)
        zero_over_zero = _divide_or_none(system, 0, 0)
        one_over_zero = _divide_or_none(system, 1, 0)
        restored = _divide_from(system, multiply(system, of(system, 2), of(system, 0)), 0)
        rep = representative_restoration(system)
        matrix[system] = {
            "six_divided_by_three": observe_or_name(system, six),
            "six_divided_by_three_is_two": _matches_two(system, six),
            "zero_divided_by_zero": observe_or_name(system, zero_over_zero),
            "zero_divided_by_zero_is_one": _matches_one(system, zero_over_zero),
            "one_divided_by_zero": observe_or_name(system, one_over_zero),
            "two_times_zero_over_zero": observe_or_name(system, restored),
            "representative_restoration":
                f"{rep['representative']} で {rep['rate']} 復元（厳密 {rep['strict_rate']}）",
            "inverse_holds_for_nonzero_divisors": inverse_holds_for_nonzero_divisors(system),
            "zero_annihilation_breaks_at": zero_annihilation_breaks_at(system),
            "solution_set_by_equation": equation_solution_sets(),
            "returned_value_solves_equation": returned_value_solves_equation(system),
            "zero_over_zero_one_needs": SYSTEM_NOTES[system],
        }
    return matrix


def _matches_two(system: str, element) -> bool:
    """Q(t) では**観測値**で比べる。状態 `(6+t)/(3+t)` は `2+t` と異なる有理関数だから、
    交差積での同値判定は 6÷3 で False になる（それは不一致ではなく細かさの違い）。"""
    if system == "Q(t)":
        return element.observable and element.observe() == Fraction(2)
    return element == of(system, 2)


def _matches_one(system: str, element) -> bool:
    if system == "Q(t)":
        return element.observable and element.observe() == 1
    return element == of(system, 1)


SYSTEM_LABELS = {
    "Q0": "Q₀（involutive meadow）",
    "mathlib": "Mathlib `GroupWithZero`（Lean 4）",
    "Qa": "Q_a（common meadow）",
    "wheel": "wheels ⊙_S Q",
    "transreal": "transreal Rᵀ（Anderson ら）",
    "Q(t)": "Q(t) 共有揺らぎ",
    "sh": "`*ℝ` + sh（非標準解析）",
    "clear": "clear（盤面全消し）",
}

SYSTEM_NOTES = {
    "Q0": "系を自明化しなければならない",
    "mathlib": "`inv_zero` と `mul_inv_cancel` は両方 typeclass の member。掛け戻しの方は "
               "`a ≠ 0` を仮定に取らないと書けないが、掛けた元に戻す式は仮定なしで定理。"
               "`Nontrivial` を extends するので自明化に逃げられない",
    "Qa": "追加値 a を 1 と同一視すれば自明化",
    "wheel": "S に 0 を入れれば自明 wheel",
    "transreal": "Φ を 1 と同一視すれば自明化（[A15] Φ×a=Φ が [A14] 1×a=a と衝突）",
    "Q(t)": "分子と分母に同じ揺らぎ t を共有させる規約",
    "sh": "0÷0 は元が存在しない。1 を言うには 0 を 0 でない無限小 ε に差し替える（`ε÷ε=1`）",
    "clear": "盤面を捨てた時点で値が無い。1 を言うには消えた盤面を復活させる別 sort が要る",
}


def check_system_registry() -> None:
    """`SYSTEMS` と表の付属データ（ラベル・注記・クラス）の突合。

    系を増やしたときに欠落が黙って表から消えないための自己点検。
    """
    tables = (("label", SYSTEM_LABELS), ("note", SYSTEM_NOTES), ("class", _SYSTEM_CLASSES))
    missing = [f"{system}.{field}" for field, table in tables for system in SYSTEMS
               if system not in table]
    extra = [system for system in _SYSTEM_CLASSES if system not in SYSTEMS]
    if missing or extra:
        details = []
        if missing:
            details.append("不足 " + ", ".join(missing))
        if extra:
            details.append("SYSTEMS に無い " + ", ".join(extra))
        raise AssertionError("系の登録が不揃い（" + "／".join(details) + "）")


def matrix_as_json(path: Path) -> None:
    payload = {"labels": {system: SYSTEM_LABELS[system] for system in SYSTEMS},
               "matrix": build_matrix()}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="八体系で 6÷3 と 0÷0 を並べる")
    parser.add_argument("--json", type=Path, help="比較表を JSON に書き出す（表の出力は止める）")
    args = parser.parse_args()
    if args.json:
        matrix_as_json(args.json)
        print(f"比較表を書き出した: {args.json}")
        return
    print("八体系: 6÷3=2 を保ったまま 0÷0 がどちらに決まるか")
    print("同じディレクトリの zero_division_two_hints.py（152件）が網羅検証、"
          "hypotheses/zero-box.md が射程の整理。\n")
    print("b·x=a の解集合（どの系でも同じ軸）: "
          + "／".join(equation_solution_sets()) + "\n")
    for system, row in build_matrix().items():
        print(SYSTEM_LABELS[system])
        print(f"  6÷3 = {row['six_divided_by_three']}"
              f"（2 に一致: {row['six_divided_by_three_is_two']}）")
        print(f"  0÷0 = {row['zero_divided_by_zero']}"
              f"（1 に一致: {row['zero_divided_by_zero_is_one']}）")
        print(f"  1÷0 = {row['one_divided_by_zero']}")
        print(f"  (2×0)÷0 = {row['two_times_zero_over_zero']}")
        print(f"  0 の代表元 x で (a·x)÷x: {row['representative_restoration']}")
        print(f"  b≠0 の逆演算: 厳密成立 {row['inverse_holds_for_nonzero_divisors']}")
        broken = row["zero_annihilation_breaks_at"]
        print(f"  0·x=0 が壊れる元: {broken if broken else 'なし（保つ）'}")
        print("  返した値が b·v=a を満たす: "
              + "／".join(row["returned_value_solves_equation"]))
        print(f"  0÷0=1 を立てるには: {row['zero_over_zero_one_needs']}\n")
    print("読み方: 値を立てる四系（Q₀・Q_a・wheels・transreal）は 0÷0=1 のために系を潰す"
          "必要がある。transreal は 0÷0 を Φ に置く（[T28] で 1≠Φ）。"
          "Q(t) だけが潰さずに 1 を返すが、それは同じ揺らぎを共有させる規約と"
          "不安定な状態を観測から外す規約を代価として払った結果である。")
    print("読み方2: 解集合が空のセル（3÷0）では、値を立てた四系は例外なく"
          "方程式を満たさない値を返す。Q(t) だけが満たすが、これは商を観測せず"
          "状態のまま保つので壊れないのであって、値を立てた結果ではない。")
    print("読み方3: 値を立てない二系が増えた。`*ℝ`+sh は台が体なので 0 割りが元を作らず、"
          "clear は盤面を捨てる。どちらも 0÷0 に値を割り当てない代わりに、"
          "sh は無限小を 0 に潰し（下の probe）、clear は後続計算ごと捨てる。")
    probe = sh_standard_part_probe()
    print("\nsh（standard part）が通すものと潰すもの")
    print(f"  ε ≠ 0: {probe['epsilon_is_nonzero']}（元として 0 と異なる: "
          f"{probe['epsilon_differs_from_zero']}）")
    print(f"  sh(ε÷ε) = {probe['sh_epsilon_over_epsilon']}")
    print(f"  sh(0·ε), sh(1·ε), sh(2·ε) = {probe['sh_of_multiples']} ← 3 つとも 0 に潰れる")
    print(f"  無限大 1/ε に sh が無い: {probe['infinite_element_has_no_sh']}")
    print("  有限元上の sh は単射でない：無限小を 0 に送り、その範囲の区別が消える。")
    sequence = sh_sequence_probe()
    print(f"\nε=1/n の列との照合（n={sequence['n']}、有限標本は収束の証明ではない）")
    for name, row in sequence["rows"].items():
        standard = row["sh"] if row["sh"] is not None else "有限な sh 無し"
        print(f"  {name}: {row['samples']} / sh={standard}")

    print("\n0 の代表元 x を挿げ替えたときだけ (a·x)÷x が戻る（a=2,3）")
    for system in SYSTEMS:
        detail = representative_restoration(system)
        flag = "代表元あり" if detail["has_representative"] else "代表元なし（真の 0）"
        print(f"  {SYSTEM_LABELS[system]}: x={detail['representative']}（{flag}）")
        for line in detail["rows"]:
            print(f"    {line}")


if __name__ == "__main__":
    main()
