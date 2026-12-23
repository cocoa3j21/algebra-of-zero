"""標準の除算・箱状態の比・履歴復元・可逆化を分けて検証する。"""

import argparse
import math
import unittest
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction
from itertools import product

from calculator_zero_toy import (
    OPS,
    apply,
    constant_repeat,
    div_by_zero_as_subtraction,
    run,
)


@dataclass(frozen=True)
class DivisionSolutions:
    kind: str
    value: Fraction | None = None

    def contains(self, candidate):
        return self.kind == "all" or (
            self.kind == "unique" and candidate == self.value
        )


def division_solutions(a, b):
    a, b = Fraction(a), Fraction(b)
    if b != 0:
        return DivisionSolutions("unique", a / b)
    return DivisionSolutions("all" if a == 0 else "none")


@dataclass(frozen=True)
class BoxState:
    boxes: Fraction
    contents: Fraction

    def scale(self, factor):
        factor = Fraction(factor)
        return BoxState(factor * self.boxes, factor * self.contents)


def box_ratio(numerator, denominator):
    result = DivisionSolutions("all")
    for a, b in ((numerator.boxes, denominator.boxes),
                 (numerator.contents, denominator.contents)):
        coordinate = division_solutions(a, b)
        if coordinate.kind == "none":
            return coordinate
        if coordinate.kind == "unique":
            if result.kind == "unique" and result.value != coordinate.value:
                return DivisionSolutions("none")
            result = coordinate
    return result


@dataclass(frozen=True)
class ScaleBox:
    coefficient: Fraction
    order: int

    def __post_init__(self):
        coefficient = Fraction(self.coefficient)
        if coefficient == 0:
            raise ValueError("真のゼロは非ゼロのスケール箱とは区別する")
        object.__setattr__(self, "coefficient", coefficient)

    def multiply(self, other):
        return ScaleBox(self.coefficient * other.coefficient,
                        self.order + other.order)

    def divide(self, other):
        return ScaleBox(self.coefficient / other.coefficient,
                        self.order - other.order)

    def evaluate(self, epsilon):
        return self.coefficient * Fraction(epsilon) ** self.order

    def finite_part(self):
        if self.order < 0:
            return None
        return self.coefficient if self.order == 0 else Fraction(0)


def leading_box(number):
    number = Fraction(number)
    return ScaleBox(number, 0) if number != 0 else ScaleBox(1, 1)


def uniform_box_value(number, epsilon):
    return Fraction(number) + Fraction(epsilon)


@dataclass(frozen=True)
class RationalLimit:
    kind: str
    value: Fraction | None = None


def polynomial_ratio_limit(numerator, denominator):
    leading_num = next(((power, Fraction(value))
                        for power, value in enumerate(numerator) if value != 0), None)
    leading_den = next(((power, Fraction(value))
                        for power, value in enumerate(denominator) if value != 0), None)
    if leading_den is None:
        return RationalLimit("undefined")
    if leading_num is None or leading_num[0] > leading_den[0]:
        return RationalLimit("finite", Fraction(0))
    if leading_num[0] < leading_den[0]:
        return RationalLimit("divergent")
    return RationalLimit("finite", leading_num[1] / leading_den[1])


@dataclass(frozen=True)
class NormalizedBox:
    value: Fraction

    def __post_init__(self):
        object.__setattr__(self, "value", Fraction(self.value))

    @property
    def polynomial(self):
        return self.value, Fraction(1)

    @classmethod
    def from_polynomial_ratio(cls, numerator, denominator=(1,)):
        result = polynomial_ratio_limit(numerator, denominator)
        if result.kind != "finite":
            raise ValueError(f"有限の箱に正規化できない: {result.kind}")
        return cls(result.value)

    def add(self, other):
        return self.from_polynomial_ratio((self.value + other.value, 2))

    def subtract(self, other):
        return self.from_polynomial_ratio((self.value - other.value,))

    def multiply(self, other):
        return self.from_polynomial_ratio((self.value * other.value,
                                           self.value + other.value, 1))

    def divide(self, other):
        return self.from_polynomial_ratio(self.polynomial, other.polynomial)


@dataclass(frozen=True)
class IntrinsicBox:
    coefficient: Fraction
    exponent: Fraction

    def __post_init__(self):
        coefficient = Fraction(self.coefficient)
        if coefficient <= 0:
            raise ValueError("箱の乗法群は正の係数を持つ")
        object.__setattr__(self, "coefficient", coefficient)
        object.__setattr__(self, "exponent", Fraction(self.exponent))

    @classmethod
    def from_number(cls, number):
        number = Fraction(number)
        return cls(max(number, Fraction(1)), min(number - 1, Fraction(0)))

    def multiply(self, other):
        return IntrinsicBox(self.coefficient * other.coefficient,
                            self.exponent + other.exponent)

    def divide(self, other):
        return IntrinsicBox(self.coefficient / other.coefficient,
                            self.exponent - other.exponent)

    def decoded_value(self):
        log_value = math.log(self.coefficient) + float(self.exponent)
        return max(math.exp(log_value), 1) + min(log_value, 0)


def polynomial_add(left, right):
    return tuple((left[k] if k < len(left) else 0)
                 + (right[k] if k < len(right) else 0)
                 for k in range(max(len(left), len(right))))


def polynomial_multiply(left, right):
    coefficients = [Fraction(0)] * (len(left) + len(right) - 1)
    for i, a in enumerate(left):
        for j, b in enumerate(right):
            coefficients[i + j] += a * b
    return tuple(coefficients)


def polynomial_value(coefficients, epsilon):
    return sum((coefficient * Fraction(epsilon) ** power
                for power, coefficient in enumerate(coefficients)), Fraction(0))


@dataclass(frozen=True)
class StochasticRegularization:
    mean_limit: RationalLimit
    path_limits: tuple[RationalLimit, ...]
    outcomes: tuple

    @property
    def stable(self):
        return all(path.kind == "finite" for path in self.path_limits)

    def mean_at(self, epsilon):
        return sum((probability * polynomial_value(numerator, epsilon)
                    / polynomial_value(denominator, epsilon)
                    for probability, numerator, denominator in self.outcomes), Fraction(0))

    def absolute_mean_at(self, epsilon):
        return sum((probability * abs(polynomial_value(numerator, epsilon)
                                     / polynomial_value(denominator, epsilon))
                    for probability, numerator, denominator in self.outcomes), Fraction(0))


def stochastic_regularization(outcomes):
    outcomes = tuple(outcome for outcome in outcomes if outcome[0] > 0)
    mean_num, mean_den = (Fraction(0),), (Fraction(1),)
    paths = []
    for probability, numerator, denominator in outcomes:
        weighted_num = tuple(probability * coefficient for coefficient in numerator)
        mean_num = polynomial_add(polynomial_multiply(mean_num, denominator),
                                  polynomial_multiply(weighted_num, mean_den))
        mean_den = polynomial_multiply(mean_den, denominator)
        paths.append(polynomial_ratio_limit(numerator, denominator))
    return StochasticRegularization(polynomial_ratio_limit(mean_num, mean_den),
                                    tuple(paths), outcomes)


def noise_division_analysis(a, b, correlation=1, numerator_width=1, denominator_width=1):
    a, b, correlation = Fraction(a), Fraction(b), Fraction(correlation)
    numerator_width, denominator_width = Fraction(numerator_width), Fraction(denominator_width)
    if not -1 <= correlation <= 1:
        raise ValueError("相関は-1以上1以下")
    if numerator_width <= 0 or denominator_width <= 0:
        raise ValueError("揺らぎ幅は正の値")
    same, opposite = (1 + correlation) / 4, (1 - correlation) / 4
    joint = ((1, 1, same), (-1, -1, same),
             (1, -1, opposite), (-1, 1, opposite))
    return stochastic_regularization((probability, (a, numerator_width * z1),
                                      (b, denominator_width * z2))
                                     for z1, z2, probability in joint)


@dataclass(frozen=True)
class FluctuatingBox:
    value: Fraction

    def __post_init__(self):
        object.__setattr__(self, "value", Fraction(self.value))

    def samples(self, epsilon):
        epsilon = Fraction(epsilon)
        return self.value + epsilon, self.value - epsilon

    @classmethod
    def from_regularization(cls, result):
        if result.mean_limit.kind != "finite" or not result.stable:
            raise ValueError("有限で安定した確率正則化ではない")
        return cls(result.mean_limit.value)

    def add(self, other):
        result = stochastic_regularization((Fraction(1, 2),
                                             (self.value + other.value, 2 * sign), (1,))
                                            for sign in (1, -1))
        return self.from_regularization(result)

    def subtract(self, other):
        result = stochastic_regularization(((Fraction(1), (self.value - other.value,), (1,)),))
        return self.from_regularization(result)

    def multiply(self, other):
        result = stochastic_regularization((Fraction(1, 2),
                                             (self.value * other.value,
                                              sign * (self.value + other.value), 1), (1,))
                                            for sign in (1, -1))
        return self.from_regularization(result)

    def divide(self, other):
        return self.from_regularization(noise_division_analysis(self.value, other.value))


@dataclass(frozen=True, eq=False)
class RationalNoisePath:
    numerator: tuple
    denominator: tuple = (Fraction(1),)

    __hash__ = None

    def __post_init__(self):
        object.__setattr__(self, "numerator", tuple(Fraction(c) for c in self.numerator))
        object.__setattr__(self, "denominator", tuple(Fraction(c) for c in self.denominator))
        if not any(self.denominator):
            raise ValueError("ゼロ多項式を有理関数の分母にはできない")

    @property
    def invertible(self):
        return any(self.numerator)

    def __eq__(self, other):
        if not isinstance(other, RationalNoisePath):
            return NotImplemented
        left = polynomial_multiply(self.numerator, other.denominator)
        right = polynomial_multiply(other.numerator, self.denominator)
        return not any(polynomial_add(left, tuple(-c for c in right)))

    def add(self, other):
        numerator = polynomial_add(polynomial_multiply(self.numerator, other.denominator),
                                   polynomial_multiply(other.numerator, self.denominator))
        return RationalNoisePath(numerator,
                                 polynomial_multiply(self.denominator, other.denominator))

    def subtract(self, other):
        return self.add(RationalNoisePath(tuple(-c for c in other.numerator),
                                         other.denominator))

    def multiply(self, other):
        return RationalNoisePath(polynomial_multiply(self.numerator, other.numerator),
                                 polynomial_multiply(self.denominator, other.denominator))

    def divide(self, other):
        if not other.invertible:
            raise ValueError("真のゼロ状態には乗法逆元がない")
        return RationalNoisePath(polynomial_multiply(self.numerator, other.denominator),
                                 polynomial_multiply(self.denominator, other.numerator))

    def evaluate(self, t):
        return polynomial_value(self.numerator, t) / polynomial_value(self.denominator, t)

    def leading_term(self):
        if not self.invertible:
            return None
        numerator_order, numerator_coefficient = next((k, c) for k, c in enumerate(self.numerator) if c)
        denominator_order, denominator_coefficient = next((k, c) for k, c in enumerate(self.denominator) if c)
        return ScaleBox(numerator_coefficient / denominator_coefficient,
                        numerator_order - denominator_order)


@dataclass(frozen=True)
class DeferredNoiseBox:
    path: RationalNoisePath

    @classmethod
    def from_number(cls, value):
        return cls(RationalNoisePath((Fraction(value), Fraction(1))))

    @classmethod
    def constant(cls, value):
        return cls(RationalNoisePath((Fraction(value),)))

    @property
    def invertible(self):
        return self.path.invertible

    def add(self, other):
        return DeferredNoiseBox(self.path.add(other.path))

    def subtract(self, other):
        return DeferredNoiseBox(self.path.subtract(other.path))

    def multiply(self, other):
        return DeferredNoiseBox(self.path.multiply(other.path))

    def divide(self, other):
        return DeferredNoiseBox(self.path.divide(other.path))

    def samples(self, epsilon):
        return self.path.evaluate(Fraction(epsilon)), self.path.evaluate(-Fraction(epsilon))

    def regularization(self):
        return stochastic_regularization((Fraction(1, 2),
                                          tuple(c * sign**k for k, c in enumerate(self.path.numerator)),
                                          tuple(c * sign**k for k, c in enumerate(self.path.denominator)))
                                         for sign in (1, -1))

    def observe(self):
        result = self.regularization()
        if result.mean_limit.kind != "finite" or not result.stable:
            raise ValueError("最終状態に安定した有限の観測値がない")
        return result.mean_limit.value


@dataclass(frozen=True, eq=False)
class ProjectiveDirection:
    numerator: Fraction
    denominator: Fraction

    __hash__ = None

    def __post_init__(self):
        object.__setattr__(self, "numerator", Fraction(self.numerator))
        object.__setattr__(self, "denominator", Fraction(self.denominator))
        if self.numerator == 0 and self.denominator == 0:
            raise ValueError("[0:0]は射影方向ではない")

    def __eq__(self, other):
        if not isinstance(other, ProjectiveDirection):
            return NotImplemented
        return self.numerator * other.denominator == other.numerator * self.denominator

    def finite_value(self):
        if self.denominator == 0:
            return None
        return self.numerator / self.denominator


@dataclass(frozen=True)
class BlowUpPoint:
    numerator: Fraction
    denominator: Fraction
    direction: ProjectiveDirection

    def __post_init__(self):
        object.__setattr__(self, "numerator", Fraction(self.numerator))
        object.__setattr__(self, "denominator", Fraction(self.denominator))
        if self.numerator * self.direction.denominator != self.denominator * self.direction.numerator:
            raise ValueError("ブローアップの接続条件 A*V=B*U を満たさない")


@dataclass(frozen=True)
class BlowUpArc:
    numerator: RationalNoisePath
    denominator: RationalNoisePath

    def __post_init__(self):
        if not self.numerator.invertible and not self.denominator.invertible:
            raise ValueError("定数(0,0)の弧だけでは射影方向が一意に決まらない")
        for path in (self.numerator, self.denominator):
            leading = path.leading_term()
            if leading is not None and leading.order < 0:
                raise ValueError("極を持つ弧はアフィン平面の有限点へ持ち上げられない")

    def chart_coordinates(self, chart=None):
        numerator_lead, denominator_lead = self.numerator.leading_term(), self.denominator.leading_term()
        if chart is None:
            chart = "denominator" if denominator_lead is not None and (
                numerator_lead is None or denominator_lead.order <= numerator_lead.order
            ) else "numerator"
        if chart == "denominator":
            radial, slope = self.denominator, self.numerator.divide(self.denominator)
        elif chart == "numerator":
            radial, slope = self.numerator, self.denominator.divide(self.numerator)
        else:
            raise ValueError("未知のブローアップチャート")
        if polynomial_ratio_limit(slope.numerator, slope.denominator).kind != "finite":
            raise ValueError("このチャートの傾きは境界で有限にならない")
        return chart, radial, slope

    def lifted_point(self):
        chart, radial, slope = self.chart_coordinates()
        radial_value = polynomial_ratio_limit(radial.numerator, radial.denominator).value
        slope_value = polynomial_ratio_limit(slope.numerator, slope.denominator).value
        if chart == "denominator":
            return BlowUpPoint(radial_value * slope_value, radial_value,
                               ProjectiveDirection(slope_value, 1))
        return BlowUpPoint(radial_value, radial_value * slope_value,
                           ProjectiveDirection(1, slope_value))

    def reconstruct(self, chart=None):
        chart, radial, slope = self.chart_coordinates(chart)
        if chart == "denominator":
            return radial.multiply(slope), radial
        return radial, radial.multiply(slope)

    def quotient_path(self):
        return self.numerator.divide(self.denominator)


class _AdditionalValue:
    """common meadow の追加値 a。0 の逆元として生まれ、全演算に伝播する誤り要素。"""

    def __repr__(self):
        return "a"


ADDITIONAL = _AdditionalValue()


@dataclass(frozen=True)
class InvolutiveMeadow:
    """有理数に 0^{-1}=0 を加えた meadow。Bergstra-Ponse-Groote の Md (Table 1)。"""

    value: Fraction

    def __post_init__(self):
        object.__setattr__(self, "value", Fraction(self.value))

    def add(self, other):
        return InvolutiveMeadow(self.value + other.value)

    def negate(self):
        return InvolutiveMeadow(-self.value)

    def subtract(self, other):
        return self.add(other.negate())

    def multiply(self, other):
        return InvolutiveMeadow(self.value * other.value)

    def inverse(self):
        if self.value == 0:
            return InvolutiveMeadow(0)
        return InvolutiveMeadow(1 / self.value)

    def divide(self, other):
        return self.multiply(other.inverse())


@dataclass(frozen=True)
class CommonMeadow:
    """有理数に 0^{-1}=a を加えた common meadow。Bergstra-Ponse の Md_a (Table 2)。"""

    value: Fraction

    @classmethod
    def additional(cls):
        return cls(ADDITIONAL)

    @property
    def is_additional(self):
        return isinstance(self.value, _AdditionalValue)

    def __post_init__(self):
        if not self.is_additional:
            object.__setattr__(self, "value", Fraction(self.value))

    def add(self, other):
        if self.is_additional or other.is_additional:
            return CommonMeadow(ADDITIONAL)
        return CommonMeadow(self.value + other.value)

    def negate(self):
        return self if self.is_additional else CommonMeadow(-self.value)

    def subtract(self, other):
        return self.add(other.negate())

    def multiply(self, other):
        if self.is_additional or other.is_additional:
            return CommonMeadow(ADDITIONAL)
        return CommonMeadow(self.value * other.value)

    def inverse(self):
        if self.is_additional or self.value == 0:
            return CommonMeadow(ADDITIONAL)
        return CommonMeadow(1 / self.value)

    def divide(self, other):
        return self.multiply(other.inverse())


MEADOW_SAMPLE = (Fraction(-3), Fraction(-1), Fraction(-1, 2), Fraction(0),
                 Fraction(1, 2), Fraction(1), Fraction(2), Fraction(3), Fraction(6))


@dataclass(frozen=True)
class MathlibField:
    """Lean 4 の Mathlib が `GroupWithZero` に課す総除算を台 Q で再現したもの。

    実装は `inv_zero : 0⁻¹ = 0`（仮定なし）と
    `div_eq_mul_inv (a b : G₀) : a / b = a * b⁻¹` の 2 条文だけ。`mul_inv_cancel` は
    `Defs.lean` の `where` 節にもう 1 本並ぶ member（`inv_zero` とこの 2 本が唯一の
    直書き member）だが `a ≠ 0` を仮定に取る（無条件の定理ではない）ので、
    0 を含む値の定義には関与しない。

    値の選び方は `InvolutiveMeadow` と一字も違わない。別の型にしてあるのは、
    meadow 側が要求する 10 公理の多くが Mathlib では member でなく `Basic.lean` 側の
    定理として入るためで、その成立を継承ではなく別の型で測り直している。
    一次資料は 2026-12-22 閲覧の `Mathlib.Algebra.Field.Defs` に加えて、
    2026-12-23 に commit 5159a47 の `Mathlib/Algebra/GroupWithZero/Defs.lean` と
    `Basic.lean` をソースで確認した。
    """

    value: Fraction

    def __post_init__(self):
        object.__setattr__(self, "value", Fraction(self.value))

    def add(self, other):
        return MathlibField(self.value + other.value)

    def negate(self):
        return MathlibField(-self.value)

    def subtract(self, other):
        return self.add(other.negate())

    def multiply(self, other):
        return MathlibField(self.value * other.value)

    def inverse(self):
        if self.value == 0:
            return MathlibField(0)
        return MathlibField(1 / self.value)

    def divide(self, other):
        return self.multiply(other.inverse())


def mathlib_field_meadow_law_violations():
    """Mathlib の総除算が involutive meadow の10公理を台 Q で破るか。"""
    return meadow_law_violations(MathlibField)


def mathlib_field_derived_violations():
    """同じ型で導出則4式を破るか。Mathlib はこれを要求していないので対照になる。"""
    return meadow_derived_violations(MathlibField)


def mathlib_rational_cast_in_characteristic(modulus):
    """標数 p の体で Mathlib の総除算の規約が `1/p` をどこに着地させるかを再現する。

    `DivisionRing` は `ratCast : ℚ → K` を `↑q = q.num / q.den` で定義する（原典の
    `ratCast_def`）。Mathlib の doc は「正標数 p だと総除算の規約により
    `ratCast (1/p) = 1 / 0 = 0` に**強制される**」と明記している。Z/pZ 上で
    `div(a,b) = a·inv(b)`、`inv(0)=0` を走らせて、その帰結と掛け戻しの壊れを数える。
    """
    def inverse(value):
        return 0 if value % modulus == 0 else pow(value, -1, modulus)

    def divided(left, right):
        return (left * inverse(right)) % modulus

    rows = {
        "one_over_p": divided(1, modulus),
        "zero_over_p": divided(0, modulus),
        "restores_one": divided(1, modulus) * modulus % modulus == 1 % modulus,
        "one_over_successor": divided(1, modulus + 1),
        # 同じ式を標数 0 の台で測ると 0 に落ちない。壊れるのは除算でなく埋め込み側。
        "over_the_rationals": Fraction(1, modulus),
    }
    return rows


def involutive_meadow_violations():
    """標本の全三元組で Table 1 の10公理だけを調べ、破れた式名を返す。

    原典 Md は (x+y)+z=x+(y+z)、x·y=y·x、x+y=y+x、1·x=x、x+0=x、分配、
    x+(−x)=0、(x⁻¹)⁻¹=x、(x·y)·z=x·(y·z)、x·(x·x⁻¹)=x の10式。
    0·x=0 と (x·y)⁻¹=x⁻¹·y⁻¹ は公理でなく導出則なので、ここでは検査しない。
    """
    return meadow_law_violations(InvolutiveMeadow)


def meadow_law_violations(element_type):
    """台 Q の元を立てる any な型について、involutive meadow の10公理を機械検査する。

    `element_type` は `add` / `negate` / `multiply` / `inverse` を持つこと。
    由来の違う 2 型（Bergstra の Q₀ と Lean 4 の Mathlib 慣例）を同じ検査に掛けて
    区別しないため。
    """
    elements = [element_type(value) for value in MEADOW_SAMPLE]
    zero, one = element_type(0), element_type(1)
    violations = set()
    for x, y, z in product(elements, repeat=3):
        rules = {
            "add-assoc": x.add(y).add(z) == x.add(y.add(z)),
            "add-comm": x.add(y) == y.add(x),
            "add-identity": x.add(zero) == x,
            "add-inverse": x.add(x.negate()) == zero,
            "mul-assoc": x.multiply(y).multiply(z) == x.multiply(y.multiply(z)),
            "mul-comm": x.multiply(y) == y.multiply(x),
            "mul-identity": x.multiply(one) == x,
            "distribute": x.multiply(y.add(z)) == x.multiply(y).add(x.multiply(z)),
            "inverse-involutive": x.inverse().inverse() == x,
            "anti-associate": x.multiply(x.multiply(x.inverse())) == x,
        }
        violations.update(name for name, holds in rules.items() if not holds)
    return sorted(violations)


def involutive_meadow_derived_violations():
    """Table 1 から導出される4式が標本で保つか。公理ではなく定理側の検査である。"""
    return meadow_derived_violations(InvolutiveMeadow)


def meadow_derived_violations(element_type):
    """`zero_division_two_hints.py` が導出則として扱う4式を同じ標本で見る。"""
    elements = [element_type(value) for value in MEADOW_SAMPLE]
    zero = element_type(0)
    violations = set()
    for x, y in product(elements, repeat=2):
        rules = {
            "zero-annihilates": x.multiply(zero) == zero,
            "zero-inverse-is-zero": zero.inverse() == zero,
            "inverse-of-product": x.multiply(y).inverse() == x.inverse().multiply(y.inverse()),
            "inverse-of-negation": x.negate().inverse() == x.inverse().negate(),
        }
        violations.update(name for name, holds in rules.items() if not holds)
    return sorted(violations)


def common_meadow_violations():
    """標本と追加値 a の全三元組で Table 2 (v4) の14公理を調べ、破れた式名を返す。

    inverse-of-product は v4 では公理 (11)、fixed-point-of-one-plus-zero は (12)
    （v3 の (14) をより強い (12) に置き換えた、と改版履歴にある）、zero-inverse-is-a は (13)、
    a-propagates-through-addition は (14)。involutive 側と違ってここでは公理側の検査。
    """
    elements = [CommonMeadow(value) for value in MEADOW_SAMPLE] + [CommonMeadow.additional()]
    zero, one = CommonMeadow(0), CommonMeadow(1)
    additional = CommonMeadow.additional()
    violations = set()
    for x, y, z in product(elements, repeat=3):
        rules = {
            "add-assoc": x.add(y).add(z) == x.add(y.add(z)),
            "add-comm": x.add(y) == y.add(x),
            "add-identity": x.add(zero) == x,
            "zero-times-x-instead-of-zero": x.add(x.negate()) == zero.multiply(x),
            "mul-assoc": x.multiply(y).multiply(z) == x.multiply(y.multiply(z)),
            "mul-comm": x.multiply(y) == y.multiply(x),
            "mul-identity": x.multiply(one) == x,
            "distribute": x.multiply(y.add(z)) == x.multiply(y).add(x.multiply(z)),
            "double-negation": x.negate().negate() == x,
            "x-times-inverse": x.multiply(x.inverse()) == one.add(zero.multiply(x.inverse())),
            "inverse-of-product": x.multiply(y).inverse() == x.inverse().multiply(y.inverse()),
            "fixed-point-of-one-plus-zero": one.add(zero.multiply(x)).inverse() == one.add(zero.multiply(x)),
            "zero-inverse-is-a": zero.inverse() == additional,
            "a-propagates-through-addition": x.add(additional) == additional,
        }
        violations.update(name for name, holds in rules.items() if not holds)
    return sorted(violations)


def modular_zero_quotients(modulus):
    """Z/nZ の全逆元写像について 0÷0 = 0·inv(0) を列挙し、取り得る値の集合を返す。

    喩示であり Meadows の検証ではない。0·x=0 は環の吸収律そのものなので、
    inv(0) の選び方を選ぶ余地が初めから無い。Meadows の公理はここでは未使用。
    """
    return sorted({(0 * inverse_of_zero) % modulus
                   for inverse_of_zero in range(modulus)})


def zero_over_zero_equals_one_implementations(modulus):
    """上の列挙のうち 0÷0 = 1 mod n を実現する逆元写像の個数（n>1 では 0 件）。

    同じく喩示。0·inv(0)=0 と 1 が等しいかの実測で、n=1（自明環）だけ 1 件になる。
    """
    return sum(1 for inverse_of_zero in range(modulus)
               if (0 * inverse_of_zero) % modulus == 1 % modulus)


def cancellation_at_zero_forces_the_trivial_ring(modulus):
    """0÷0=1 と (x·0)÷0=x を同時に課したとき、Z/nZ の全元が 1 と一致するかを返す。

    左辺 0÷0 は逆元写像の選び方に依らず 0 なので、要求は「全元 = 1」に退化する。
    実測は Z/nZ の範囲に限る（n=1 で True、n=2..12 で False）。任意の meadow に
    関する定理をここで示したわけではない。
    """
    return all(value % modulus == 1 % modulus for value in range(modulus))


class WheelRing:
    """wheel of fractions ⊙_S A の台 A と、そこで可逆扱いする集合 S。

    witnesses() が None のとき S は「A の非零元全体」と解釈する（整域用の既定）。
    """

    def add(self, left, right):
        raise NotImplementedError

    def multiply(self, left, right):
        raise NotImplementedError

    def negative(self, element):
        raise NotImplementedError

    def equal(self, left, right):
        raise NotImplementedError

    @property
    def zero(self):
        raise NotImplementedError

    @property
    def one(self):
        raise NotImplementedError

    def witnesses(self):
        return None

    def describe(self, element):
        raise NotImplementedError


class RationalWheelRing(WheelRing):
    """A = Q。unit_set を渡すと S をその有限集合に限定でき、約分を抑えられる。"""

    def __init__(self, unit_set=None):
        self.unit_set = None if unit_set is None else tuple(Fraction(u) for u in unit_set)

    def add(self, left, right):
        return left + right

    def multiply(self, left, right):
        return left * right

    def negative(self, element):
        return -element

    def equal(self, left, right):
        return left == right

    @property
    def zero(self):
        return Fraction(0)

    @property
    def one(self):
        return Fraction(1)

    def witnesses(self):
        return self.unit_set

    def describe(self, element):
        return str(element)


class PolynomialWheelRing(WheelRing):
    """A = Q[t]。表示0を担う t は A の非零元なので、既定の S に含まれる。"""

    def __init__(self, unit_set=None):
        self.unit_set = (None if unit_set is None
                         else tuple(tuple(Fraction(c) for c in poly) for poly in unit_set))

    def add(self, left, right):
        return polynomial_add(left, right)

    def multiply(self, left, right):
        return polynomial_multiply(left, right)

    def negative(self, element):
        return tuple(-coefficient for coefficient in element)

    def equal(self, left, right):
        return not any(polynomial_add(left, self.negative(right)))

    @property
    def zero(self):
        return (Fraction(0),)

    @property
    def one(self):
        return (Fraction(1),)

    def witnesses(self):
        return self.unit_set

    def describe(self, element):
        terms = [str(coefficient) if power == 0 else f"{coefficient}*t^{power}"
                 for power, coefficient in enumerate(element) if coefficient]
        return " + ".join(terms) if terms else "0"


class ModularWheelRing(WheelRing):
    """A = Z/nZ。unit_set を省略すると取消可能元（ax=ay ⇒ x=y を満たす a）だけを集める。"""

    def __init__(self, modulus, unit_set=None):
        self.modulus = modulus
        self.unit_set = None if unit_set is None else tuple(unit_set)

    def add(self, left, right):
        return (left + right) % self.modulus

    def multiply(self, left, right):
        return (left * right) % self.modulus

    def negative(self, element):
        return (-element) % self.modulus

    def equal(self, left, right):
        return left % self.modulus == right % self.modulus

    @property
    def zero(self):
        return 0

    @property
    def one(self):
        return 1 % self.modulus

    def cancellable(self, element):
        return all(((element * a - element * b) % self.modulus) == 0
                   for a in range(self.modulus) for b in range(self.modulus) if a != b)

    def witnesses(self):
        if self.unit_set is not None:
            return self.unit_set
        return tuple(value for value in range(self.modulus) if self.cancellable(value))

    def describe(self, element):
        return str(element)


@dataclass(frozen=True, eq=False)
class Wheel:
    """⊙_S A の元 [x, y]。除算 a/b は a·/b で、常に定義される。"""

    ring: WheelRing
    numerator: object
    denominator: object

    __hash__ = None

    @classmethod
    def of(cls, ring, element):
        return cls(ring, element, ring.one)

    def equivalent(self, other):
        """Carlström の (x,y) ≡_S (x',y') ⟺ ∃s,s'∈S: (sx,sy)=(s'x',s'y')。

        交差積 xy'=x'y へ単純化すると [0,0] が [1,1] と同一視される（0·1=1·0）。
        S が非零元全体のときは [0,0] を別枠として扱う必要がある。
        """
        ring = self.ring
        witnesses = ring.witnesses()
        if witnesses is not None:
            return any(ring.equal(ring.multiply(s, self.numerator), ring.multiply(sp, other.numerator))
                       and ring.equal(ring.multiply(s, self.denominator), ring.multiply(sp, other.denominator))
                       for s in witnesses for sp in witnesses)
        mine = ring.equal(self.numerator, ring.zero) and ring.equal(self.denominator, ring.zero)
        theirs = ring.equal(other.numerator, ring.zero) and ring.equal(other.denominator, ring.zero)
        if mine or theirs:
            return mine and theirs
        return ring.equal(ring.multiply(self.numerator, other.denominator),
                          ring.multiply(other.numerator, self.denominator))

    def __eq__(self, other):
        if not isinstance(other, Wheel) or self.ring is not other.ring:
            return NotImplemented
        return self.equivalent(other)

    def add(self, other):
        ring = self.ring
        numerator = ring.add(ring.multiply(self.numerator, other.denominator),
                             ring.multiply(other.numerator, self.denominator))
        return Wheel(ring, numerator, ring.multiply(self.denominator, other.denominator))

    def multiply(self, other):
        ring = self.ring
        return Wheel(ring, ring.multiply(self.numerator, other.numerator),
                     ring.multiply(self.denominator, other.denominator))

    def reciprocal(self):
        return Wheel(self.ring, self.denominator, self.numerator)

    def divide(self, other):
        return self.multiply(other.reciprocal())

    def negate(self):
        return Wheel(self.ring, self.ring.negative(self.numerator), self.denominator)

    def subtract(self, other):
        return self.add(other.negate())

    @property
    def zero(self):
        return Wheel.of(self.ring, self.ring.zero)

    @property
    def one(self):
        return Wheel.of(self.ring, self.ring.one)

    @property
    def nullity(self):
        return Wheel(self.ring, self.ring.zero, self.ring.zero)

    @property
    def infinity(self):
        return Wheel(self.ring, self.ring.one, self.ring.zero)

    @property
    def zero_annihilated(self):
        """0x = 0 が成り立つか。成り立つ元だけが元の環として残る。"""
        return self.zero.multiply(self) == self.zero

    @property
    def reciprocal_is_inverse(self):
        """x/x = 1 が成り立つか（/x が通常の乗法逆元と一致するか）。"""
        return self.multiply(self.reciprocal()) == self.one

    def __repr__(self):
        return f"[{self.ring.describe(self.numerator)},{self.ring.describe(self.denominator)}]"


def wheel_axiom_violations(ring, sample):
    """Definition 1.1 の (1)〜(8) を、⊥ と ∞ を加えた標本の全三元組で調べる。"""
    elements = ([Wheel.of(ring, value) for value in sample]
                + [Wheel(ring, ring.zero, ring.zero), Wheel(ring, ring.one, ring.zero)])
    zero, one = Wheel.of(ring, ring.zero), Wheel.of(ring, ring.one)
    nullity = Wheel(ring, ring.zero, ring.zero)
    violations = set()
    for x, y, z in product(elements, repeat=3):
        rules = {
            "add-assoc": x.add(y).add(z) == x.add(y.add(z)),
            "add-comm": x.add(y) == y.add(x),
            "add-identity": x.add(zero) == x,
            "mul-assoc": x.multiply(y).multiply(z) == x.multiply(y.multiply(z)),
            "mul-comm": x.multiply(y) == y.multiply(x),
            "mul-identity": x.multiply(one) == x,
            "reciprocal-involutive": x.reciprocal().reciprocal() == x,
            "reciprocal-multiplicative": x.multiply(y).reciprocal() == x.reciprocal().multiply(y.reciprocal()),
            "distributivity-with-zero-term": x.add(y).multiply(z).add(zero.multiply(z))
                                            == x.multiply(z).add(y.multiply(z)),
            "division-rule": x.divide(y).add(z).add(zero.multiply(y)) == x.add(y.multiply(z)).divide(y),
            "zero-times-zero": zero.multiply(zero) == zero,
            "zero-term-product": x.add(zero.multiply(y)).multiply(z) == x.multiply(z).add(zero.multiply(y)),
            "zero-term-reciprocal": x.add(zero.multiply(y)).reciprocal()
                                   == x.reciprocal().add(zero.multiply(y)),
            "nullity-absorbs-addition": x.add(nullity) == nullity,
        }
        violations.update(name for name, holds in rules.items() if not holds)
    return sorted(violations)


def wheel_zero_in_S_collapses_to_trivial(modulus):
    """S に 0 を入れると ⊙_S (Z/nZ) の全元が同値になるか（原典の trivial wheel）。"""
    ring = ModularWheelRing(modulus, unit_set=(0, 1))
    elements = [Wheel(ring, numerator, denominator)
                for numerator in range(modulus) for denominator in range(modulus)]
    return all(element == elements[0] for element in elements)


def wheel_distinct_elements(ring, numerators, denominators):
    """⊙_S A の異なる同値類の個数を返す（元の台が有限なときの実測）。"""
    elements = [Wheel(ring, numerator, denominator)
                for numerator in numerators for denominator in denominators]
    distinct = []
    for element in elements:
        if not any(element == seen for seen in distinct):
            distinct.append(element)
    return len(distinct)


def recover_last_zero_input(ledger):
    if not ledger:
        return None
    op, operand, before, after = ledger[-1]
    return before if op == "mul" and operand == 0 else None


def recover_any_zero_input(ledger):
    inputs = [before for op, operand, before, after in ledger
              if op == "mul" and operand == 0]
    return inputs[-1] if inputs else None


def reversible_step(value, memory, op, operand):
    return apply(value, op, operand) + memory, value


def inverse_reversible_step(display, memory, op, operand):
    return memory, display - apply(memory, op, operand)


def scan(depth, recover=recover_last_zero_input):
    counts, recovered_values = Counter(), Counter()
    for seq in product(OPS, repeat=depth):
        display, ledger = run(seq)
        previous = recover(ledger)
        counts["total"] += 1
        if display == 0:
            counts["display_zero"] += 1
            if previous is None:
                counts["history_missing"] += 1
            else:
                counts["history_recovered"] += 1
                recovered_values[previous] += 1
        else:
            counts["display_nonzero"] += 1
            if previous is not None:
                counts["nonzero_history_recovered"] += 1
    return counts, recovered_values


class TestZeroState(unittest.TestCase):
    def test_initial_zero_does_not_imply_calculation(self):
        display, ledger = run(())
        self.assertEqual(display, 0)
        self.assertFalse(ledger)

    def test_computed_zero_has_history(self):
        display, ledger = run((("add", 1), ("sub", 1)))
        self.assertEqual(display, 0)
        self.assertTrue(ledger)

    def test_same_display_different_repeat_results(self):
        first = run((("add", 1), ("sub", 1)))
        second = run((("sub", 1), ("add", 1)))
        self.assertEqual(first[0], second[0])
        self.assertEqual(apply(first[0], *first[1][-1][:2]), -1)
        self.assertEqual(apply(second[0], *second[1][-1][:2]), 1)

    def test_repeat_model_at_zero_depth(self):
        total, groups = constant_repeat(0)
        self.assertEqual(total, 1)
        self.assertEqual(dict(groups), {0: [()]})

    def test_repeat_counts_are_model_specific(self):
        total, groups = constant_repeat(3)
        self.assertEqual(total, 53)
        self.assertEqual(set(groups), {-1, 0, 1, 2})


class TestDivisionAndHistory(unittest.TestCase):
    def test_solution_membership_matches_exact_equation(self):
        values = [Fraction(n, 2) for n in range(-6, 7)]
        for a, b, q in product(values, repeat=3):
            with self.subTest(a=a, b=b, q=q):
                self.assertEqual(division_solutions(a, b).contains(q), q * b == a)

    def test_nonzero_divisor_has_unique_rational_solution(self):
        self.assertEqual(division_solutions(1, 2),
                         DivisionSolutions("unique", Fraction(1, 2)))
        self.assertEqual(division_solutions(0, -3),
                         DivisionSolutions("unique", Fraction(0)))

    def test_zero_divisor_classification(self):
        self.assertEqual(division_solutions(0, 0).kind, "all")
        for a in (-7, 1, Fraction(1, 3)):
            self.assertEqual(division_solutions(a, 0).kind, "none")

    def test_history_recovers_original_input(self):
        for value in range(-60, 61):
            display, ledger = run((("mul", 0),), initial=value)
            self.assertEqual(display, 0)
            self.assertEqual(recover_last_zero_input(ledger), value)

    def test_no_history_is_not_no_solution(self):
        for seq in ((), (("add", 1), ("sub", 1))):
            display, ledger = run(seq)
            self.assertIsNone(recover_last_zero_input(ledger))
            self.assertEqual(division_solutions(display, 0).kind, "all")

    def test_history_recovery_cannot_be_function_of_zero_alone(self):
        first = run((("mul", 0),), initial=5)
        second = run((("mul", 0),), initial=7)
        self.assertEqual((first[0], 0), (second[0], 0))
        self.assertEqual(recover_last_zero_input(first[1]), 5)
        self.assertEqual(recover_last_zero_input(second[1]), 7)

    def test_old_history_does_not_invert_current_display(self):
        display, ledger = run((("mul", 0), ("add", 1)), initial=5)
        previous = recover_any_zero_input(ledger)
        self.assertEqual(previous, 5)
        self.assertNotEqual(previous * 0, display)
        self.assertIsNone(recover_last_zero_input(ledger))

    def test_last_zero_multiply_policy_is_not_necessary(self):
        display, ledger = run((("mul", 0), ("add", 0)), initial=5)
        self.assertEqual(display, 0)
        self.assertIsNone(recover_last_zero_input(ledger))
        self.assertEqual(recover_any_zero_input(ledger), 5)
        self.assertEqual(recover_any_zero_input(ledger) * 0, display)

    def test_exhaustive_scan_counts_and_no_false_current_inverse(self):
        expected_zero = (1, 2, 10, 53, 315)
        expected_recovered = (0, 1, 6, 36, 216)
        for depth in range(5):
            counts, recovered = scan(depth)
            self.assertEqual(counts["total"], len(OPS) ** depth)
            self.assertEqual(counts["display_zero"], expected_zero[depth])
            self.assertEqual(counts["history_recovered"], expected_recovered[depth])
            self.assertEqual(sum(recovered.values()), counts["history_recovered"])
            self.assertEqual(counts["history_missing"] + counts["history_recovered"],
                             counts["display_zero"])
            self.assertEqual(counts["nonzero_history_recovered"], 0)
        self.assertEqual(scan(3, recover_any_zero_input)[0]["nonzero_history_recovered"], 46)

    def test_bounded_subtraction_is_not_a_general_division_definition(self):
        for a in (0, 1, 7):
            self.assertFalse(div_by_zero_as_subtraction(a)["stopped"])
        self.assertTrue(div_by_zero_as_subtraction(-1)["stopped"])
        self.assertEqual(division_solutions(-1, 0).kind, "none")


class TestReversibleStorage(unittest.TestCase):
    def test_zero_multiply_extension_is_swap(self):
        for value, memory in product(range(-5, 6), repeat=2):
            self.assertEqual(reversible_step(value, memory, "mul", 0),
                             (memory, value))

    def test_both_inverse_identities_with_nonzero_memory(self):
        values = [Fraction(n, 2) for n in range(-5, 6)]
        for op, operand in OPS:
            for value, memory in product(values, repeat=2):
                encoded = reversible_step(value, memory, op, operand)
                self.assertEqual(inverse_reversible_step(*encoded, op, operand),
                                 (value, memory))
                decoded = inverse_reversible_step(value, memory, op, operand)
                self.assertEqual(reversible_step(*decoded, op, operand),
                                 (value, memory))

    def test_zero_projection_loses_distinction_but_pair_keeps_it(self):
        values = range(-60, 61)
        encoded = {reversible_step(x, 0, "mul", 0) for x in values}
        self.assertEqual(len(encoded), 121)
        self.assertEqual({display for display, memory in encoded}, {0})
        self.assertEqual(len({memory for display, memory in encoded}), 121)
        self.assertEqual((len(encoded) - 1).bit_length(), 7)


class TestBoxRatio(unittest.TestCase):
    def test_empty_box_is_not_absent_box(self):
        empty, absent = BoxState(1, 0), BoxState(0, 0)
        self.assertNotEqual(empty, absent)
        self.assertEqual(empty.contents, absent.contents)

    def test_empty_box_ratios_are_unique(self):
        empty = BoxState(1, 0)
        for numerator, denominator, expected in (
            (empty, empty, 1),
            (BoxState(2, 0), empty, 2),
            (empty, BoxState(2, 0), Fraction(1, 2)),
        ):
            self.assertEqual(box_ratio(numerator, denominator),
                             DivisionSolutions("unique", Fraction(expected)))

    def test_absent_box_denominator_stays_singular(self):
        absent = BoxState(0, 0)
        self.assertEqual(box_ratio(absent, absent).kind, "all")
        self.assertEqual(box_ratio(BoxState(1, 0), absent).kind, "none")
        self.assertEqual(box_ratio(absent, BoxState(1, 0)),
                         DivisionSolutions("unique", Fraction(0)))

    def test_filled_boxes_must_scale_in_both_coordinates(self):
        self.assertEqual(box_ratio(BoxState(2, 10), BoxState(1, 5)),
                         DivisionSolutions("unique", Fraction(2)))
        for numerator, denominator in (
            (BoxState(2, 5), BoxState(1, 5)),
            (BoxState(1, 5), BoxState(1, 0)),
            (BoxState(1, 0), BoxState(1, 5)),
        ):
            self.assertEqual(box_ratio(numerator, denominator).kind, "none")

    def test_exact_solution_membership_matches_both_equations(self):
        states = [BoxState(0, 0)] + [BoxState(n, c)
                                    for n in range(1, 5) for c in range(5)]
        candidates = [Fraction(n, 2) for n in range(-4, 7)]
        for numerator, denominator, q in product(states, states, candidates):
            with self.subTest(numerator=numerator, denominator=denominator, q=q):
                self.assertEqual(box_ratio(numerator, denominator).contains(q),
                                 denominator.scale(q) == numerator)

    def test_proportional_ratios_reciprocate_and_compose(self):
        factors = [Fraction(n, 2) for n in range(1, 7)]
        for base in (BoxState(1, 0), BoxState(1, 2), BoxState(2, 1)):
            for a, b, c in product(factors, repeat=3):
                first = box_ratio(base.scale(a), base.scale(b)).value
                second = box_ratio(base.scale(b), base.scale(c)).value
                direct = box_ratio(base.scale(a), base.scale(c)).value
                reverse = box_ratio(base.scale(b), base.scale(a)).value
                self.assertEqual(first * second, direct)
                self.assertEqual(first * reverse, 1)

    def test_erasing_box_count_does_not_define_scalar_zero_division(self):
        empty = BoxState(1, 0)
        one_ratio = box_ratio(empty, empty)
        two_ratio = box_ratio(BoxState(2, 0), empty)
        self.assertNotEqual(one_ratio, two_ratio)
        self.assertEqual((empty.contents, empty.contents),
                         (BoxState(2, 0).contents, empty.contents))
        self.assertEqual(division_solutions(empty.contents, empty.contents).kind, "all")

    def test_count_only_rule_is_not_full_state_division(self):
        numerator, denominator = BoxState(1, 2), BoxState(1, 3)
        count_only = division_solutions(numerator.boxes, denominator.boxes).value
        self.assertEqual(count_only, 1)
        self.assertNotEqual(denominator.scale(count_only), numerator)
        self.assertEqual(box_ratio(numerator, denominator).kind, "none")


class TestUniversalScaleBoxes(unittest.TestCase):
    def test_fixed_one_box_model_does_not_give_six_over_three(self):
        self.assertEqual(box_ratio(BoxState(1, 6), BoxState(1, 3)).kind, "none")

    def test_two_targets_use_the_same_division_rule(self):
        self.assertEqual(leading_box(6).divide(leading_box(3)), leading_box(2))
        self.assertEqual(leading_box(0).divide(leading_box(0)), leading_box(1))

    def test_self_division_for_all_canonical_boxes(self):
        for number in [Fraction(n, 2) for n in range(-12, 13)]:
            self.assertEqual(leading_box(number).divide(leading_box(number)),
                             leading_box(1))

    def test_full_uniform_box_ratio_is_not_exactly_two(self):
        for epsilon in [Fraction(1, 10**p) for p in range(1, 7)]:
            quotient = uniform_box_value(6, epsilon) / uniform_box_value(3, epsilon)
            self.assertNotEqual(quotient, 2)
            self.assertEqual(quotient - 2, -epsilon / (3 + epsilon))

    def test_uniform_box_limits_have_an_exact_error_bound(self):
        for epsilon in [Fraction(1, 10**p) for p in range(1, 7)]:
            quotient = uniform_box_value(6, epsilon) / uniform_box_value(3, epsilon)
            self.assertLess(abs(quotient - 2), epsilon / 3)
            zero = uniform_box_value(0, epsilon)
            self.assertEqual(zero / zero, 1)

    def test_multiplication_commutes_and_associates(self):
        states = [ScaleBox(c, k)
                  for c in (-2, Fraction(-1, 2), 1, 3) for k in (-1, 0, 1, 2)]
        for a, b in product(states, repeat=2):
            self.assertEqual(a.multiply(b), b.multiply(a))
        for a, b, c in product(states, repeat=3):
            self.assertEqual(a.multiply(b).multiply(c), a.multiply(b.multiply(c)))

    def test_inverse_and_ratio_composition_are_exact(self):
        states = [ScaleBox(c, k)
                  for c in (-2, Fraction(-1, 2), 1, 3) for k in (-1, 0, 1, 2)]
        for a, b in product(states, repeat=2):
            self.assertEqual(a.divide(b).multiply(b), a)
            self.assertEqual(a.divide(b).multiply(b.divide(a)), leading_box(1))
        for a, b, c in product(states, repeat=3):
            self.assertEqual(a.divide(b).multiply(b.divide(c)), a.divide(c))

    def test_nonzero_number_division_agrees_with_rationals(self):
        values = [Fraction(n, 2) for n in range(-6, 7) if n != 0]
        for a, b in product(values, repeat=2):
            with self.subTest(a=a, b=b):
                self.assertEqual(leading_box(a).divide(leading_box(b)), leading_box(a / b))

    def test_zero_box_inverse_has_a_divergent_scale(self):
        zero, one = leading_box(0), leading_box(1)
        self.assertEqual(one.divide(zero), ScaleBox(1, -1))
        self.assertIsNone(one.divide(zero).finite_part())
        self.assertEqual(zero.divide(leading_box(2)).finite_part(), 0)
        self.assertNotEqual(zero.divide(leading_box(2)), zero)

    def test_encoding_does_not_preserve_addition(self):
        epsilon = Fraction(1, 100)
        zero = leading_box(0).evaluate(epsilon)
        self.assertNotEqual(zero + zero, leading_box(0 + 0).evaluate(epsilon))
        self.assertEqual(leading_box(3).evaluate(epsilon) - leading_box(3).evaluate(epsilon), 0)
        self.assertNotEqual(leading_box(0).evaluate(epsilon), 0)
        self.assertNotEqual(leading_box(3).evaluate(epsilon) + zero,
                            leading_box(3 + 0).evaluate(epsilon))

    def test_encoding_does_not_preserve_zero_multiplication(self):
        zero = leading_box(0)
        self.assertNotEqual(leading_box(2).multiply(zero), leading_box(2 * 0))
        self.assertNotEqual(zero.multiply(zero), leading_box(0 * 0))
        self.assertEqual(leading_box(2).multiply(zero).finite_part(), 0)
        self.assertEqual(zero.multiply(zero).finite_part(), 0)

    def test_visible_zeros_do_not_have_a_unique_visible_ratio(self):
        zero, doubled = leading_box(0), ScaleBox(2, 1)
        self.assertEqual(zero.finite_part(), doubled.finite_part())
        self.assertEqual(zero.divide(zero).finite_part(), 1)
        self.assertEqual(doubled.divide(zero).finite_part(), 2)

    def test_true_additive_zero_is_not_a_nonzero_scale_box(self):
        with self.assertRaises(ValueError):
            ScaleBox(0, 0)


class TestNormalizedBoxes(unittest.TestCase):
    def test_uniform_definition_and_both_exact_targets(self):
        for value in [Fraction(n, 2) for n in range(-6, 13)]:
            self.assertEqual(NormalizedBox(value).polynomial, (value, 1))
        self.assertEqual(NormalizedBox(6).divide(NormalizedBox(3)), NormalizedBox(2))
        self.assertEqual(NormalizedBox(0).divide(NormalizedBox(0)), NormalizedBox(1))

    def test_generic_polynomial_limits(self):
        cases = [((0, 2), (0, 1), RationalLimit("finite", Fraction(2))),
                 ((0, 0, 3), (0, 2), RationalLimit("finite", Fraction(0))),
                 ((0, 2), (0, 0, 3), RationalLimit("divergent")),
                 ((0,), (1,), RationalLimit("finite", Fraction(0))),
                 ((0,), (0,), RationalLimit("undefined")),
                 ((6, 1), (3, 1), RationalLimit("finite", Fraction(2)))]
        for numerator, denominator, expected in cases:
            self.assertEqual(polynomial_ratio_limit(numerator, denominator), expected)

    def test_nonzero_division_and_identity_agree_with_rationals(self):
        values = [Fraction(n, 2) for n in range(-6, 7)]
        for a, b in product(values, values):
            if b != 0:
                with self.subTest(a=a, b=b):
                    quotient = NormalizedBox(a).divide(NormalizedBox(b))
                    self.assertEqual(quotient, NormalizedBox(a / b))
                    self.assertEqual(quotient.multiply(NormalizedBox(b)), NormalizedBox(a))
        for value in values:
            box = NormalizedBox(value)
            self.assertEqual(box.add(NormalizedBox(0)), box)
            self.assertEqual(box.multiply(NormalizedBox(1)), box)
            self.assertEqual(box.subtract(box), NormalizedBox(0))

    def test_standard_ring_laws_survive_normalization(self):
        boxes = [NormalizedBox(Fraction(n, 2)) for n in range(-3, 4)]
        for a, b, c in product(boxes, repeat=3):
            with self.subTest(a=a, b=b, c=c):
                self.assertEqual(a.add(b), b.add(a))
                self.assertEqual(a.multiply(b), b.multiply(a))
                self.assertEqual(a.add(b).add(c), a.add(b.add(c)))
                self.assertEqual(a.multiply(b).multiply(c), a.multiply(b.multiply(c)))
                self.assertEqual(a.multiply(b.add(c)), a.multiply(b).add(a.multiply(c)))
                self.assertEqual(a.multiply(NormalizedBox(0)), NormalizedBox(0))

    def test_nonzero_over_zero_has_no_finite_box(self):
        for value in (-2, Fraction(1, 2), 1, 3):
            self.assertEqual(polynomial_ratio_limit((value, 1), (0, 1)).kind,
                             "divergent")
            with self.assertRaises(ValueError):
                NormalizedBox(value).divide(NormalizedBox(0))

    def test_zero_quotient_is_not_a_unique_inverse(self):
        zero = NormalizedBox(0)
        self.assertEqual(zero.divide(zero).multiply(zero), zero)
        self.assertNotEqual(NormalizedBox(2).multiply(zero).divide(zero),
                            NormalizedBox(2))
        self.assertNotEqual(zero.add(zero).divide(zero),
                            zero.divide(zero).add(zero.divide(zero)))
        for candidate in (1, 2, 7):
            self.assertTrue(division_solutions(0, 0).contains(Fraction(candidate)))

    def test_normalization_and_path_choice_are_part_of_the_definition(self):
        zero = NormalizedBox(0)
        self.assertEqual(NormalizedBox(2).multiply(zero).divide(zero), NormalizedBox(1))
        self.assertEqual(polynomial_ratio_limit((0, 2), (0, 1)).value, 2)
        for numerator, denominator in product((Fraction(1, 2), 1, 2), repeat=2):
            self.assertEqual(polynomial_ratio_limit((0, numerator),
                                                   (0, denominator)).value,
                             Fraction(numerator) / denominator)


class TestIntrinsicBoxes(unittest.TestCase):
    def test_one_definition_for_every_number(self):
        for value in [Fraction(n, 2) for n in range(-6, 13)]:
            box = IntrinsicBox.from_number(value)
            self.assertEqual(box.coefficient, max(value, 1))
            self.assertEqual(box.exponent, min(value - 1, 0))

    def test_two_targets_are_exact_box_equalities(self):
        box = IntrinsicBox.from_number
        self.assertEqual(box(6).divide(box(3)), box(2))
        self.assertEqual(box(0).divide(box(0)), box(1))

    def test_canonical_inputs_are_distinct(self):
        values = [Fraction(n, 2) for n in range(-6, 13)]
        self.assertEqual(len({IntrinsicBox.from_number(value) for value in values}),
                         len(values))

    def test_real_decoding_round_trips_input_samples(self):
        for value in [Fraction(n, 2) for n in range(-6, 13)]:
            self.assertAlmostEqual(IntrinsicBox.from_number(value).decoded_value(),
                                   float(value), places=12)

    def test_unit_and_self_division_for_every_canonical_box(self):
        unit = IntrinsicBox.from_number(1)
        for value in [Fraction(n, 2) for n in range(-6, 13)]:
            box = IntrinsicBox.from_number(value)
            self.assertEqual(box.multiply(unit), box)
            self.assertEqual(box.divide(box), unit)

    def test_multiplication_commutes_and_associates(self):
        states = [IntrinsicBox(c, h)
                  for c in (Fraction(1, 2), 1, 2) for h in (-2, Fraction(-1, 2), 0, 1)]
        for a, b, c in product(states, repeat=3):
            with self.subTest(a=a, b=b, c=c):
                self.assertEqual(a.multiply(b), b.multiply(a))
                self.assertEqual(a.multiply(b).multiply(c), a.multiply(b.multiply(c)))

    def test_inverse_and_quotient_composition_are_exact(self):
        states = [IntrinsicBox(c, h)
                  for c in (Fraction(1, 2), 1, 2) for h in (-2, Fraction(-1, 2), 0, 1)]
        for a, b, c in product(states, repeat=3):
            with self.subTest(a=a, b=b, c=c):
                self.assertEqual(a.divide(b).multiply(b), a)
                self.assertEqual(a.multiply(b).divide(b), a)
                self.assertEqual(a.divide(b).multiply(b.divide(c)), a.divide(c))

    def test_usual_division_when_inputs_and_quotient_are_at_least_one(self):
        for a in range(1, 7):
            for b in range(1, a + 1):
                self.assertEqual(IntrinsicBox.from_number(a).divide(
                    IntrinsicBox.from_number(b)), IntrinsicBox.from_number(Fraction(a, b)))

    def test_zero_product_changes_to_negative_one(self):
        box = IntrinsicBox.from_number
        self.assertEqual(box(0).multiply(box(0)), box(-1))
        self.assertNotEqual(box(0).multiply(box(0)), box(0))

    def test_zero_no_longer_absorbs_multiplication(self):
        box = IntrinsicBox.from_number
        self.assertNotEqual(box(2).multiply(box(0)), box(0))
        self.assertAlmostEqual(box(2).multiply(box(0)).decoded_value(), math.log(2))

    def test_zero_over_two_is_not_zero(self):
        box = IntrinsicBox.from_number
        self.assertNotEqual(box(0).divide(box(2)), box(0))
        self.assertAlmostEqual(box(0).divide(box(2)).decoded_value(), -math.log(2))

    def test_fractional_quotients_change(self):
        box = IntrinsicBox.from_number
        self.assertNotEqual(box(1).divide(box(2)), box(Fraction(1, 2)))
        self.assertAlmostEqual(box(1).divide(box(2)).decoded_value(), 1 - math.log(2))

    def test_standard_addition_does_not_distribute_over_box_product(self):
        box = IntrinsicBox.from_number
        left = box(0).multiply(box(1 + 1))
        right = box(0 + 0)
        self.assertEqual(box(0).multiply(box(1)), box(0))
        self.assertNotEqual(left, right)

    def test_positive_group_coordinate_is_not_the_digit_zero(self):
        self.assertEqual(IntrinsicBox.from_number(0), IntrinsicBox(1, -1))
        with self.assertRaises(ValueError):
            IntrinsicBox(0, 1)


class TestFluctuatingBoxes(unittest.TestCase):
    def test_all_numbers_have_the_same_fluctuation_definition(self):
        for value in [Fraction(n, 2) for n in range(-6, 13)]:
            self.assertEqual(FluctuatingBox(value).samples(Fraction(1, 10)),
                             (value + Fraction(1, 10), value - Fraction(1, 10)))

    def test_mean_and_variance_are_exact(self):
        for value, epsilon in product([Fraction(n, 2) for n in range(-6, 13)],
                                      (Fraction(1, 2), Fraction(1, 10), Fraction(1, 100))):
            with self.subTest(value=value, epsilon=epsilon):
                samples = FluctuatingBox(value).samples(epsilon)
                mean = sum(samples) / 2
                variance = sum((sample - mean) ** 2 for sample in samples) / 2
                self.assertEqual(mean, value)
                self.assertEqual(variance, epsilon**2)

    def test_both_targets_are_exact_regularized_box_equalities(self):
        box = FluctuatingBox
        self.assertEqual(box(6).divide(box(3)), box(2))
        self.assertEqual(box(0).divide(box(0)), box(1))

    def test_finite_noise_error_is_quadratic_not_zero(self):
        result = noise_division_analysis(6, 3)
        for epsilon in [Fraction(1, 10**p) for p in range(6)]:
            mean = result.mean_at(epsilon)
            self.assertEqual(mean, (18 - epsilon**2) / (9 - epsilon**2))
            self.assertEqual(mean - 2, epsilon**2 / (9 - epsilon**2))
            self.assertNotEqual(mean, 2)
            self.assertLessEqual(abs(mean - 2), epsilon**2 / 8)
        self.assertEqual(result.mean_limit, RationalLimit("finite", Fraction(2)))
        self.assertTrue(result.stable)

    def test_shared_self_division_is_one_for_every_number(self):
        for value in [Fraction(n, 2) for n in range(-6, 7)]:
            result = noise_division_analysis(value, value)
            self.assertTrue(result.stable)
            self.assertEqual(result.mean_limit.value, 1)
            self.assertEqual(result.mean_at(Fraction(1, 32)), 1)
            self.assertEqual(result.absolute_mean_at(Fraction(1, 32)), 1)

    def test_nonzero_divisors_agree_with_rationals(self):
        values = [Fraction(n, 2) for n in range(-6, 7)]
        for a, b in product(values, values):
            if b != 0:
                with self.subTest(a=a, b=b):
                    result = noise_division_analysis(a, b)
                    self.assertTrue(result.stable)
                    self.assertEqual(result.mean_limit.value, a / b)
                    quotient = FluctuatingBox(a).divide(FluctuatingBox(b))
                    self.assertEqual(quotient, FluctuatingBox(a / b))
                    self.assertEqual(quotient.multiply(FluctuatingBox(b)), FluctuatingBox(a))

    def test_standard_ring_laws_and_identities_survive(self):
        boxes = [FluctuatingBox(Fraction(n, 2)) for n in range(-3, 4)]
        for a, b, c in product(boxes, repeat=3):
            with self.subTest(a=a, b=b, c=c):
                self.assertEqual(a.add(b), b.add(a))
                self.assertEqual(a.multiply(b), b.multiply(a))
                self.assertEqual(a.add(b).add(c), a.add(b.add(c)))
                self.assertEqual(a.multiply(b).multiply(c), a.multiply(b.multiply(c)))
                self.assertEqual(a.multiply(b.add(c)), a.multiply(b).add(a.multiply(c)))
                self.assertEqual(a.add(FluctuatingBox(0)), a)
                self.assertEqual(a.multiply(FluctuatingBox(1)), a)
                self.assertEqual(a.multiply(FluctuatingBox(0)), FluctuatingBox(0))
                self.assertEqual(a.subtract(a), FluctuatingBox(0))

    def test_zero_ratio_depends_on_noise_correlation(self):
        for correlation in (-1, Fraction(-1, 2), 0, Fraction(1, 2), 1):
            result = noise_division_analysis(0, 0, correlation)
            self.assertTrue(result.stable)
            self.assertEqual(result.mean_limit.value, correlation)
            self.assertEqual(result.mean_at(Fraction(1, 100)), correlation)
            self.assertEqual(result.absolute_mean_at(Fraction(1, 100)), 1)

    def test_zero_ratio_depends_on_both_widths_and_correlation(self):
        for c, d, correlation in product((Fraction(1, 2), 1, 2),
                                         (Fraction(1, 2), 1, 2), (-1, 0, 1)):
            with self.subTest(c=c, d=d, correlation=correlation):
                result = noise_division_analysis(0, 0, correlation, c, d)
                self.assertTrue(result.stable)
                self.assertEqual(result.mean_limit.value, Fraction(c) * correlation / d)
                self.assertEqual(result.mean_at(Fraction(1, 100)), Fraction(c) * correlation / d)

    def test_nonzero_divisor_limit_does_not_require_shared_noise(self):
        for a, b, correlation in product((-2, Fraction(-1, 2), 0, Fraction(1, 2), 3),
                                         (-2, Fraction(-1, 2), Fraction(1, 2), 3),
                                         (-1, Fraction(-1, 2), 0, Fraction(1, 2), 1)):
            with self.subTest(a=a, b=b, correlation=correlation):
                result = noise_division_analysis(a, b, correlation, Fraction(1, 2), 2)
                self.assertTrue(result.stable)
                self.assertEqual(result.mean_limit.value, Fraction(a) / b)

    def test_ratio_expectation_is_not_ratio_of_expectations(self):
        epsilon = Fraction(1, 10)
        mean_a = sum(FluctuatingBox(6).samples(epsilon)) / 2
        mean_b = sum(FluctuatingBox(3).samples(epsilon)) / 2
        self.assertNotEqual(noise_division_analysis(6, 3).mean_at(epsilon), mean_a / mean_b)
        self.assertEqual(sum(FluctuatingBox(0).samples(epsilon)), 0)
        self.assertEqual(division_solutions(0, 0).kind, "all")
        self.assertEqual(noise_division_analysis(0, 0).mean_limit.value, 1)

    def test_mean_cancellation_is_not_a_stable_nonzero_over_zero(self):
        for value in (-2, Fraction(-1, 2), 1, 3):
            result = noise_division_analysis(value, 0)
            self.assertEqual(result.mean_limit.value, 1)
            self.assertFalse(result.stable)
            self.assertTrue(all(path.kind == "divergent" for path in result.path_limits))
            for epsilon in (Fraction(1, 10), Fraction(1, 100), Fraction(1, 1000)):
                self.assertEqual(result.mean_at(epsilon), 1)
                self.assertEqual(result.absolute_mean_at(epsilon), abs(value) / epsilon)
            with self.assertRaises(ValueError):
                FluctuatingBox(value).divide(FluctuatingBox(0))

    def test_zero_inverse_and_division_distributivity_do_not_survive(self):
        zero, two = FluctuatingBox(0), FluctuatingBox(2)
        self.assertEqual(zero.divide(zero).multiply(zero), zero)
        self.assertEqual(two.multiply(zero).divide(zero), FluctuatingBox(1))
        self.assertNotEqual(two.multiply(zero).divide(zero), two)
        self.assertNotEqual(zero.add(zero).divide(zero),
                            zero.divide(zero).add(zero.divide(zero)))

    def test_raw_cancellation_and_nested_normalization_are_different(self):
        raw = stochastic_regularization(((Fraction(1, 2), (0, 2, 1), (0, 1)),
                                          (Fraction(1, 2), (0, -2, 1), (0, -1))))
        self.assertTrue(raw.stable)
        self.assertEqual(raw.mean_limit.value, 2)
        nested = FluctuatingBox(2).multiply(FluctuatingBox(0)).divide(FluctuatingBox(0))
        self.assertEqual(nested, FluctuatingBox(1))
        self.assertNotEqual(FluctuatingBox.from_regularization(raw), nested)

    def test_reencoding_does_not_preserve_the_raw_random_variable(self):
        samples = FluctuatingBox(3).samples(Fraction(1, 10))
        raw_difference = tuple(a - b for a, b in zip(samples, samples))
        reencoded = FluctuatingBox(3).subtract(FluctuatingBox(3))
        self.assertEqual(raw_difference, (0, 0))
        self.assertEqual(reencoded.value, 0)
        self.assertNotEqual(reencoded.samples(Fraction(1, 10)), raw_difference)

    def test_epsilon_neighborhood_depends_on_the_divisor(self):
        result = noise_division_analysis(3, Fraction(1, 100))
        self.assertTrue(result.stable)
        self.assertEqual(result.mean_limit.value, 300)
        with self.assertRaises(ZeroDivisionError):
            result.mean_at(Fraction(1, 100))
        self.assertIsInstance(result.mean_at(Fraction(1, 1000)), Fraction)

    def test_zero_probability_paths_are_excluded_but_positive_mass_zero_is_not(self):
        result = stochastic_regularization(((Fraction(0), (1,), (0,)),
                                            (Fraction(1), (0, 1), (0, 1))))
        self.assertTrue(result.stable)
        self.assertEqual(result.mean_limit.value, 1)
        three_point_noise = stochastic_regularization(((Fraction(1, 4), (0, 1), (0, 1)),
                                                       (Fraction(1, 2), (0,), (0,)),
                                                       (Fraction(1, 4), (0, -1), (0, -1))))
        self.assertFalse(three_point_noise.stable)
        self.assertEqual(three_point_noise.mean_limit.kind, "undefined")
        with self.assertRaises(ValueError):
            FluctuatingBox.from_regularization(three_point_noise)

    def test_correlation_and_width_domain(self):
        for correlation in (-2, 2):
            with self.assertRaises(ValueError):
                noise_division_analysis(0, 0, correlation)
        for c, d in ((0, 1), (1, 0), (-1, 1)):
            with self.assertRaises(ValueError):
                noise_division_analysis(0, 0, 1, c, d)


class TestMeadowModels(unittest.TestCase):
    def test_involutive_meadow_axioms_hold_on_the_sample(self):
        self.assertEqual(involutive_meadow_violations(), [])

    def test_involutive_meadow_derived_laws_hold_on_the_sample(self):
        self.assertEqual(involutive_meadow_derived_violations(), [])

    def test_common_meadow_axioms_hold_on_the_extended_sample(self):
        self.assertEqual(common_meadow_violations(), [])

    def test_the_involutive_meadow_gives_two_and_zero(self):
        six, three, zero = (InvolutiveMeadow(v) for v in (6, 3, 0))
        self.assertEqual(six.divide(three), InvolutiveMeadow(2))
        self.assertEqual(zero.divide(zero), InvolutiveMeadow(0))
        self.assertNotEqual(zero.divide(zero), InvolutiveMeadow(1))

    def test_the_mathlib_convention_is_also_an_involutive_meadow_model(self):
        """出自が違うだけで台 Q の値は同じ。Mathlib は10式を要求していないので、この成立は借り物ではない。"""
        self.assertEqual(mathlib_field_meadow_law_violations(), [])
        self.assertEqual(mathlib_field_derived_violations(), [])

    def test_the_mathlib_inverse_law_needs_the_nonzero_hypothesis(self):
        """`a * a⁻¹ = 1` は Mathlib でも 0 では書けない（member が仮定付きである理由）。

        無条件版を台 Q の標本で素直に検査すると 0 だけ落ちる。involutive meadow が
        代わりに `anti-associate` を要求するのはこの穴を埋めるため。
        """
        elements = [MathlibField(value) for value in MEADOW_SAMPLE]
        broken = [x.value for x in elements if x.multiply(x.inverse()) != MathlibField(1)]
        self.assertEqual(broken, [Fraction(0)])

    def test_mathlib_keeps_the_restoration_laws_without_a_hypothesis(self):
        """Mathlib が 0 で手放すのは「1 に戻す」式だけで「掛けた元に戻す」式は持つ。

        `Basic.lean` は `mul_self_mul_inv : a * a * a⁻¹ = a`、`mul_inv_mul_cancel`、
        `inv_mul_mul_self`、`div_zero : a / 0 = 0` を**仮定なし**で持っていて、証明は
        いずれも `by_cases h : a = 0` して 0 側を `inv_zero` と `mul_zero` に落としている
        （コメント原文「whether or not `a` is zero」）。同じ形の `mul_inv_cancel_right₀` は
        `b ≠ 0` を要求し、実際に b = 0 で落ちる。a = 0 かつ b = 0 の組だけは
        0 = 0 で偶然通るので、壊れる組は 0 以外の a に限られる。

        ソースコードを追い直すと、分断の軸は「0 が現れるか」でなく「割る元と掛ける元が別の
        引数として立っているか」に寄る。同じ元を掛ける形は無条件で、別の元 `b` を
        挟む形だけ仮定付きになる：
        - `div_zero (a : G₀) : a / 0 = 0`（証明が `rw [div_eq_mul_inv, inv_zero, mul_zero]`）
        - `div_self_mul_self (a : G₀) : a / a * a = a` … 仮定なし
        - `inv_mul_cancel_right₀ (h : b ≠ 0) (a : G₀) : a * b⁻¹ * b = a` … 仮定付き。
          `div_eq_mul_inv` で `a / b * b = a` と同じ形なので、掛け戻しの一般形が仮定を
          要求する側に分かれる。下の `broken` はこの 8 組を指している。
        """
        elements = [MathlibField(value) for value in MEADOW_SAMPLE]
        zero = MathlibField(0)
        for a in elements:
            with self.subTest(a=a.value):
                self.assertEqual(a.multiply(a.multiply(a.inverse())), a)
                self.assertEqual(a.multiply(a.inverse()).multiply(a), a)
                self.assertEqual(a.inverse().multiply(a).multiply(a), a)
                self.assertEqual(a.divide(zero), zero)
        broken = [
            (a.value, b.value)
            for a in elements
            for b in elements
            if a.multiply(b).multiply(b.inverse()) != a
        ]
        self.assertEqual(
            broken, [(value, Fraction(0)) for value in MEADOW_SAMPLE if value != Fraction(0)]
        )

    def test_the_mathlib_convention_lands_on_the_same_values_as_the_meadow(self):
        six, three, zero = (MathlibField(v) for v in (6, 3, 0))
        self.assertEqual(six.divide(three), MathlibField(2))
        self.assertEqual(zero.divide(zero), MathlibField(0))
        self.assertEqual(MathlibField(2).multiply(zero).divide(zero), MathlibField(0))
        self.assertEqual(MathlibField(1).divide(MathlibField(0)), MathlibField(0))

    def test_positive_characteristic_forces_one_over_p_to_zero(self):
        """Mathlib の doc が「強制される」と書く帰結 `ratCast (1/p) = 1/0 = 0` の実測。

        壊れているのは除算ではなく ℚ からの埋め込み側なので、同じ式は標数 0 の台では
        0 に落ちない（`over_the_rationals`）。
        """
        for modulus in (2, 3, 5, 7, 11, 13):
            with self.subTest(modulus=modulus):
                rows = mathlib_rational_cast_in_characteristic(modulus)
                self.assertEqual(rows["one_over_p"], 0)
                self.assertEqual(rows["zero_over_p"], 0)
                self.assertFalse(rows["restores_one"])
                self.assertNotEqual(rows["over_the_rationals"], 0)

    def test_the_common_meadow_gives_two_and_the_additional_value(self):
        six, three, zero = (CommonMeadow(v) for v in (6, 3, 0))
        self.assertEqual(six.divide(three), CommonMeadow(2))
        self.assertEqual(zero.divide(zero), CommonMeadow.additional())
        self.assertNotEqual(zero.divide(zero), CommonMeadow(1))

    def test_both_meadows_restore_inverse_operations_for_nonzero_divisors(self):
        for values, build in ((MEADOW_SAMPLE, InvolutiveMeadow), (MEADOW_SAMPLE, CommonMeadow)):
            elements = [build(value) for value in values]
            for x, y in product(elements, elements):
                if y.value == 0:
                    continue
                with self.subTest(model=build.__name__, left=x.value, right=y.value):
                    self.assertEqual(x.multiply(y).divide(y), x)
                    self.assertEqual(x.divide(y).multiply(y), x)

    def test_both_meadows_lose_the_inverse_operation_at_a_zero_divisor(self):
        for value in MEADOW_SAMPLE:
            if value == 0:
                continue
            with self.subTest(model="involutive", value=value):
                element = InvolutiveMeadow(value)
                zero = InvolutiveMeadow(0)
                self.assertEqual(element.multiply(zero).divide(zero), zero)
            with self.subTest(model="common", value=value):
                element = CommonMeadow(value)
                zero = CommonMeadow(0)
                self.assertEqual(element.multiply(zero).divide(zero), CommonMeadow.additional())

    def test_zero_annihilation_makes_the_inverse_of_zero_irrelevant(self):
        for modulus in range(2, 13):
            with self.subTest(modulus=modulus):
                self.assertEqual(modular_zero_quotients(modulus), [0])

    def test_no_total_inverse_on_a_nontrivial_ring_yields_zero_over_zero_one(self):
        for modulus in range(2, 13):
            with self.subTest(modulus=modulus):
                self.assertEqual(zero_over_zero_equals_one_implementations(modulus), 0)
        self.assertEqual(zero_over_zero_equals_one_implementations(1), 1)

    def test_cancellation_at_zero_survives_only_in_the_trivial_ring(self):
        self.assertTrue(cancellation_at_zero_forces_the_trivial_ring(1))
        for modulus in range(2, 25):
            with self.subTest(modulus=modulus):
                self.assertFalse(cancellation_at_zero_forces_the_trivial_ring(modulus))

    def test_the_common_meadow_drops_zero_annihilation_for_the_additional_value(self):
        self.assertEqual(CommonMeadow(0).multiply(CommonMeadow(3)), CommonMeadow(0))
        self.assertEqual(CommonMeadow(0).multiply(CommonMeadow.additional()),
                         CommonMeadow.additional())

    def test_the_retained_state_keeps_inverse_of_zero_times_zero_at_one(self):
        zero = DeferredNoiseBox.from_number(0)
        self.assertEqual(zero.multiply(zero).divide(zero).path, zero.path)
        self.assertEqual(zero.divide(zero).path, RationalNoisePath((Fraction(1),)))
        self.assertEqual(InvolutiveMeadow(0).multiply(InvolutiveMeadow(0)).divide(InvolutiveMeadow(0)),
                         InvolutiveMeadow(0))

    def test_q_t_evades_the_obstruction_because_zero_products_stay_nonzero(self):
        zero = DeferredNoiseBox.from_number(0)
        product = zero.multiply(zero)
        self.assertNotEqual(product.path, RationalNoisePath((Fraction(0),)))
        self.assertEqual(product.observe(), 0)
        self.assertEqual(InvolutiveMeadow(0).multiply(InvolutiveMeadow(0)), InvolutiveMeadow(0))

    def test_the_unobservable_state_and_the_additional_value_both_refuse_a_number(self):
        unstable = DeferredNoiseBox.from_number(1).divide(DeferredNoiseBox.from_number(0))
        with self.assertRaises(ValueError):
            unstable.observe()
        error = CommonMeadow(1).divide(CommonMeadow(0))
        self.assertTrue(error.is_additional)
        self.assertEqual(error.add(CommonMeadow(5)), error)
        self.assertEqual(error.multiply(CommonMeadow(7)), error)
        self.assertEqual(InvolutiveMeadow(1).divide(InvolutiveMeadow(0)), InvolutiveMeadow(0))

    def test_both_meadows_agree_off_the_origin_and_split_on_it(self):
        for left, right in product(MEADOW_SAMPLE, MEADOW_SAMPLE):
            involutive = InvolutiveMeadow(left).divide(InvolutiveMeadow(right))
            common = CommonMeadow(left).divide(CommonMeadow(right))
            with self.subTest(left=left, right=right):
                if right != 0:
                    self.assertEqual(involutive.value, common.value)
                    self.assertEqual(involutive.value, Fraction(left) / Fraction(right))
                else:
                    self.assertEqual(involutive.value, 0)
                    self.assertTrue(common.is_additional)

    def test_meadows_reach_one_of_the_two_targets_without_extra_rules(self):
        for build in (InvolutiveMeadow, CommonMeadow):
            six, three, zero = (build(value) for value in (6, 3, 0))
            with self.subTest(model=build.__name__):
                self.assertEqual(six.divide(three), build(2))
                self.assertNotEqual(zero.divide(zero), build(1))

    def test_meadow_division_agrees_with_the_standard_solution_set_off_zero(self):
        for left, right in product(MEADOW_SAMPLE, MEADOW_SAMPLE):
            if right == 0:
                continue
            solutions = division_solutions(Fraction(left), Fraction(right))
            for build in (InvolutiveMeadow, CommonMeadow):
                with self.subTest(model=build.__name__, left=left, right=right):
                    self.assertTrue(solutions.contains(build(left).divide(build(right)).value))


WHEEL_SAMPLE = (Fraction(-2), Fraction(0), Fraction(1, 2), Fraction(1),
                Fraction(2), Fraction(3), Fraction(6))


class TestWheelModels(unittest.TestCase):
    def setUp(self):
        self.ring = RationalWheelRing()
        self.elements = ([Wheel.of(self.ring, value) for value in WHEEL_SAMPLE]
                         + [Wheel(self.ring, self.ring.zero, self.ring.zero),
                            Wheel(self.ring, self.ring.one, self.ring.zero)])
        self.zero = Wheel.of(self.ring, 0)
        self.nullity = self.zero.nullity
        self.infinity = self.zero.infinity

    def test_wheel_axioms_hold_for_the_rational_wheel(self):
        self.assertEqual(wheel_axiom_violations(RationalWheelRing(), WHEEL_SAMPLE), [])

    def test_wheel_axioms_hold_for_the_polynomial_wheel(self):
        sample = ((Fraction(0), Fraction(1)), (Fraction(2), Fraction(1)), (Fraction(1),),
                  (Fraction(0), Fraction(0), Fraction(1)))
        self.assertEqual(wheel_axiom_violations(PolynomialWheelRing(), sample), [])

    def test_wheel_axioms_hold_for_the_modular_wheel(self):
        self.assertEqual(wheel_axiom_violations(ModularWheelRing(6), range(6)), [])

    def test_six_divided_by_three_is_two_in_the_wheel_of_fractions(self):
        six, three = Wheel.of(self.ring, 6), Wheel.of(self.ring, 3)
        self.assertEqual(six.divide(three), Wheel.of(self.ring, 2))

    def test_zero_divided_by_zero_is_the_nullity_and_not_one(self):
        self.assertEqual(self.zero.divide(self.zero), self.nullity)
        self.assertNotEqual(self.zero.divide(self.zero), self.zero.one)
        self.assertNotEqual(self.nullity, self.zero)

    def test_the_nullity_absorbs_addition_and_multiplication(self):
        for element in self.elements:
            with self.subTest(element=element):
                self.assertEqual(element.add(self.nullity), self.nullity)
                self.assertEqual(element.multiply(self.nullity), self.nullity)

    def test_one_over_zero_is_infinity_and_differs_from_the_nullity(self):
        self.assertEqual(self.zero.reciprocal(), self.infinity)
        self.assertNotEqual(self.infinity, self.nullity)
        self.assertEqual(Wheel.of(self.ring, 6).divide(self.zero), self.infinity)

    def test_x_over_x_equals_one_plus_the_zero_term(self):
        for element in self.elements:
            with self.subTest(element=element):
                self.assertEqual(element.divide(element),
                                 element.one.add(self.zero.multiply(element).divide(element)))

    def test_zero_annihilates_every_element_except_the_nullity_and_infinity(self):
        for element in self.elements:
            with self.subTest(element=element):
                if element == self.nullity or element == self.infinity:
                    self.assertEqual(self.zero.multiply(element), self.nullity)
                    self.assertNotEqual(self.zero.multiply(element), self.zero)
                else:
                    self.assertEqual(self.zero.multiply(element), self.zero)

    def test_the_rational_numbers_survive_as_the_zero_annihilated_part(self):
        for left, right in product(WHEEL_SAMPLE, WHEEL_SAMPLE):
            self.assertEqual(Wheel.of(self.ring, left) == Wheel.of(self.ring, right), left == right)
        self.assertTrue(all(Wheel.of(self.ring, value).zero_annihilated for value in WHEEL_SAMPLE))
        self.assertFalse(self.nullity.zero_annihilated)
        self.assertFalse(self.infinity.zero_annihilated)

    def test_inverse_operations_hold_for_a_nonzero_divisor(self):
        for left, right in product(WHEEL_SAMPLE, WHEEL_SAMPLE):
            if right == 0:
                continue
            a, b = Wheel.of(self.ring, left), Wheel.of(self.ring, right)
            with self.subTest(left=left, right=right):
                self.assertEqual(a.multiply(b).divide(b), a)
                self.assertEqual(a.divide(b).multiply(b), a)

    def test_inverse_operations_return_the_nullity_at_the_genuine_zero(self):
        for left in WHEEL_SAMPLE:
            a = Wheel.of(self.ring, left)
            with self.subTest(left=left):
                self.assertEqual(a.multiply(self.zero).divide(self.zero), self.nullity)
                self.assertNotEqual(a.multiply(self.zero).divide(self.zero), a)

    def test_the_polynomial_wheel_divides_the_displayed_zero_by_itself(self):
        ring = PolynomialWheelRing()
        displayed_zero = Wheel.of(ring, (Fraction(0), Fraction(1)))
        self.assertNotEqual(displayed_zero, displayed_zero.zero)
        self.assertEqual(displayed_zero.divide(displayed_zero), displayed_zero.one)
        self.assertTrue(displayed_zero.zero_annihilated)

    def test_the_polynomial_wheel_restores_the_inverse_operation_at_the_displayed_zero(self):
        ring = PolynomialWheelRing()
        displayed_zero = Wheel.of(ring, (Fraction(0), Fraction(1)))
        two = Wheel.of(ring, (Fraction(2), Fraction(1)))
        self.assertEqual(two.multiply(displayed_zero).divide(displayed_zero), two)
        self.assertEqual(two.divide(displayed_zero).multiply(displayed_zero), two)

    def test_the_genuine_zero_still_yields_the_nullity_in_the_polynomial_wheel(self):
        ring = PolynomialWheelRing()
        true_zero = Wheel.of(ring, ring.zero)
        displayed_zero = Wheel.of(ring, (Fraction(0), Fraction(1)))
        self.assertEqual(true_zero.divide(true_zero), true_zero.nullity)
        self.assertEqual(displayed_zero.divide(true_zero), true_zero.infinity)

    def test_admitting_zero_into_S_collapses_the_wheel(self):
        for modulus in (1, 2, 6, 12):
            with self.subTest(modulus=modulus):
                self.assertTrue(wheel_zero_in_S_collapses_to_trivial(modulus))
        kept = ModularWheelRing(6, unit_set=(1, 5))
        elements = [Wheel(kept, numerator, denominator)
                    for numerator in range(6) for denominator in range(6)]
        self.assertFalse(all(element == elements[0] for element in elements))

    def test_a_restricted_S_keeps_unreduced_fractions_apart(self):
        ring = RationalWheelRing(unit_set=(1,))
        self.assertNotEqual(Wheel(ring, Fraction(6), Fraction(3)), Wheel.of(ring, 2))
        self.assertEqual(wheel_distinct_elements(ring, [0, 1, 2, 3, 6], [1, 2, 3]), 15)
        self.assertEqual(wheel_distinct_elements(RationalWheelRing(), [0, 1, 2, 3, 6], [1, 2, 3]), 9)

    def test_derived_zero_term_rules_hold(self):
        for left, right in product(self.elements, self.elements):
            with self.subTest(left=left, right=right):
                self.assertEqual(self.zero.multiply(left).add(self.zero.multiply(right)),
                                 self.zero.multiply(left.multiply(right)))

    def test_the_reciprocal_agrees_with_the_inverse_for_invertible_elements(self):
        for value in WHEEL_SAMPLE:
            element = Wheel.of(self.ring, value)
            with self.subTest(value=value):
                if value == 0:
                    self.assertNotEqual(element.multiply(element.reciprocal()), element.one)
                else:
                    self.assertTrue(element.reciprocal_is_inverse)

    def test_the_zero_annihilated_elements_are_closed_under_the_operations(self):
        ring = PolynomialWheelRing()
        elements = [Wheel.of(ring, (Fraction(k), Fraction(1))) for k in (-2, 0, 2)]
        elements += [Wheel(ring, (Fraction(1),), (Fraction(0), Fraction(1))),
                     Wheel.of(ring, (Fraction(0), Fraction(1)))]
        for left, right in product(elements, elements):
            with self.subTest(left=left, right=right):
                self.assertTrue(left.zero_annihilated)
                self.assertTrue(left.add(right).zero_annihilated)
                self.assertTrue(left.subtract(right).zero_annihilated)
                self.assertTrue(left.multiply(right).zero_annihilated)

    def test_wheels_reach_one_of_the_two_targets_without_extra_rules(self):
        six, three = Wheel.of(self.ring, 6), Wheel.of(self.ring, 3)
        self.assertEqual(six.divide(three), Wheel.of(self.ring, 2))
        ring = PolynomialWheelRing()
        displayed_zero = Wheel.of(ring, (Fraction(0), Fraction(1)))
        self.assertEqual(displayed_zero.divide(displayed_zero), displayed_zero.one)
        true_zero = Wheel.of(ring, ring.zero)
        self.assertNotEqual(true_zero.divide(true_zero), true_zero.one)


class TestBlowUpBoxes(unittest.TestCase):
    def test_projective_directions_are_ratios_not_coordinate_pairs(self):
        for value, factor in product(range(-6, 7), [n for n in range(-6, 7) if n]):
            with self.subTest(value=value, factor=factor):
                self.assertEqual(ProjectiveDirection(value, 1),
                                 ProjectiveDirection(value * factor, factor))
                self.assertEqual(ProjectiveDirection(value, 1).finite_value(), value)
        self.assertIsNone(ProjectiveDirection(1, 0).finite_value())
        self.assertEqual(ProjectiveDirection(0, 1).finite_value(), 0)
        with self.assertRaises(ValueError):
            ProjectiveDirection(0, 0)

    def test_incidence_fixes_directions_away_from_the_origin(self):
        self.assertEqual(BlowUpPoint(6, 3, ProjectiveDirection(2, 1)).direction.finite_value(), 2)
        with self.assertRaises(ValueError):
            BlowUpPoint(6, 3, ProjectiveDirection(1, 1))
        with self.assertRaises(ValueError):
            BlowUpPoint(0, 1, ProjectiveDirection(1, 1))

    def test_the_exceptional_fiber_does_not_select_one(self):
        points = [BlowUpPoint(0, 0, ProjectiveDirection(n, 1)) for n in range(-6, 7)]
        points.append(BlowUpPoint(0, 0, ProjectiveDirection(1, 0)))
        self.assertEqual(len(points), 14)
        self.assertNotEqual(points[6], points[7])
        self.assertNotEqual(points[7], points[8])
        with self.assertRaises(ValueError):
            BlowUpArc(RationalNoisePath((0,)), RationalNoisePath((0,)))

    def test_both_targets_use_the_same_arc_and_chart_rule(self):
        box = DeferredNoiseBox.from_number
        six_over_three = BlowUpArc(box(6).path, box(3).path)
        zero_over_zero = BlowUpArc(box(0).path, box(0).path)
        self.assertEqual(six_over_three.lifted_point(), BlowUpPoint(6, 3, ProjectiveDirection(2, 1)))
        self.assertEqual(zero_over_zero.lifted_point(), BlowUpPoint(0, 0, ProjectiveDirection(1, 1)))
        self.assertEqual(DeferredNoiseBox(six_over_three.quotient_path()).observe(), 2)
        self.assertEqual(zero_over_zero.quotient_path(), RationalNoisePath((1,)))
        self.assertNotEqual(six_over_three.quotient_path(), box(2).path)
        self.assertNotEqual(zero_over_zero.quotient_path(), box(1).path)

    def test_every_rational_input_pair_lifts_and_reconstructs(self):
        values = [Fraction(n, 2) for n in range(-6, 7)]
        for a, b in product(values, values):
            with self.subTest(a=a, b=b):
                left, right = DeferredNoiseBox.from_number(a), DeferredNoiseBox.from_number(b)
                arc = BlowUpArc(left.path, right.path)
                self.assertEqual(arc.reconstruct(), (left.path, right.path))
                point = arc.lifted_point()
                self.assertEqual((point.numerator, point.denominator), (a, b))
                expected = ProjectiveDirection(a, b) if a or b else ProjectiveDirection(1, 1)
                self.assertEqual(point.direction, expected)
                quotient = arc.quotient_path()
                self.assertEqual(quotient.multiply(right.path), left.path)
                if b != 0 or a == 0:
                    self.assertEqual(DeferredNoiseBox(quotient).observe(), a / b if b else 1)
                else:
                    self.assertIsNone(point.direction.finite_value())
                    with self.assertRaises(ValueError):
                        DeferredNoiseBox(quotient).observe()

    def test_both_charts_reconstruct_on_their_overlap(self):
        values = [Fraction(n, 2) for n in range(-6, 7)]
        for a, b in product(values, values):
            left, right = DeferredNoiseBox.from_number(a).path, DeferredNoiseBox.from_number(b).path
            if left.leading_term().order != right.leading_term().order:
                continue
            with self.subTest(a=a, b=b):
                arc = BlowUpArc(left, right)
                _, radial_b, q = arc.chart_coordinates("denominator")
                _, radial_a, s = arc.chart_coordinates("numerator")
                self.assertEqual(q.multiply(s), RationalNoisePath((1,)))
                self.assertEqual(radial_a, q.multiply(radial_b))
                self.assertEqual(radial_b, s.multiply(radial_a))
                self.assertEqual(arc.reconstruct("denominator"), (left, right))
                self.assertEqual(arc.reconstruct("numerator"), (left, right))

    def test_vanishing_orders_and_coefficients_determine_the_direction(self):
        coefficients = [Fraction(n, 2) for n in range(-6, 7)]
        for a, b, m, n in product(coefficients, [c for c in coefficients if c], range(1, 4), range(1, 4)):
            with self.subTest(a=a, b=b, m=m, n=n):
                left = RationalNoisePath((0,) * m + (a,))
                right = RationalNoisePath((0,) * n + (b,))
                arc = BlowUpArc(left, right)
                if a == 0 or m > n:
                    direction = ProjectiveDirection(0, 1)
                elif m < n:
                    direction = ProjectiveDirection(1, 0)
                else:
                    direction = ProjectiveDirection(a, b)
                self.assertEqual(arc.lifted_point(), BlowUpPoint(0, 0, direction))
                self.assertEqual(arc.reconstruct(), (left, right))

    def test_multiply_and_divide_restore_all_input_states_including_zero(self):
        values = [Fraction(n, 2) for n in range(-6, 7)]
        for a, b in product(values, values):
            with self.subTest(a=a, b=b):
                left, right = DeferredNoiseBox.from_number(a), DeferredNoiseBox.from_number(b)
                product_arc = BlowUpArc(left.multiply(right).path, right.path)
                restored = product_arc.quotient_path()
                self.assertEqual(restored, left.path)
                self.assertEqual(DeferredNoiseBox(restored).observe(), a)
                division_arc = BlowUpArc(left.path, right.path)
                self.assertEqual(division_arc.quotient_path().multiply(right.path), left.path)

    def test_zero_product_has_a_different_direction_from_the_input_zero(self):
        zero = DeferredNoiseBox.from_number(0)
        squared = zero.multiply(zero)
        input_ratio = BlowUpArc(zero.path, zero.path)
        product_ratio = BlowUpArc(squared.path, zero.path)
        self.assertEqual(input_ratio.lifted_point().direction.finite_value(), 1)
        self.assertEqual(product_ratio.lifted_point().direction.finite_value(), 0)
        self.assertEqual(product_ratio.quotient_path(), zero.path)
        self.assertNotEqual(squared.path, zero.path)
        self.assertEqual(squared.observe(), zero.observe())

    def test_boundary_points_forget_radial_scale_and_order(self):
        arcs = [BlowUpArc(RationalNoisePath((0,) * order + (coefficient,)),
                          RationalNoisePath((0,) * order + (coefficient,)))
                for order, coefficient in product(range(1, 4), (1, 2, 3))]
        for arc in arcs:
            self.assertEqual(arc.lifted_point(), BlowUpPoint(0, 0, ProjectiveDirection(1, 1)))
            self.assertEqual(arc.quotient_path(), RationalNoisePath((1,)))
            self.assertEqual(arc.reconstruct(), (arc.numerator, arc.denominator))
        self.assertNotEqual(arcs[0].chart_coordinates()[1], arcs[-1].chart_coordinates()[1])

    def test_limiting_direction_alone_does_not_restore_the_exact_state(self):
        left, right = DeferredNoiseBox.from_number(6).path, DeferredNoiseBox.from_number(3).path
        arc = BlowUpArc(left, right)
        direction_only = RationalNoisePath((arc.lifted_point().direction.finite_value(),))
        self.assertNotEqual(direction_only.multiply(right), left)
        self.assertEqual(arc.quotient_path().multiply(right), left)
        self.assertEqual(DeferredNoiseBox(direction_only.multiply(right)).observe(), 6)

    def test_retaining_a_pole_is_different_from_a_finite_affine_lift(self):
        one, zero = DeferredNoiseBox.from_number(1), DeferredNoiseBox.from_number(0)
        arc = BlowUpArc(one.path, zero.path)
        self.assertEqual(arc.chart_coordinates()[0], "numerator")
        self.assertEqual(arc.lifted_point(), BlowUpPoint(1, 0, ProjectiveDirection(1, 0)))
        quotient = arc.quotient_path()
        with self.assertRaises(ValueError):
            DeferredNoiseBox(quotient).observe()
        with self.assertRaises(ValueError):
            BlowUpArc(quotient, zero.path)
        self.assertEqual(quotient.multiply(zero.path), one.path)
        self.assertEqual(DeferredNoiseBox(quotient.multiply(zero.path)).observe(), 1)
        with self.assertRaises(ValueError):
            arc.chart_coordinates("denominator")

    def test_projective_zero_times_infinity_is_not_a_group_operation(self):
        zero_direction, infinite_direction = ProjectiveDirection(0, 1), ProjectiveDirection(1, 0)
        with self.assertRaises(ValueError):
            ProjectiveDirection(zero_direction.numerator * infinite_direction.numerator,
                                zero_direction.denominator * infinite_direction.denominator)
        one, zero = DeferredNoiseBox.from_number(1), DeferredNoiseBox.from_number(0)
        self.assertEqual(one.divide(zero).multiply(zero), one)

    def test_true_zero_division_is_not_repaired_by_a_projective_infinity(self):
        zero = RationalNoisePath((0,))
        noisy_zero = DeferredNoiseBox.from_number(0).path
        arc = BlowUpArc(noisy_zero, zero)
        self.assertEqual(arc.lifted_point(), BlowUpPoint(0, 0, ProjectiveDirection(1, 0)))
        with self.assertRaises(ValueError):
            arc.quotient_path()
        numerator_zero = BlowUpArc(zero, noisy_zero)
        self.assertEqual(numerator_zero.lifted_point().direction.finite_value(), 0)
        self.assertEqual(numerator_zero.quotient_path(), zero)
        for value in (-2, 0, 1, 3):
            original = DeferredNoiseBox.from_number(value).path
            self.assertEqual(original.multiply(zero), zero)

    def test_removable_factors_do_not_change_the_lifted_point(self):
        left = RationalNoisePath((0, 6, 1), (0, 1))
        right = RationalNoisePath((0, 3, 1), (0, 1))
        self.assertEqual(left.leading_term(), ScaleBox(6, 0))
        self.assertEqual(right.leading_term(), ScaleBox(3, 0))
        arc = BlowUpArc(left, right)
        self.assertEqual(arc.lifted_point(), BlowUpPoint(6, 3, ProjectiveDirection(2, 1)))
        self.assertEqual(arc.reconstruct(), (left, right))
        self.assertIsNone(RationalNoisePath((0,)).leading_term())
        self.assertEqual(RationalNoisePath((1,), (0, 1)).leading_term(), ScaleBox(1, -1))

    def test_reencoding_a_zero_product_discards_its_direction(self):
        box = DeferredNoiseBox.from_number
        numerator = box(2).multiply(box(0))
        retained = BlowUpArc(numerator.path, box(0).path)
        reencoded = BlowUpArc(box(numerator.observe()).path, box(0).path)
        self.assertEqual(retained.lifted_point().direction.finite_value(), 2)
        self.assertEqual(reencoded.lifted_point().direction.finite_value(), 1)
        self.assertEqual(retained.quotient_path(), box(2).path)


class TestDeferredNoiseBoxes(unittest.TestCase):
    def test_rational_function_equality_cancels_common_factors(self):
        self.assertEqual(RationalNoisePath((0, 2), (0, 1)), RationalNoisePath((2,)))
        self.assertEqual(RationalNoisePath((0, 0), (0, 1)), RationalNoisePath((0,)))
        self.assertNotEqual(RationalNoisePath((0, 1)), RationalNoisePath((0, 0, 1)))
        with self.assertRaises(ValueError):
            RationalNoisePath((1,), (0, 0))

    def test_every_input_uses_the_same_definition_and_is_invertible(self):
        for value in [Fraction(n, 2) for n in range(-6, 7)]:
            box = DeferredNoiseBox.from_number(value)
            self.assertEqual(box.path, RationalNoisePath((value, 1)))
            self.assertTrue(box.invertible)
            self.assertEqual(box.samples(Fraction(1, 32)),
                             (value + Fraction(1, 32), value - Fraction(1, 32)))

    def test_zero_multiplication_is_reversible_before_observation(self):
        zero = DeferredNoiseBox.from_number(0)
        for value in [Fraction(n, 2) for n in range(-6, 7)]:
            with self.subTest(value=value):
                original = DeferredNoiseBox.from_number(value)
                restored = original.multiply(zero).divide(zero)
                self.assertEqual(restored, original)
                self.assertEqual(restored.observe(), value)
                self.assertEqual(restored.samples(Fraction(1, 32)),
                                 original.samples(Fraction(1, 32)))
                self.assertEqual(original.divide(zero).multiply(zero), original)

    def test_general_multiply_and_divide_restore_the_exact_state(self):
        values = [Fraction(n, 2) for n in range(-6, 7)]
        for a, b in product(values, values):
            with self.subTest(a=a, b=b):
                left, right = DeferredNoiseBox.from_number(a), DeferredNoiseBox.from_number(b)
                self.assertEqual(left.multiply(right).divide(right), left)
                self.assertEqual(left.divide(right).multiply(right), left)
                self.assertEqual(left.multiply(right).divide(right).observe(), a)

    def test_ring_laws_hold_for_the_retained_states(self):
        box = DeferredNoiseBox.from_number
        states = [DeferredNoiseBox.constant(0), DeferredNoiseBox.constant(1),
                  box(-1), box(0), box(1), box(0).multiply(box(0))]
        for a, b, c in product(states, repeat=3):
            with self.subTest(a=a, b=b, c=c):
                self.assertEqual(a.add(b), b.add(a))
                self.assertEqual(a.multiply(b), b.multiply(a))
                self.assertEqual(a.add(b).add(c), a.add(b.add(c)))
                self.assertEqual(a.multiply(b).multiply(c), a.multiply(b.multiply(c)))
                self.assertEqual(a.multiply(b.add(c)), a.multiply(b).add(a.multiply(c)))
                self.assertEqual(a.add(DeferredNoiseBox.constant(0)), a)
                self.assertEqual(a.multiply(DeferredNoiseBox.constant(1)), a)

    def test_inverse_and_quotient_composition_hold_for_nonzero_states(self):
        states = [DeferredNoiseBox.from_number(Fraction(n, 2)) for n in range(-3, 4)]
        for a, b, c in product(states, repeat=3):
            with self.subTest(a=a, b=b, c=c):
                self.assertEqual(a.divide(b).multiply(b.divide(c)), a.divide(c))
                self.assertEqual(a.divide(b).multiply(b.divide(a)), DeferredNoiseBox.constant(1))

    def test_both_targets_have_the_required_final_observations(self):
        box = DeferredNoiseBox.from_number
        quotient = box(6).divide(box(3))
        self.assertEqual(quotient.observe(), 2)
        self.assertNotEqual(quotient, box(2))
        self.assertNotEqual(quotient.regularization().mean_at(Fraction(1, 10)), 2)
        self.assertEqual(box(0).divide(box(0)), DeferredNoiseBox.constant(1))
        self.assertEqual(box(0).divide(box(0)).observe(), 1)

    def test_the_exact_unit_is_not_the_noisy_input_one(self):
        unit, noisy_one = DeferredNoiseBox.constant(1), DeferredNoiseBox.from_number(1)
        self.assertNotEqual(unit, noisy_one)
        self.assertEqual(unit.observe(), noisy_one.observe())
        for value in [Fraction(n, 2) for n in range(-6, 7)]:
            box = DeferredNoiseBox.from_number(value)
            self.assertEqual(box.divide(box), unit)
            self.assertEqual(box.multiply(unit), box)

    def test_true_zero_is_not_the_noisy_input_zero_and_has_no_inverse(self):
        noisy_zero, true_zero = DeferredNoiseBox.from_number(0), DeferredNoiseBox.constant(0)
        self.assertNotEqual(noisy_zero, true_zero)
        self.assertEqual(noisy_zero.observe(), true_zero.observe())
        self.assertTrue(noisy_zero.invertible)
        self.assertFalse(true_zero.invertible)
        for value in (-2, 0, 1, 3):
            box = DeferredNoiseBox.from_number(value)
            self.assertEqual(box.subtract(box), true_zero)
            self.assertEqual(box.multiply(true_zero), true_zero)
            with self.assertRaises(ValueError):
                box.divide(true_zero)
        with self.assertRaises(ValueError):
            true_zero.divide(true_zero)

    def test_different_zero_observations_have_different_quotients(self):
        zero = DeferredNoiseBox.from_number(0)
        squared = zero.multiply(zero)
        doubled = DeferredNoiseBox.constant(2).multiply(zero)
        for state in (zero, squared, doubled, DeferredNoiseBox.constant(0)):
            self.assertEqual(state.observe(), 0)
        self.assertNotEqual(zero, squared)
        self.assertEqual(zero.divide(zero).observe(), 1)
        self.assertEqual(squared.divide(zero).observe(), 0)
        self.assertEqual(doubled.divide(zero).observe(), 2)
        with self.assertRaises(ValueError):
            zero.divide(squared).observe()

    def test_unstable_intermediates_can_be_retained_and_then_cancelled(self):
        one, zero = DeferredNoiseBox.from_number(1), DeferredNoiseBox.from_number(0)
        intermediate = one.divide(zero)
        result = intermediate.regularization()
        self.assertEqual(result.mean_limit.value, 1)
        self.assertFalse(result.stable)
        with self.assertRaises(ValueError):
            intermediate.observe()
        restored = intermediate.multiply(zero)
        self.assertEqual(restored, one)
        self.assertEqual(restored.observe(), 1)
        odd_pole = DeferredNoiseBox.constant(1).divide(zero)
        self.assertEqual(odd_pole.regularization().mean_limit.value, 0)
        with self.assertRaises(ValueError):
            odd_pole.observe()

    def test_final_only_and_stepwise_regularization_give_different_answers(self):
        box = DeferredNoiseBox.from_number
        deferred = box(2).multiply(box(0)).divide(box(0))
        stepwise = FluctuatingBox(2).multiply(FluctuatingBox(0)).divide(FluctuatingBox(0))
        self.assertEqual(deferred.observe(), 2)
        self.assertEqual(stepwise.value, 1)
        self.assertEqual(box(0).multiply(box(0)).divide(box(0)), box(0))
        self.assertEqual(box(0).multiply(box(0)).divide(box(0)).observe(), 0)

    def test_observation_preserves_addition_and_multiplication_of_stable_states(self):
        box = DeferredNoiseBox.from_number
        states = [DeferredNoiseBox.constant(0), DeferredNoiseBox.constant(1),
                  box(0), box(0).multiply(box(0)), box(2)]
        for a, b in product(states, repeat=2):
            with self.subTest(a=a, b=b):
                self.assertEqual(a.add(b).observe(), a.observe() + b.observe())
                self.assertEqual(a.subtract(b).observe(), a.observe() - b.observe())
                self.assertEqual(a.multiply(b).observe(), a.observe() * b.observe())

    def test_ordinary_arithmetic_agrees_at_the_final_observation(self):
        values = [Fraction(n, 2) for n in range(-3, 4)]
        for a, b in product(values, values):
            with self.subTest(a=a, b=b):
                left, right = DeferredNoiseBox.from_number(a), DeferredNoiseBox.from_number(b)
                self.assertEqual(left.add(right).observe(), a + b)
                self.assertEqual(left.subtract(right).observe(), a - b)
                self.assertEqual(left.multiply(right).observe(), a * b)
                if b != 0:
                    self.assertEqual(left.divide(right).observe(), a / b)

    def test_finite_parameter_roots_are_not_the_formal_zero(self):
        quotient = DeferredNoiseBox.from_number(2).divide(DeferredNoiseBox.from_number(Fraction(1, 2)))
        self.assertEqual(quotient.observe(), 4)
        self.assertEqual(quotient.samples(Fraction(1, 4)), (3, 7))
        with self.assertRaises(ZeroDivisionError):
            quotient.samples(Fraction(1, 2))
        restored = quotient.multiply(DeferredNoiseBox.from_number(Fraction(1, 2)))
        self.assertEqual(restored, DeferredNoiseBox.from_number(2))


def report_wheel_models():
    print("\nWheels: 除算を常に定義する代数（Carlström 2001/2004 Definition 1.1・⊙_S A）")
    print("元は [x,y]、/[x,y]=[y,x]、a/b は a·/b。0/0=⊥（nullity）、1/0=∞ が別の元として残る。")
    rational = RationalWheelRing()
    polynomial = PolynomialWheelRing()
    modular = ModularWheelRing(6)
    print(f"  公理チェック: Q 上の違反 {wheel_axiom_violations(rational, WHEEL_SAMPLE)}、"
          f"Q[t] 上の違反 {wheel_axiom_violations(polynomial, ((Fraction(0), Fraction(1)), (Fraction(2), Fraction(1)), (Fraction(1),)))}、"
          f"Z/6Z 上の違反 {wheel_axiom_violations(modular, range(6))}")
    zero = Wheel.of(rational, 0)
    nullity, infinity = zero.nullity, zero.infinity
    quotient = Wheel.of(rational, 6).divide(Wheel.of(rational, 3))
    print(f"  6÷3 = {quotient}（2 に一致: {quotient == Wheel.of(rational, 2)}）")
    print(f"  0÷0 = {zero.divide(zero)}（⊥ と一致: {zero.divide(zero) == nullity}、1 と一致: {zero.divide(zero) == zero.one}）")
    print(f"  1÷0 = {Wheel.of(rational, 1).divide(zero)}（∞ と一致: {Wheel.of(rational, 1).divide(zero) == infinity}、⊥ とは別: {infinity != nullity}）")
    print(f"  0·⊥ = {zero.multiply(nullity)}、0·∞ = {zero.multiply(infinity)}"
          f"（どちらも 0 でない＝『0x=0』は壊れる）")
    print(f"  (2×0)÷0 = {Wheel.of(rational, 2).multiply(zero).divide(zero)}（2 に戻る: "
          f"{Wheel.of(rational, 2).multiply(zero).divide(zero) == Wheel.of(rational, 2)}）")
    displayed = Wheel.of(polynomial, (Fraction(0), Fraction(1)))
    two = Wheel.of(polynomial, (Fraction(2), Fraction(1)))
    true_zero = Wheel.of(polynomial, polynomial.zero)
    print(f"  Q[t] で表示0を担う元 t: t÷t = {displayed.divide(displayed)}（1 と一致: "
          f"{displayed.divide(displayed) == displayed.one}）、(2+t)·t÷t = "
          f"{two.multiply(displayed).divide(displayed)}（2+t に戻る: "
          f"{two.multiply(displayed).divide(displayed) == two}）")
    print(f"  同じ Q[t] の真のゼロ: 0÷0 = {true_zero.divide(true_zero)}（⊥ であって 1 でない: "
          f"{true_zero.divide(true_zero) != true_zero.one}）")
    print(f"  S に 0 を入れると wheel は自明化（Z/1Z,Z/2Z,Z/6Z,Z/12Z で "
          f"{[wheel_zero_in_S_collapses_to_trivial(n) for n in (1, 2, 6, 12)]}）。"
          "⊥=1 は自明な wheel でだけ起きる。")
    print(f"  S の選び方が規約の実体: S=非零元なら [6,3]=[2,1]、S={{1}} なら [6,3]≠[2,1]"
          f"（約分されない元 {wheel_distinct_elements(RationalWheelRing(unit_set=(1,)), [0, 1, 2, 3, 6], [1, 2, 3])} 個、"
          f"S=非零元では {wheel_distinct_elements(rational, [0, 1, 2, 3, 6], [1, 2, 3])} 個）")
    print("  Wheels は 0÷0=1 を返さない。⊥ と ∞ を別々の元として持ち、約分の可否は S の選び方が決める。")


def report_meadow_models():
    print("\nMeadows: 逆元を総定義した可換環（Bergstra ら。arXiv:1406.6878 Table 1・Table 2）")
    print("involutive meadow は 0⁻¹=0、common meadow は 0⁻¹=a（追加値が全演算に伝播）。")
    print(f"  公理チェック: involutive の違反 {involutive_meadow_violations()}（Table 1 の10式のみ）、"
          f"common の違反 {common_meadow_violations()}")
    print(f"  導出則チェック: involutive の導出4式（0·x=0, 0⁻¹=0, (x·y)⁻¹=x⁻¹·y⁻¹, (−x)⁻¹=−(x⁻¹)）の違反 "
          f"{involutive_meadow_derived_violations()}。これらは公理でないので公理違反とは別に数える。")
    for name, build in (("involutive", InvolutiveMeadow), ("common", CommonMeadow)):
        six, three, zero = (build(value) for value in (6, 3, 0))
        two = build(2)
        self_division = zero.divide(zero)
        restored = two.multiply(zero).divide(zero)
        shown = "a" if isinstance(self_division.value, _AdditionalValue) else self_division.value
        restored_shown = "a" if isinstance(restored.value, _AdditionalValue) else restored.value
        print(f"  {name}: 6÷3={six.divide(three).value}（2 に一致: {six.divide(three) == two}）、"
              f"0÷0={shown}、(2×0)÷0={restored_shown}（2 に戻る: {restored == two}）")
    print(f"  喩示（Meadows 公理は未使用）: Z/7Z で 0÷0 が取り得る値は {modular_zero_quotients(7)}"
          "（n=2..12 で全て同じ）。0·x=0 が inv(0) の選び方を初めから無効にしている。")
    print("  同じく喩示: 0÷0=1 を実現する総逆元写像の個数 "
          + "、".join(f"n={n}で{zero_over_zero_equals_one_implementations(n)}件"
                      for n in (2, 3, 4, 5)))
    print("  対照: 外部の約定として Lean 4 の Mathlib `Field` を同じ検査に掛けた。"
          f"10公理の違反 {mathlib_field_meadow_law_violations()}、導出則4式の違反 "
          f"{mathlib_field_derived_violations()}（台 Q 上は Q₀ と同じ代数になる）。")
    print("  同じ規約の副作用: 標数 p の体では "
          f"1÷p = {mathlib_rational_cast_in_characteristic(7)['one_over_p']}"
          "（Z/7Z 実測）。Mathlib の doc が「強制される」と書いている帰結で、"
          "壊れるのは除算でなく ℚ からの埋め込み側。")
    print("  取消しを 0 にも課すと残るのは自明環のみ（Z/nZ の実測、n=1 で真、n>=2 で偽）。"
          "この範囲だけの結果であり、任意の meadow に対する定理は示していない。")
    print("  対照: Q(t) では X₀·X₀=t² が真のゼロでなく、X₀÷X₀=1 と (X₂·X₀)÷X₀=X₂ が同時に立つ。")
    print("  自己指摘: Q(t) 側も「規約なし」ではない。1÷X₀=1/t の対称平均は 0 で有限に出るが、"
          "それを採用しないのは安定条件（両標本それぞれが有限極限を持つ）という第二の規約による。")
    print("  Meadows は 0÷0=1 を返さない。代わりに未定義を値として運ぶ規約を先に選んだ体系。")


def report_blow_up_boxes():
    print("\nブローアップ: (A,B,[U:V])、A*V=B*U")
    print("全数字の入力はX_a=a+t。分母側(B,A/B)と分子側(A,B/A)の二チャート。")
    box = DeferredNoiseBox.from_number
    for a, b in ((6, 3), (0, 0), (0, 2), (1, 0)):
        arc = BlowUpArc(box(a).path, box(b).path)
        point = arc.lifted_point()
        value = point.direction.finite_value()
        direction = "∞（有限の観測値ではない）" if value is None else str(value)
        print(f"  {a}÷{b}: 境界の比={direction}、チャート={arc.chart_coordinates()[0]}、"
              f"元の組の厳密復元={arc.reconstruct() == (box(a).path, box(b).path)}")
    for a in (0, 2, 3, Fraction(-1, 2)):
        original, zero = box(a), box(0)
        arc = BlowUpArc(original.multiply(zero).path, zero.path)
        restored = DeferredNoiseBox(arc.quotient_path())
        print(f"  ({a}×0)÷0: 方向={arc.lifted_point().direction.finite_value()}、"
              f"状態復元={restored == original}、最終観測={restored.observe()}")
    print("  原点には全射影方向が残り、1だけは選ばれない。共有の弧(t,t)が方向1を選ぶ。")
    print("  境界点だけでは消滅次数と高次係数を失う。厳密逆演算には弧全体の保持が必要。")
    print("  真のゼロを分母にした商は未定義。方向∞があっても数の逆元にはならない。")
    print("  幾何は方向を整理し、可逆性は既存の有理関数体Q(t)が担う。")


def report_deferred_noise_boxes():
    print("\n途中状態を保持して最後だけ正則化: Q(t)、t=εZ")
    box = DeferredNoiseBox.from_number
    for value in (0, 2, 3, Fraction(-1, 2)):
        original = box(value)
        product_state = original.multiply(box(0))
        restored = product_state.divide(box(0))
        print(f"  ({value}×0)÷0: 状態一致={restored == original}、最終観測={restored.observe()}")
    print(f"  6÷3の最終観測={box(6).divide(box(3)).observe()}")
    print(f"  0÷0は定数1の状態: {box(0).divide(box(0)) == DeferredNoiseBox.constant(1)}")
    print("  tとt²はいずれも観測0だが、tで割ると最終観測は1と0。")
    print("  揺らぐ0=tは非ゼロ有理関数。真のゼロ=X_a-X_aは非可逆。")
    print("  内部の乗除は非ゼロ状態で厳密に可逆。最終観測が不安定な1÷0は採用しない。")
    print("  乗法の単位元は定数1で、揺らぐ入力1=1+tとは異なる。")
    print("  共有ノイズの単一式f(t)に限定した構成であり、独立な全標本状態へ一般化しない。")


def report_fluctuating_boxes():
    print("\n確率論と正則化: 全数字X_a(ε)=a+εZ、Z=±1等確率を共有")
    for value in (0, 1, 2, 3, 6):
        samples = FluctuatingBox(value).samples(Fraction(1, 10))
        print(f"  a={value}: 標本={samples}、平均={Fraction(value)}、分散=1/100")
    for a, b in ((6, 3), (0, 0), (0, 2), (1, 0)):
        result = noise_division_analysis(a, b)
        print(f"  {a}÷{b}: 平均の極限={result.mean_limit.value}、安定={result.stable}")
    print("6÷3の有限εでの平均は2+ε²/(9-ε²)。2は正則化した演算の厳密値。")
    print("共有・同幅の0÷0は1。独立ノイズなら0、相関ρ・幅c,dならcρ/d。")
    print("1÷0の平均は相殺で1になるが、絶対値期待値は1/εで発散し、安定正則化では拒否する。")
    print("固定有限標本の正の確率では、各経路の有限極限が0近傍の一様可積分性を保証する。")
    print("加法・乗法・分配律を保てるが、演算ごとの再符号化により(2×0)÷0=1≠2。")
    print("量子性や現実の量子ゆらぎを証明したモデルではない。")


def report_intrinsic_boxes():
    print("\n全数字の一様な固有定義: B(a)=exp(min(a-1,0))*max(a,1)")
    print("正実数への全単射。境界は1で、入力0だけの専用分岐はない。")
    print("箱(c,h)はc*exp(h)。乗法は(cd,h+k)、除法は(c/d,h-k)。")
    box = IntrinsicBox.from_number
    for a, b in ((6, 3), (0, 0), (0, 2), (1, 2)):
        result = box(a).divide(box(b))
        print(f"  B({a}) / B({b}) = {result}; 復号の数値近似={result.decoded_value():.12g}")
    print(f"  B(0)*B(0)={box(0).multiply(box(0))}=B(-1)。通常の0*0=0は保存しない。")
    print("除法の逆演算・乗法群の法則は厳密に成立するが、通常の加法との分配律を保存しない。")
    print("実装は有理数入力とc*exp(h)の記号演算。復号表示だけが浮動小数点近似。")
    print("比較: B(a)=a+tを演算ごとに有限極限で正規化すれば、通常の加法・乗法と両目標は両立する。")
    print("ただし正規化モデルの0/0=1は選択規約で、乗法の一意な逆演算ではない。1/0は有限値なし。")


def report_universal_boxes():
    print("\n全数を共通スケールの箱として扱うモデル")
    print("完全な箱は a+ε。先頭項だけ残すと、非ゼロaは(a,0)、ゼロは(1,1)。")
    print("箱(c,k)は c*ε^k を意味する。共通の割り算は(c,k)/(d,l)=(c/d,k-l)。")
    for a, b in ((6, 3), (0, 0), (0, 2), (1, 0)):
        quotient = leading_box(a).divide(leading_box(b))
        print(f"  B({a}) / B({b}) -> {quotient}, 有限表示={quotient.finite_part()}")
    epsilon = Fraction(1, 100)
    full_ratio = uniform_box_value(6, epsilon) / uniform_box_value(3, epsilon)
    print(f"完全な一様箱では ε=1/100 の6÷3は {full_ratio} で、厳密には2でない。")
    print("(6+ε)/(3+ε)=2-ε/(3+ε) なので、2はε→0+の極限または先頭項の値。")
    print("ゼロ箱εの自己比は1。ただしεは真の加法零元0ではない。")
    print("非ゼロ単項式では乗法の交換・結合・逆演算・比の合成が成立。")
    print("単項式だけでは加算に閉じない。有理関数まで広げる場合も、数から箱への対応は加法を保存しない。")
    print("B(0)+B(0)=2ε、B(3)-B(3)=真の0、B(2)*B(0)=2ε。")
    print("表示0どうしでもε/ε=1と2ε/ε=2があり、表示だけの0/0は一意にならない。")


def report_box_ratios():
    print("\n箱の個数と中身を分離した比: q*分母状態=分子状態")
    for numerator, denominator in (
        (BoxState(1, 0), BoxState(1, 0)),
        (BoxState(2, 0), BoxState(1, 0)),
        (BoxState(1, 0), BoxState(2, 0)),
        (BoxState(2, 10), BoxState(1, 5)),
        (BoxState(1, 2), BoxState(1, 3)),
        (BoxState(0, 0), BoxState(0, 0)),
        (BoxState(1, 0), BoxState(0, 0)),
    ):
        result = box_ratio(numerator, denominator)
        print(f"  {numerator} / {denominator}: {result.kind}, {result.value}")
    print("空の箱(1,0)は、箱なし(0,0)と異なる非ゼロの状態。空箱どうしの比は成立する。")
    print("箱数を消すと1/1も2/1も中身は0/0になるが、比は1と2で違う。")
    print("したがって標準の数値0/0への一意の拡張にはならない。")
    print("倍率は有理数で扱う。半分の箱を許さない離散的な運用は別の制約。")


def report():
    print("二つの示唆の修正版: 値・履歴・演算済み状態を区別")
    for a, b in ((1, 2), (1, 0), (0, 0)):
        result = division_solutions(a, b)
        print(f"  q*{b}={a}: 解集合={result.kind}, 一意値={result.value}")
    print("標準の除算は一意解があるときだけ。none/all は数値の商ではない。")

    for label, seq in (("初期化", ()),
                       ("1-1", (("add", 1), ("sub", 1))),
                       ("5*0", (("add", 5), ("mul", 0))),
                       ("7*0", (("add", 7), ("mul", 0)))):
        display, ledger = run(seq)
        print(f"  {label}: 表示={display}, 演算済み={bool(ledger)}, "
              f"履歴復元={recover_last_zero_input(ledger)}")
    print("None は復元用履歴がないという意味で、方程式に解がないという意味ではない。")

    for depth in (0, 1, 2, 3, 4):
        counts, recovered = scan(depth)
        print(f"  深さ{depth}: 全{counts['total']}列、表示0={counts['display_zero']}、"
              f"履歴復元={counts['history_recovered']}、"
              f"復元履歴なし={counts['history_missing']}、復元値{len(recovered)}種")
    print("深さ4の216/315はこのキー集合の履歴復元率。ゼロ除算の成功率ではない。")

    for value in (5, 7):
        encoded = reversible_step(value, 0, "mul", 0)
        restored = inverse_reversible_step(*encoded, "mul", 0)
        print(f"  可逆格納: ({value},0) -> {encoded} -> {restored}")
    print("一般の補助状態でも0掛けの拡張は座標交換。元の値は数値0でなく補助状態にある。")
    print(f"  121入力の可逆格納: 補助状態は最低121種類、固定長7 bit。"
          f"一様入力のエントロピーは {math.log2(121):.6f} bit。")
    print("判定: 標準の逆演算としてのゼロ除算は成立しない。補助記憶からの復元は可能。")
    print("表示0だけから算術演算済みとは言えない。初期化も計算と呼ぶ読みは別に扱う。")
    print("以前の『半分解けた』『未停止が除算の本質』という結論は撤回。")
    report_box_ratios()
    report_universal_boxes()
    report_intrinsic_boxes()
    report_fluctuating_boxes()
    report_deferred_noise_boxes()
    report_blow_up_boxes()
    report_meadow_models()
    report_wheel_models()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    if args.test:
        unittest.main(argv=[__file__], verbosity=2)
    else:
        report()
