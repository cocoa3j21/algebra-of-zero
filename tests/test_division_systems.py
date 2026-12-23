"""八系の比較表を期待値として固定する。

Q₀ / Q_a / wheels の数字は 2026-12-20 に `zero_division_two_hints.py`
（152件・15,328サブテスト）で実測した結果と同じもの、transreal の数字は同日
原典 *Perspex Machine VIII*（SPIE 6499, 2007）の公理 [A4]/[A9]/[A15]–[A22]/[A30] と
定理 [T19]/[T28]/[T69]/[T78] を PDF で照合して置いた。Mathlib の列は 2026-12-22 に
`Mathlib.Algebra.GroupWithZero.Defs` を閲覧して写した。表が仕様なので、
セルを変えたら元になった側でも確認する。
"""

from fractions import Fraction
import json
from pathlib import Path

import pytest

import division_systems
from division_systems import (
    SYSTEMS,
    SYSTEM_LABELS,
    CommonMeadow,
    GroupWithZero,
    InvolutiveMeadow,
    IntegerField,
    Quad,
    QuadraticField,
    RationalField,
    ClearBoard,
    HyperReal,
    SharedArc,
    Transreal,
    Wheel,
    build_matrix,
    divide,
    equation_solution_sets,
    inverse_holds_for_nonzero_divisors,
    multiply,
    of,
    returned_value_solves_equation,
    representative_restoration,
    sh_standard_part_probe,
    sh_sequence_probe,
    transreal_cells,
    transreal_closure,
    zero_annihilation_breaks_at,
)
from zero_division_two_hints import MEADOW_SAMPLE, MathlibField

SYSTEMS = ("Q0", "mathlib", "Qa", "wheel", "transreal", "Q(t)", "sh", "clear")

# 解集合は台 Q の方程式の話なので、八系のどの規約にも従わない。
SOLUTION_SETS = ["6÷3:一意", "0÷3:一意", "3÷0:空", "0÷0:全域"]

# 表示名は JSON を再生成するだけで追従してしまう（committed↔live 突合だけでは意味を張れない）。
# なので期待値をここに写す。Mathlib 列の label が `Field` でなく `GroupWithZero` なのは、
# 条文が生えている層の実測に合わせている（2026-12-23、Defs.lean / Basic.lean）。
EXPECTED_LABELS = {
    "Q0": "Q₀（involutive meadow）",
    "mathlib": "Mathlib `GroupWithZero`（Lean 4）",
    "Qa": "Q_a（common meadow）",
    "wheel": "wheels ⊙_S Q",
    "transreal": "transreal Rᵀ（Anderson ら）",
    "Q(t)": "Q(t) 共有揺らぎ",
    "sh": "`*ℝ` + sh（非標準解析）",
    "clear": "clear（盤面全消し）",
}

EXPECTED_MATRIX = {
    "Q0": {
        "six_divided_by_three": "2",
        "six_divided_by_three_is_two": True,
        "zero_divided_by_zero": "0",
        "zero_divided_by_zero_is_one": False,
        "one_divided_by_zero": "0",
        "two_times_zero_over_zero": "0",
        "representative_restoration": "0 で 0/2 復元（厳密 0/2）",
        "inverse_holds_for_nonzero_divisors": True,
        "zero_annihilation_breaks_at": [],
        "solution_set_by_equation": SOLUTION_SETS,
        "returned_value_solves_equation": ["6÷3:満たす", "0÷3:満たす",
                                           "3÷0:満たさない", "0÷0:満たす"],
        "zero_over_zero_one_needs": "系を自明化しなければならない",
    },
    # Lean 4 の Mathlib が `GroupWithZero` に課している規約。台 Q の値は Q₀ と一字も違わない
    # （12 セル中 11 セル一致、割った結果を立てる列はすべて同一）。違うのは注記列だけで、
    # そこには原典側が要求している `Nontrivial` を載せる。
    "mathlib": {
        "six_divided_by_three": "2",
        "six_divided_by_three_is_two": True,
        "zero_divided_by_zero": "0",
        "zero_divided_by_zero_is_one": False,
        "one_divided_by_zero": "0",
        "two_times_zero_over_zero": "0",
        "representative_restoration": "0 で 0/2 復元（厳密 0/2）",
        "inverse_holds_for_nonzero_divisors": True,
        "zero_annihilation_breaks_at": [],
        "solution_set_by_equation": SOLUTION_SETS,
        "returned_value_solves_equation": ["6÷3:満たす", "0÷3:満たす",
                                           "3÷0:満たさない", "0÷0:満たす"],
        "zero_over_zero_one_needs": "`inv_zero` と `mul_inv_cancel` は両方 typeclass の member。"
                                    "掛け戻しの方は `a ≠ 0` を仮定に取らないと書けないが、"
                                    "掛けた元に戻す式は仮定なしで定理。"
                                    "`Nontrivial` を extends するので自明化に逃げられない",
    },
    "Qa": {
        "six_divided_by_three": "2",
        "six_divided_by_three_is_two": True,
        "zero_divided_by_zero": "a",
        "zero_divided_by_zero_is_one": False,
        "one_divided_by_zero": "a",
        "two_times_zero_over_zero": "a",
        "representative_restoration": "0 で 0/2 復元（厳密 0/2）",
        "inverse_holds_for_nonzero_divisors": True,
        "zero_annihilation_breaks_at": ["a"],
        "solution_set_by_equation": SOLUTION_SETS,
        "returned_value_solves_equation": ["6÷3:満たす", "0÷3:満たす",
                                           "3÷0:満たさない", "0÷0:満たさない"],
        "zero_over_zero_one_needs": "追加値 a を 1 と同一視すれば自明化",
    },
    "wheel": {
        "six_divided_by_three": "[6,3]",
        "six_divided_by_three_is_two": True,
        "zero_divided_by_zero": "[0,0]",
        "zero_divided_by_zero_is_one": False,
        "one_divided_by_zero": "[1,0]",
        "two_times_zero_over_zero": "[0,0]",
        "representative_restoration": "0 で 0/2 復元（厳密 0/2）",
        "inverse_holds_for_nonzero_divisors": True,
        "zero_annihilation_breaks_at": ["⊥", "∞"],
        "solution_set_by_equation": SOLUTION_SETS,
        "returned_value_solves_equation": ["6÷3:満たす", "0÷3:満たす",
                                           "3÷0:満たさない", "0÷0:満たさない"],
        "zero_over_zero_one_needs": "S に 0 を入れれば自明 wheel",
    },
    "transreal": {
        "six_divided_by_three": "2",
        "six_divided_by_three_is_two": True,
        "zero_divided_by_zero": "Φ",
        "zero_divided_by_zero_is_one": False,
        "one_divided_by_zero": "∞",
        "two_times_zero_over_zero": "Φ",
        "representative_restoration": "0 で 0/2 復元（厳密 0/2）",
        "inverse_holds_for_nonzero_divisors": True,
        "zero_annihilation_breaks_at": ["∞", "−∞", "Φ"],
        "solution_set_by_equation": SOLUTION_SETS,
        "returned_value_solves_equation": ["6÷3:満たす", "0÷3:満たす",
                                           "3÷0:満たさない", "0÷0:満たさない"],
        "zero_over_zero_one_needs":
            "Φ を 1 と同一視すれば自明化（[A15] Φ×a=Φ が [A14] 1×a=a と衝突）",
    },
    "Q(t)": {
        "six_divided_by_three": "2",
        "six_divided_by_three_is_two": True,
        "zero_divided_by_zero": "1",
        "zero_divided_by_zero_is_one": True,
        "one_divided_by_zero": "観測拒否",
        "two_times_zero_over_zero": "2",
        "representative_restoration": "t で 2/2 復元（厳密 2/2）",
        "inverse_holds_for_nonzero_divisors": True,
        "zero_annihilation_breaks_at": [],
        "solution_set_by_equation": SOLUTION_SETS,
        "returned_value_solves_equation": ["6÷3:満たす", "0÷3:満たす",
                                           "3÷0:満たす(商は観測拒否)", "0÷0:満たす"],
        "zero_over_zero_one_needs": "分子と分母に同じ揺らぎ t を共有させる規約",
    },
    # 第六・第七の系は 0÷0 に**値を立てない**。空セルの埋め方が違うので、
    # 「満たさない」（値を立てた側）と「値を返さない」（元が無い側）が別の文字列になる。
    "sh": {
        "six_divided_by_three": "2",
        "six_divided_by_three_is_two": True,
        "zero_divided_by_zero": "値を返さない",
        "zero_divided_by_zero_is_one": False,
        "one_divided_by_zero": "値を返さない",
        "two_times_zero_over_zero": "値を返さない",
        "representative_restoration": "ε で 2/2 復元（厳密 2/2）",
        "inverse_holds_for_nonzero_divisors": True,
        "zero_annihilation_breaks_at": [],
        "solution_set_by_equation": SOLUTION_SETS,
        "returned_value_solves_equation": ["6÷3:満たす", "0÷3:満たす",
                                           "3÷0:値を返さない", "0÷0:値を返さない"],
        "zero_over_zero_one_needs":
            "0÷0 は元が存在しない。1 を言うには 0 を 0 でない無限小 ε に差し替える（`ε÷ε=1`）",
    },
    "clear": {
        "six_divided_by_three": "2",
        "six_divided_by_three_is_two": True,
        "zero_divided_by_zero": "盤面消去",
        "zero_divided_by_zero_is_one": False,
        "one_divided_by_zero": "盤面消去",
        "two_times_zero_over_zero": "盤面消去",
        "representative_restoration": "0 で 0/2 復元（厳密 0/2）",
        "inverse_holds_for_nonzero_divisors": True,
        "zero_annihilation_breaks_at": [],
        "solution_set_by_equation": SOLUTION_SETS,
        "returned_value_solves_equation": ["6÷3:満たす", "0÷3:満たす",
                                           "3÷0:満たさない", "0÷0:満たさない"],
        "zero_over_zero_one_needs":
            "盤面を捨てた時点で値が無い。1 を言うには消えた盤面を復活させる別 sort が要る",
    },
}


class TestComparisonTable:
    def test_matrix_matches_the_recorded_cells(self):
        assert build_matrix() == EXPECTED_MATRIX

    def test_every_system_keeps_six_over_three(self):
        for system in SYSTEMS:
            row = build_matrix()[system]
            assert row["six_divided_by_three_is_two"] is True, system

    def test_only_shared_arc_returns_one_and_the_borrowed_systems_do_not(self):
        rows = build_matrix()
        assert [s for s in SYSTEMS if rows[s]["zero_divided_by_zero_is_one"]] == ["Q(t)"]

    def test_borrowed_systems_restore_two_times_zero_over_zero_only_to_their_extra_value(self):
        """(2×0)÷0 が 2 に戻るのは Q(t) だけ。借りた四体系は自分の追加値かゼロへ落ちる。"""
        rows = build_matrix()
        assert rows["Q(t)"]["two_times_zero_over_zero"] == "2"
        assert rows["Q0"]["two_times_zero_over_zero"] == "0"
        assert rows["Qa"]["two_times_zero_over_zero"] == "a"
        assert rows["wheel"]["two_times_zero_over_zero"] == "[0,0]"
        assert rows["transreal"]["two_times_zero_over_zero"] == "Φ"

    def test_inverse_laws_hold_for_nonzero_divisors_in_every_system(self):
        for system in SYSTEMS:
            assert inverse_holds_for_nonzero_divisors(system) is True, system


class TestMeadows:
    def test_involutive_inverse_is_total_and_zero_maps_to_zero(self):
        assert InvolutiveMeadow(0).inverse().value == Fraction(0)
        assert InvolutiveMeadow(Fraction(3, 2)).inverse().value == Fraction(2, 3)

    def test_involutive_division_is_multiplication_by_the_inverse(self):
        six = InvolutiveMeadow(6)
        three = InvolutiveMeadow(3)
        assert six.divide(three) == InvolutiveMeadow(2)

    def test_common_meadow_places_zero_inverse_on_the_additional_value(self):
        assert CommonMeadow(0).inverse().is_additional

    def test_additional_value_propagates_through_addition_and_multiplication(self):
        extra = CommonMeadow("<a>")
        assert extra.add(CommonMeadow(1)).is_additional
        assert extra.multiply(CommonMeadow(0)).is_additional
        assert CommonMeadow(0).multiply(CommonMeadow(1)).value == Fraction(0)

    def test_zero_annihilation_breaks_only_at_the_additional_value(self):
        assert zero_annihilation_breaks_at("Q0") == []
        assert zero_annihilation_breaks_at("Qa") == ["a"]


class TestWheels:
    def test_nullity_and_infinity_are_different_elements(self):
        nullity, infinity = Wheel(0, 0), Wheel(1, 0)
        assert nullity != infinity
        assert nullity.is_nullity

    def test_cross_product_shortcut_would_collapse_nullity_to_one(self):
        """`xy'=x'y` に単純化すると 0·1=1·0 で [0,0]=[1,1] になる。実装は潰れない。"""
        nullity, unit = Wheel(0, 0), Wheel(1, 1)
        assert nullity.numerator * unit.denominator == unit.numerator * nullity.denominator
        assert not nullity.equivalent(unit)

    def test_division_is_total_and_separates_zero_over_zero_from_one_over_zero(self):
        assert divide("wheel", of("wheel", 0), of("wheel", 0)) == Wheel(0, 0)
        assert divide("wheel", of("wheel", 1), of("wheel", 0)) == Wheel(1, 0)

    def test_zero_annihilation_breaks_at_both_nullity_and_infinity(self):
        assert zero_annihilation_breaks_at("wheel") == ["⊥", "∞"]
        assert not Wheel(0, 0).zero_annihilates
        assert not Wheel(1, 0).zero_annihilates
        assert Wheel(2, 3).zero_annihilates

    def test_reciprocal_swaps_the_pair_without_forcing_a_value(self):
        assert Wheel(2, 3).reciprocal() == Wheel(3, 2)
        assert multiply("wheel", of("wheel", 6), of("wheel", 3)) == Wheel(18, 1)


class TestSharedArc:
    def test_displayed_zero_enters_as_the_nonzero_variable(self):
        assert SharedArc.of(0) == SharedArc.variable()
        assert SharedArc.of(0) != SharedArc.constant(0)

    def test_true_zero_has_no_inverse(self):
        with pytest.raises(ValueError):
            SharedArc.variable().divide(SharedArc.constant(0))

    def test_symmetric_average_would_be_finite_for_one_over_t_but_is_rejected(self):
        unstable = SharedArc.of(1).divide(SharedArc.of(0))
        assert not unstable.observable
        with pytest.raises(ValueError):
            unstable.observe()

    def test_a_strictly_zero_numerator_observes_as_zero(self):
        """`0/t` は極を持たない。観測拒否と混ぜると区別が落ちる。"""
        zero_over_t = SharedArc.constant(0).divide(SharedArc.variable())
        assert zero_over_t.observable
        assert zero_over_t.observe() == Fraction(0)

    def test_shared_arc_multiplied_and_divided_by_the_same_arc_returns_exact(self):
        two = SharedArc.of(2)
        zero = SharedArc.of(0)
        assert divide("Q(t)", multiply("Q(t)", two, zero), zero) == two

    def test_higher_order_arc_observes_as_zero(self):
        squared = SharedArc.of(0).multiply(SharedArc.of(0))
        assert squared.divide(SharedArc.of(0)).observe() == Fraction(0)

    def test_six_over_three_is_equal_as_an_observation_not_as_a_state(self):
        """状態 `(6+t)/(3+t)` は `2+t` と同じ有理関数ではない。一致は観測側で見る。"""
        six_over_three = divide("Q(t)", of("Q(t)", 6), of("Q(t)", 3))
        assert six_over_three != of("Q(t)", 2)
        assert six_over_three.observe() == Fraction(2)

    def test_zero_over_zero_needs_the_shared_arc_convention(self):
        row = build_matrix()["Q(t)"]
        assert row["zero_divided_by_zero"] == "1"
        assert row["zero_over_zero_one_needs"] == "分子と分母に同じ揺らぎ t を共有させる規約"

    def test_zero_annihilation_holds_as_an_observation_but_not_as_a_state(self):
        """`0·t` は状態では別関数になる。表は観測レイヤーで判定するので空列表。"""
        product = multiply("Q(t)", of("Q(t)", 0), SharedArc.variable())
        assert product != of("Q(t)", 0)
        assert zero_annihilation_breaks_at("Q(t)") == []


class TestTransreal:
    """Anderson/Völker/Adams (SPIE 6499, 2007) の公理をそのまま引く。

    原典の定理番号を各ケースに添えた。`Φ` は nullity（§4 の `Φ = k/0 (k=0)`）で、
    Ginger 実装文書の `𝜱` と同じ元。
    """

    def test_zero_over_zero_is_nullity_through_the_reciprocal(self):
        """[A17] `a÷b=a×b⁻¹`、[A20] `0⁻¹=∞`、[A16] `∞×0=Φ` の三手。"""
        zero = Transreal.of(0)
        assert zero.divide(zero) == Transreal.nullity()
        assert zero.reciprocal() == Transreal.infinity()
        assert Transreal.infinity().multiply(zero) == Transreal.nullity()

    def test_k_over_zero_splits_by_the_sign_of_k(self):
        """§4: `∞ = k/0 (k>0)`、`−∞ = k/0 (k<0)`、`Φ = k/0 (k=0)`。"""
        zero = Transreal.of(0)
        assert Transreal.of(4).divide(zero) == Transreal.infinity()
        assert Transreal.of(-4).divide(zero) == Transreal.negative_infinity()
        assert zero.divide(zero) == Transreal.nullity()

    def test_nullity_is_distinct_from_zero_and_one(self):
        """abstract の distinctness と [T19] `0≠Φ` / [T28] `1≠Φ`。"""
        nullity = Transreal.nullity()
        assert nullity != Transreal.of(0)
        assert nullity != Transreal.of(1)
        assert nullity != Transreal.infinity()
        assert nullity != Transreal.negative_infinity()

    def test_nullity_absorbs_addition_and_multiplication(self):
        """[A4] `Φ+a=Φ`、[A15] `Φ×a=Φ`、[A9] `−Φ=Φ`、[A22] `Φ⁻¹=Φ`。"""
        nullity = Transreal.nullity()
        for value in (Transreal.of(2), Transreal.of(0), Transreal.infinity(),
                      Transreal.negative_infinity(), nullity):
            assert nullity.add(value) == nullity
            assert nullity.multiply(value) == nullity
        assert nullity.negate() == nullity
        assert nullity.reciprocal() == nullity

    def test_six_over_three_holds_without_a_convention(self):
        assert divide("transreal", of("transreal", 6), of("transreal", 3)) == of("transreal", 2)

    def test_inverse_fails_once_the_divisor_is_infinite_or_nullity(self):
        """表の `b≠0` セルは有理数の標本だけ。∞ を入れると `(a÷b)×b` は Φ に潰れる。"""
        for divisor in (Transreal.infinity(), Transreal.negative_infinity(),
                        Transreal.nullity()):
            assert Transreal.of(3).divide(divisor).multiply(divisor) == Transreal.nullity()

    def test_double_reciprocal_fails_only_at_negative_infinity(self):
        """[A19] `(a⁻¹)⁻¹=a : a≠−∞` の除外条件どおり。"""
        for value in (Transreal.of(3), Transreal.of(0), Transreal.infinity(),
                      Transreal.nullity()):
            assert value.reciprocal().reciprocal() == value
        assert Transreal.negative_infinity().reciprocal().reciprocal() == Transreal.infinity()

    def test_a_over_a_is_one_only_off_the_excluded_elements(self):
        """[A18] `a÷a=1 : a≠0,±∞,Φ`。"""
        assert Transreal.of(3).divide(Transreal.of(3)) == Transreal.of(1)
        for value in (Transreal.of(0), Transreal.infinity(),
                      Transreal.negative_infinity(), Transreal.nullity()):
            assert value.divide(value) == Transreal.nullity()

    def test_nullity_is_unordered_and_infinities_are_ordered(self):
        """[A30] quadrachotomy と [T21] `¬(Φ<0)` / [T22] `¬(0<Φ)` / [T37] `−∞<0` / [A25] `∞>0`。"""
        nullity, zero = Transreal.nullity(), Transreal.of(0)
        assert not (nullity < zero)
        assert not (zero < nullity)
        assert Transreal.negative_infinity() < zero
        assert zero < Transreal.infinity()
        assert not nullity.positive()
        assert Transreal.infinity().positive()

    def test_unknown_kind_is_rejected(self):
        with pytest.raises(ValueError, match="未知の transreal 元"):
            Transreal("bottom")


class TestTransrealBaseField:
    """台を Q から拡げたとき表のセルが動くか、どこで台が必要になるか。

    原典 §2.2 は台を実数 `R` にする。ここでは厳密さを保つため **Q(√2)**（可算な
    代数的部分体）で測る。`float` は 0 判定と符号判定を汚すので台に使わない。
    """

    def test_cells_are_identical_over_Q_and_quadratic_field(self):
        """台 Q → Q(√2) で 8 セルすべて不変（√2 系を標本に足しても）。"""
        over_q = transreal_cells(RationalField)
        over_q2 = transreal_cells(QuadraticField,
                                 extra=[Quad(0, 1), Quad(1, 1), Quad(3, -2), Quad(1, -1)])
        assert {k: v for k, v in over_q.items() if k != "field"} == \
            {k: v for k, v in over_q2.items() if k != "field"}
        assert (over_q["field"], over_q2["field"]) == ("Q", "Q(√2)")

    def test_the_committed_table_matches_the_rational_base_cells(self):
        """`transreal_cells` は表と同じ規則で計算している（二重実装の drift 検査）。"""
        cells = transreal_cells(RationalField)
        row = build_matrix()["transreal"]
        for key in ("six_divided_by_three", "zero_divided_by_zero", "one_divided_by_zero",
                    "two_times_zero_over_zero", "inverse_holds_for_nonzero_divisors",
                    "zero_annihilation_breaks_at"):
            assert cells[key] == row[key], key

    def test_inverse_holds_when_the_divisor_is_irrational(self):
        """Q(√2) は体なので √2 を除数にしても厳密に戻る。"""
        root2 = Transreal.of(Quad(0, 1), QuadraticField)
        three = Transreal.of(Quad(3, 0), QuadraticField)
        quotient = three.divide(root2)
        assert quotient == Transreal.of(Quad(0, Fraction(3, 2)), QuadraticField)
        assert quotient.multiply(root2) == three
        assert root2.divide(root2) == Transreal.of(1, QuadraticField)

    def test_sign_axioms_reach_irrational_divisors(self):
        """[A23]/[A24] は `a>0` を引くだけ。無理数の符号判定でも同じ元に着く。"""
        root2 = Transreal.of(Quad(0, 1), QuadraticField)
        one_minus_root2 = Transreal.of(Quad(1, -1), QuadraticField)
        assert Transreal.infinity().multiply(root2) == Transreal.infinity()
        assert Transreal.infinity().multiply(one_minus_root2) == Transreal.negative_infinity()
        assert root2.positive() is True
        assert one_minus_root2.positive() is False

    def test_quadratic_sign_uses_exact_square_comparison(self):
        """`a+b√2>0` を二乗比較で決める境界（√2≈1.414 の近似では測れない向き）。"""
        positive = QuadraticField.positive
        assert positive(Quad(2, -1)) is True  # 2 > √2
        assert positive(Quad(1, -1)) is False  # 1 < √2
        assert positive(Quad(3, -2)) is True  # 9 > 8
        assert positive(Quad(1, -2)) is False
        assert positive(Quad(-1, 1)) is True  # √2 > 1
        assert positive(Quad(0, -1)) is False

    def test_zero_quotients_do_not_depend_on_the_base_at_all(self):
        """台を体でなくすと 6÷3 は閉じないのに、0 に関するセルはそのまま出る。

        `0⁻¹=∞` は台の元ではなく transreal が立てた元なので、Z 台でも壊れない。
        """
        zero = Transreal.of(0, IntegerField)
        assert zero.divide(zero) == Transreal.nullity()
        assert Transreal.of(1, IntegerField).divide(zero) == Transreal.infinity()
        assert Transreal.of(2, IntegerField).multiply(zero).divide(zero) == Transreal.nullity()
        for element in (Transreal.infinity(), Transreal.negative_infinity(),
                        Transreal.nullity()):
            assert zero.multiply(element) == Transreal.nullity()  # [T78]

    def test_the_base_has_to_be_a_field_not_the_reals(self):
        """Z 台では [A17] が 4 式で閉じる。要求されるのは R でなく**体であること**。"""
        pairs = [(6, 3), (1, 2), (0, 0), (2, 0), (1, 0), (0, 2), (-4, 3)]
        assert transreal_closure(RationalField, pairs) == []
        assert transreal_closure(QuadraticField, pairs) == []
        broken = transreal_closure(IntegerField, pairs)
        assert [line.split(":")[0] for line in broken] == ["6÷3", "1÷2", "0÷2", "-4÷3"]

    def test_quad_does_not_match_a_float_approximation(self):
        """√2 を float の近似と一致させない（台の厳密性を保つ）。"""
        assert Quad(0, 1) != Fraction(14142135623731951, 10**16)
        assert Quad(0, 1) == Quad(0, 1)
        assert Quad(3) == Fraction(3)
        with pytest.raises(TypeError):
            division_systems.as_fraction(1.4142135623730951)


class TestSystemRegistry:
    """系を増やす人が、表から黙ってセルを落とさないための検査。"""

    def test_unknown_system_lists_the_usable_names(self):
        with pytest.raises(ValueError, match=r"Q0, mathlib, Qa, wheel, transreal"):
            of("surreal", 1)

    def test_registry_check_catches_a_missing_label_or_note(self, monkeypatch):
        monkeypatch.setattr(division_systems, "SYSTEMS", division_systems.SYSTEMS + ("surreal",))
        monkeypatch.setattr(division_systems, "_SYSTEM_CLASSES",
                            {**division_systems._SYSTEM_CLASSES, "surreal": SharedArc})
        with pytest.raises(AssertionError, match=r"不足 surreal\.label, surreal\.note"):
            division_systems.check_system_registry()

    def test_registry_check_catches_a_class_outside_the_list(self, monkeypatch):
        monkeypatch.setattr(division_systems, "_SYSTEM_CLASSES",
                            {**division_systems._SYSTEM_CLASSES, "surreal": SharedArc})
        with pytest.raises(AssertionError, match="SYSTEMS に無い"):
            division_systems.check_system_registry()

    def test_committed_json_matches_the_live_matrix(self):
        """生成物を手で更新し忘れた drift を捕まえる（表の機械可読版と実測の突合）。"""
        path = (Path(division_systems.__file__).resolve().parent / "results"
                / "division_systems_matrix.json")
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert payload["matrix"] == build_matrix()
        assert payload["labels"] == {s: SYSTEM_LABELS[s] for s in SYSTEMS}

    def test_the_system_labels_are_pinned_beyond_the_committed_json(self):
        """label を壊して JSON まで再生成すると committed↔live 突合は黙る（2026-12-23 実測）。

        表の値には `test_the_committed_table_matches_the_rational_base_cells` という
        ハードコード期待値があるのに、表示名側にはそれが無かった。ここで張る。
        """
        assert SYSTEM_LABELS == EXPECTED_LABELS

    def test_the_mathlib_row_and_the_law_probe_share_one_convention(self):
        """表の `GroupWithZero` と法則検査の `MathlibField` は同じ規約（二重実装の drift 検査）。

        transreal の `test_the_committed_table_matches_the_rational_base_cells` と同じ趣旨。
        台 Q の標本 9 元で全 81 個の商を突き合わせる。0 を除数にした列も含める
        （そこが両実装の着地が揃うべき唯一の地点）。
        """
        for value in MEADOW_SAMPLE:
            for divisor in MEADOW_SAMPLE:
                row = GroupWithZero.of(value).divide(GroupWithZero.of(divisor))
                probe = MathlibField(value).divide(MathlibField(divisor))
                assert row.value == probe.value, (value, divisor)


class TestEquationSolutionSets:
    """割算を `b·x=a` の解集合に書き直した軸。系の規約より前にある判定。"""

    def test_the_two_zero_cases_are_not_the_same_cell(self):
        assert equation_solution_sets() == SOLUTION_SETS
        assert "3÷0:空" in SOLUTION_SETS and "0÷0:全域" in SOLUTION_SETS

    def test_systems_that_place_a_value_on_the_empty_cell_always_lie(self):
        """`3÷0` に値を立てた五系は、その値が方程式を満たさない。

        Q(t) だけが満たすが、返す値は観測できない（商 `(3+t)/t` に 0 を掛けると
        `3+t` に厳密に戻って初めて読める）。値を立てた結果ではない。
        """
        for system in ("Q0", "mathlib", "Qa", "wheel", "transreal"):
            cells = dict(pair.split(":") for pair in
                         returned_value_solves_equation(system))
            assert cells["3÷0"] == "満たさない", system
        arc = dict(pair.split("(商は")[0].split(":") for pair in
                   returned_value_solves_equation("Q(t)"))
        assert arc["3÷0"] == "満たす"

    def test_the_borrowed_systems_miss_the_all_solutions_cell_too(self):
        """`0÷0` は全元が解なので、解でない値を返す系はここで二度嘘をつく。"""
        for system in ("Qa", "wheel", "transreal"):
            cells = dict(pair.split(":") for pair in
                         returned_value_solves_equation(system))
            assert cells["0÷0"] == "満たさない", system
        assert returned_value_solves_equation("Q0").count("0÷0:満たす") == 1

    def test_calculator_words_split_on_the_same_axis(self):
        """実電卓（Windows 電卓 UWP、2026-12-20 実機実測）の 2 種の文言は
        解集合が空か全域かの区別と 4/4 で一致する。値を返すセルは計算結果。"""
        observed_on_device = {
            ("6", "3"): "6÷3 = 2",
            ("0", "3"): "0÷3 = 0",
            ("5", "0"): "0 で割ることはできません",
            ("0", "0"): "結果が定義されていません",
        }
        def kind(a, b):
            if b != "0":
                return "一意"
            return "空" if a != "0" else "全域"
        assert {cell.split(":")[0] for cell in SOLUTION_SETS} == {"6÷3", "0÷3", "3÷0", "0÷0"}
        assert kind("5", "0") == "空" and kind("0", "0") == "全域"
        for (a, b), text in observed_on_device.items():
            if kind(a, b) == "一意":
                assert "できません" not in text, (a, b, text)
            elif kind(a, b) == "空":
                assert "0 で割ることはできません" == text, (a, b, text)
            else:
                assert "結果が定義されていません" == text, (a, b, text)


class TestNonStandardAnalysis:
    """第六の系 `*ℝ`+sh。台が体なので 0 割りが元を作らない代わりに無限小を潰す。"""

    def test_zero_division_makes_no_element(self):
        with pytest.raises(ValueError, match="体なので 0 で割れない"):
            HyperReal.of(0).divide(HyperReal.of(0))
        with pytest.raises(ValueError):
            HyperReal.of(1).divide(HyperReal.of(0))

    def test_epsilon_is_not_zero_yet_divides_itself_to_one(self):
        """`ε÷ε=1` は 0 でない元で割っている。`0÷0=1` の代わりではない。"""
        eps = HyperReal.variable()
        assert not eps.is_zero_element()
        assert eps != HyperReal.of(0)
        assert eps.divide(eps).sh() == Fraction(1)

    def test_standard_part_is_not_injective_on_infinitesimals(self):
        """0 割りを避けた代価：sh の核が無限小全体で、その階層の区別が消える。"""
        probe = sh_standard_part_probe()
        assert probe["epsilon_is_nonzero"] is True
        assert probe["epsilon_differs_from_zero"] is True
        assert probe["sh_epsilon_over_epsilon"] == Fraction(1)
        assert probe["sh_of_multiples"] == ["0", "0", "0"]
        assert probe["infinite_element_has_no_sh"] is True

    def test_zero_annihilation_survives_on_a_field(self):
        """`0·ε=0` と `0·(1/ε)=0`。sh 系は `0·x=0` を保つ（壊れる元は無い）。"""
        assert zero_annihilation_breaks_at("sh") == []
        eps = HyperReal.variable()
        assert HyperReal.of(0).multiply(eps).sh() == Fraction(0)
        assert HyperReal.of(0).multiply(HyperReal.of(1).divide(eps)).sh() == Fraction(0)

    def test_principal_part_is_shared_with_the_symmetric_mean(self):
        """Q(t) の対称平均と sh は**同じ位数比較**。土台を共有している実測。"""
        arc = SharedArc((Fraction(12),), (Fraction(6),))
        hyper = HyperReal((Fraction(12),), (Fraction(6),))
        assert arc.principal_part() == hyper.principal_part() == Fraction(2)
        diverging = SharedArc((Fraction(1),), (Fraction(0), Fraction(1)))
        with pytest.raises(ValueError):
            diverging.principal_part()


class TestClearBoard:
    """第七の系 clear。吸収状態へ送る対照（電卓の C/AC と異なる）。"""

    def test_zero_division_clears_the_board(self):
        cleared = ClearBoard.of(0).divide(ClearBoard.of(0))
        assert cleared.cleared is True
        assert repr(cleared) == "盤面消去"
        assert cleared == ClearBoard(None)

    def test_a_cleared_board_propagates_through_later_operations(self):
        """`+3=` が続かない。ゲートで入力を塞ぐ電卓とは逆に、状態を持たない。"""
        cleared = ClearBoard.of(1).divide(ClearBoard.of(0))
        assert cleared.add(ClearBoard.of(3)).cleared is True
        assert cleared.multiply(ClearBoard.of(3)).cleared is True
        assert cleared.divide(ClearBoard.of(3)).cleared is True

    def test_nonzero_divisors_keep_the_board(self):
        board = ClearBoard.of(6).divide(ClearBoard.of(3))
        assert board == ClearBoard.of(2)
        assert board.value == Fraction(2)
        assert inverse_holds_for_nonzero_divisors("clear") is True

    def test_clear_reports_the_cleared_board_as_not_a_solution(self):
        """盤面消去を値と見なして代入すると「満たさない」。値を立てた側と同じ語になる。"""
        rows = returned_value_solves_equation("clear")
        assert rows[2] == "3÷0:満たさない" and rows[3] == "0÷0:満たさない"


class TestStandardPartSequences:
    @pytest.mark.parametrize("n", (10, 100, 1000, 10 ** 100))
    def test_epsilon_over_two_epsilon_is_exactly_one_half(self, n):
        eps = HyperReal.variable()
        quotient = eps.divide(HyperReal.of(2).multiply(eps))
        assert quotient.evaluate_at(Fraction(1, n)) == Fraction(1, 2)
        assert quotient.sh() == Fraction(1, 2)

    def test_a_nonconstant_quotient_only_reaches_two_at_the_limit(self):
        eps = HyperReal.variable()
        quotient = HyperReal.of(2).add(eps).divide(HyperReal.of(1).add(eps))
        for n in (10, 100, 1000):
            value = quotient.evaluate_at(Fraction(1, n))
            assert value == Fraction(2 * n + 1, n + 1)
            assert value != quotient.sh()
            assert Fraction(2) - value == Fraction(1, n + 1)
        assert quotient.sh() == Fraction(2)

    def test_higher_order_infinitesimals_go_to_zero(self):
        eps = HyperReal.variable()
        quotient = eps.multiply(eps).divide(eps)
        assert quotient != HyperReal.of(0)
        assert quotient.sh() == 0
        for n in (10, 100, 1000):
            assert quotient.evaluate_at(Fraction(1, n)) == Fraction(1, n)

    def test_finite_samples_of_an_infinite_element_do_not_give_it_a_standard_part(self):
        reciprocal = HyperReal.of(1).divide(HyperReal.variable())
        for n in (10, 100, 1000):
            assert reciprocal.evaluate_at(Fraction(1, n)) == n
        with pytest.raises(ValueError):
            reciprocal.sh()

    def test_negative_substitutions_and_nonunit_coefficients_are_exact(self):
        element = HyperReal((Fraction(1), Fraction(-2), Fraction(3)),
                            (Fraction(2), Fraction(1)))
        assert element.evaluate_at(Fraction(-1, 2)) == Fraction(11, 6)
        assert element.sh() == Fraction(1, 2)

    def test_zero_substitution_is_not_epsilon_over_epsilon(self):
        eps = HyperReal.variable()
        quotient = eps.divide(eps)
        assert quotient == HyperReal.of(1)
        with pytest.raises(ValueError, match="代入点で分母が 0"):
            quotient.evaluate_at(0)

    def test_a_sample_at_a_nonzero_pole_is_rejected(self):
        element = HyperReal.of(1).divide(HyperReal.of(-1).add(HyperReal.variable()))
        assert element.sh() == -1
        with pytest.raises(ValueError, match="代入点で分母が 0"):
            element.evaluate_at(1)

    def test_standard_part_preserves_addition_and_multiplication_on_finite_elements(self):
        eps = HyperReal.variable()
        finite = (HyperReal.of(0), eps, HyperReal.of(2).add(eps),
                  HyperReal.of(1).add(eps).divide(HyperReal.of(2).add(eps)))
        for left in finite:
            for right in finite:
                assert left.add(right).sh() == left.sh() + right.sh()
                assert left.multiply(right).sh() == left.sh() * right.sh()

    def test_sequence_probe_reports_exact_samples_and_not_sampled_limits(self):
        probe = sh_sequence_probe()
        assert probe["n"] == [10, 100, 1000]
        assert probe["rows"] == {
            "ε÷ε": {"samples": ["1", "1", "1"], "sh": "1"},
            "ε÷(2ε)": {"samples": ["1/2", "1/2", "1/2"], "sh": "1/2"},
            "ε²÷ε": {"samples": ["1/10", "1/100", "1/1000"], "sh": "0"},
            "(2+ε)÷(1+ε)": {"samples": ["21/11", "201/101", "2001/1001"], "sh": "2"},
            "1÷ε": {"samples": ["10", "100", "1000"], "sh": None},
        }


class TestRepresentativeRestoration:
    """0 の代表元を挿げ替えた `(a·x)÷x` の復元率（表の第 9 セル）。"""

    def test_only_the_two_systems_with_a_representative_restore(self):
        assert [s for s in SYSTEMS if representative_restoration(s)["has_representative"]] == \
            ["Q(t)", "sh"]
        for system in SYSTEMS:
            detail = representative_restoration(system)
            assert detail["rate"] == detail["strict_rate"], system
            assert build_matrix()[system]["representative_restoration"] == \
                f"{detail['representative']} で {detail['rate']} 復元（厳密 {detail['strict_rate']}）", system
            assert detail["has_representative"] == (system in ("Q(t)", "sh")), system

    def test_shared_arc_recovers_the_fluctuated_state_and_sh_the_plain_number(self):
        """どちらも厳密に戻るが**戻る元が違う**。Q(t) は `2+t`、sh は `2` そのもの。"""
        arc = representative_restoration("Q(t)")
        hyper = representative_restoration("sh")
        assert arc["rows"] == [
            "2: 元 (2*t^1 + 1*t^2)/(1*t^1) → 2（厳密一致）",
            "3: 元 (3*t^1 + 1*t^2)/(1*t^1) → 3（厳密一致）",
        ]
        assert hyper["rows"] == [
            "2: 元 (2*t^1)/(1*t^1) → 2（厳密一致）",
            "3: 元 (3*t^1)/(1*t^1) → 3（厳密一致）",
        ]
        assert SharedArc((Fraction(2), Fraction(1)), (Fraction(1),)) != \
            SharedArc((Fraction(2), Fraction(0), Fraction(1)), (Fraction(1),))

    def test_the_borrowed_systems_land_on_their_own_zero_product(self):
        """代表元が無い 6 系は真の 0 を割るので、追加値側に落ちる（復元 0 件）。"""
        landing = {s: representative_restoration(s)["rows"][0] for s in
                   ("Q0", "mathlib", "Qa", "wheel", "transreal", "clear")}
        assert landing == {
            "Q0": "2: 元 0 → 0",
            "mathlib": "2: 元 0 → 0",
            "Qa": "2: 元 a → a",
            "wheel": "2: 元 [0,0] → [0,0]",
            "transreal": "2: 元 Φ → Φ",
            "clear": "2: 元 盤面消去 → 盤面消去",
        }

    def test_a_representative_is_not_the_true_zero(self):
        """挿げ替えは 0 を割ったことにならない。`t` と `ε` は自分の台で 0 と異なる。"""
        assert SharedArc.variable() != SharedArc.constant(0)
        assert HyperReal.variable() != HyperReal.of(0)
        assert representative_restoration("sh")["strict_rate"] == "2/2"


def test_element_types_do_not_compare_across_systems():
    """同じ多項式の比でも Q(t) と `*ℝ` を混ぜない（表のセルが系跨ぎで True にならない）。"""
    assert HyperReal.of(2) != SharedArc.constant(2)
    assert HyperReal((Fraction(12),), (Fraction(6),)) != SharedArc(
        (Fraction(12),), (Fraction(6),))
