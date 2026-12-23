"""実電卓（Windows 電卓 標準モード、2026-12-20 実機実測）の入力ゲートを固定する。

`GateCalculator` は電卓の仕様そのものではなく、**壊れたときの扱いを第四の方式として
書けるか**を見る装置。期待値は実測した表示・式・ボタンの有効無効から取っている。
"""

from fractions import Fraction

import pytest

from calculator_zero_toy import (
    GATE_ALL,
    GATE_EMPTY,
    GateCalculator,
    NOT_IN_BASE,
    OVERFLOW_GATE,
    decimal_exponent,
    gate_text,
    gate_walkthrough,
    solution_kind,
)


def keys(*pressed):
    calc = GateCalculator()
    return calc, calc.press_all(pressed)


def z_keys(*pressed):
    """台を `Z` に削った電卓（一意でも分数が載らない）。"""
    calc = GateCalculator(integer_only=True)
    return calc, calc.press_all(pressed)


class TestSolutionKind:
    def test_zero_division_splits_into_two_different_cases(self):
        assert solution_kind(Fraction(3), Fraction(0)) == "none"
        assert solution_kind(Fraction(0), Fraction(0)) == "all"

    def test_nonzero_divisor_is_unique_even_for_zero_numerator(self):
        assert solution_kind(Fraction(0), Fraction(3)) == "unique"
        assert solution_kind(Fraction(6), Fraction(3)) == "unique"

    def test_the_two_zero_cases_get_two_different_words(self):
        assert gate_text("none") == GATE_EMPTY
        assert gate_text("all") == GATE_ALL
        assert gate_text("unique") is None


class TestGateWords:
    def test_one_over_zero_and_zero_over_zero_are_not_the_same_message(self):
        """実測：`1÷0=` と `4÷0=` は「0 で割ることはできません」、`0÷0=` は別文。"""
        for digit in ("1", "3", "4", "5"):
            _, view = keys(("clear",), ("digit", digit), ("op", "÷"), ("digit", "0"), ("eq",))
            assert view["display"] == GATE_EMPTY, digit
        _, view = keys(("clear",), ("digit", "0"), ("op", "÷"), ("digit", "0"), ("eq",))
        assert view["display"] == GATE_ALL

    def test_the_failed_expression_is_not_recorded_in_history(self):
        _, view = keys(("clear",), ("digit", "5"), ("op", "÷"), ("digit", "0"), ("eq",))
        assert view["history"] == []


class TestGateBlocksInput:
    def test_operators_and_memory_are_disabled_while_gated(self):
        calc, view = keys(("clear",), ("digit", "1"), ("op", "÷"), ("digit", "0"), ("eq",))
        assert view["op_enabled"] is False
        assert not calc.enabled("op") and not calc.enabled("recall") and not calc.enabled("save")
        assert calc.enabled("eq") and calc.enabled("digit") and calc.enabled("clear")

    def test_an_operator_press_during_the_gate_changes_nothing(self):
        _, view = keys(("clear",), ("digit", "1"), ("op", "÷"), ("digit", "0"),
                       ("eq",), ("op", "+"))
        assert view["display"] == GATE_EMPTY
        assert view["op_enabled"] is False

    def test_recall_during_the_gate_is_rejected_but_memory_survives(self):
        """実測で訂正した点：エラー状態から MR は押せない。メモリ自体は壊れない。"""
        calc, view = keys(("clear",), ("digit", "7"), ("save",), ("clear",),
                          ("digit", "5"), ("op", "÷"), ("digit", "0"), ("eq",), ("recall",))
        assert view["display"] == GATE_EMPTY
        assert view["memory"] == "7"
        assert "rejected:recall" in calc.log

    def test_clear_leaves_the_gate_and_brings_the_memory_back(self):
        _, view = keys(("clear",), ("digit", "7"), ("save",), ("clear",),
                       ("digit", "5"), ("op", "÷"), ("digit", "0"), ("eq",),
                       ("clear",), ("recall",))
        assert view["display"] == "7"
        assert view["gate"] is None


class TestGateRelease:
    def test_pressing_equal_again_lands_on_zero(self):
        """実測：`4÷0=` → `=` → 表示 0・演算子復活。`0÷0=` を押し直しても 0。"""
        for digits in (("4",), ("0",)):
            _, view = keys(("clear",), ("digit", digits[0]), ("op", "÷"), ("digit", "0"),
                           ("eq",), ("eq",))
            assert view["display"] == "0", digits
            assert view["op_enabled"] is True

    def test_the_zero_from_a_release_is_a_real_accumulator(self):
        """押し直しの 0 に `+ 6 =` すると 6。値として生きている（Q₀ と同じ着地）。"""
        _, view = keys(("clear",), ("digit", "4"), ("op", "÷"), ("digit", "0"),
                       ("eq",), ("eq",), ("op", "+"), ("digit", "6"), ("eq",))
        assert view["display"] == "6"
        assert view["history"] == ["0 + 6="]

    def test_a_digit_starts_a_new_calculation_and_drops_the_failed_expression(self):
        """実測：エラー表示中に `3` → 表示 3 → `+ 4 =` → 7。"""
        _, view = keys(("clear",), ("digit", "1"), ("op", "÷"), ("digit", "0"), ("eq",),
                       ("digit", "3"), ("op", "+"), ("digit", "4"), ("eq",))
        assert view["display"] == "7"
        assert view["gate"] is None
        assert view["history"] == ["3 + 4="]


class TestOverflowUsesTheSameGate:
    """2 乗の連鎖で表現域を外れたとき（実電卓で 2026-12-20 実測した第三の文言）。

    実測したのは `9` の 2 乗連打で e+255 → e+8191 を経由して**オーバーフロー**になり、
    `MemRecall` / `plusButton` が `disabled`、`=` 押し直しで 0 に着地した点。
    閾値は toy の `MAX_DECIMAL_EXPONENT`（実電卓の境界は e+8191 と e+16382 の間で未特定）。
    """

    def test_repeated_squaring_lands_on_a_third_word(self):
        calc, view = keys(("clear",), ("digit", "9"), ("pow2",), ("pow2",), ("pow2",))
        assert view["display"] == OVERFLOW_GATE
        assert view["op_enabled"] is False
        assert calc.log[-1] == "gate:overflow"

    def test_the_squarings_that_fit_are_recorded_before_the_gate(self):
        _, view = keys(("clear",), ("digit", "9"), ("pow2",), ("pow2",), ("pow2",))
        assert view["history"] == ["9^2=", "81^2="]

    def test_equal_releases_the_overflow_gate_onto_zero(self):
        """実測：オーバーフロー表示で `=` → 表示 0・plus 復活、そこから `5 + 2 =` → 7。"""
        _, view = keys(("clear",), ("digit", "9"), ("pow2",), ("pow2",), ("pow2",), ("eq",))
        assert view["display"] == "0"
        assert view["op_enabled"] is True
        assert view["gate"] is None

    def test_an_operator_is_rejected_while_overflowed(self):
        """溢れの状態はゼロ除算と同じく演算子を受け付けない（同じゲート機構）。"""
        calc, view = keys(("clear",), ("digit", "9"), ("pow2",), ("pow2",), ("pow2",),
                          ("op", "+"))
        assert view["display"] == OVERFLOW_GATE
        assert "rejected:op" in calc.log

    def test_the_calculation_continues_after_an_overflow(self):
        _, view = keys(("clear",), ("digit", "9"), ("pow2",), ("pow2",), ("pow2",),
                       ("eq",), ("op", "+"), ("digit", "2"), ("eq",))
        assert view["display"] == "2"
        assert view["history"] == ["9^2=", "81^2=", "0 + 2="]


class TestDecimalExponent:
    def test_it_reads_the_exponent_without_touching_float(self):
        assert decimal_exponent(81) == 1
        assert decimal_exponent(6561) == 3
        assert decimal_exponent(Fraction(2, 3)) == -1
        assert decimal_exponent(Fraction(1, 10 ** 5)) == -5

    def test_it_survives_exponents_far_above_the_float_range(self):
        assert decimal_exponent(Fraction(10 ** 8191)) == 8191
        assert decimal_exponent(9 ** 2 ** 12) > 308      # float の上限 e+308 を超える
        assert decimal_exponent(9 ** 2 ** 14) > 8191     # 実電卓で溢れた側


class TestBaseIsCheckedByTheSameGate:
    """台に載らない値は溢れと同じゲートに着地する（溢れは実測、`Z` 台は toy の設計）。

    実電卓は台が 10 進厳密有理なので `5÷2=2.5` を返せる。その台を `Z` に削ると
    `3÷2` の解は一意なのに載らない——**「一意 / 空 / 全域」の 3 分類より前に
    「載るか」という軸がある**ことを、同じ `=` 脱出経路で示す。
    """

    def test_a_unique_solution_can_still_fail_to_land_on_the_base(self):
        calc, view = z_keys(("clear",), ("digit", "3"), ("op", "÷"), ("digit", "2"), ("eq",))
        assert view["display"] == NOT_IN_BASE
        assert view["op_enabled"] is False
        assert calc.log[-1] == "gate:not_in_base"

    def test_equal_releases_the_base_gate_onto_zero(self):
        _, view = z_keys(("clear",), ("digit", "3"), ("op", "÷"), ("digit", "2"),
                         ("eq",), ("eq",))
        assert view["display"] == "0"
        assert view["gate"] is None

    def test_a_quotient_that_lands_on_the_base_is_not_gated(self):
        _, view = z_keys(("clear",), ("digit", "4"), ("op", "÷"), ("digit", "2"), ("eq",))
        assert view["display"] == "2"
        assert view["history"] == ["4 ÷ 2="]

    def test_the_solution_set_is_read_before_the_base(self):
        """`Z` 台でも `0÷0` は「載らない」でなく「結果が定義されていません」。"""
        _, view = z_keys(("clear",), ("digit", "0"), ("op", "÷"), ("digit", "0"), ("eq",))
        assert view["display"] == GATE_ALL

    def test_a_long_entry_is_cut_without_saying_anything(self):
        """実測（2026-12-20）：17 桁目を打っても文言もゲートも立たず、表示は 16 桁のまま。"""
        calc = GateCalculator()
        pressed = [("clear",)] + [("digit", "1")] + [("digit", "0")] * 17
        view = calc.press_all(pressed)
        assert view["display"] == "1" + "0" * 15
        assert view["gate"] is None
        assert calc.log[-1] == "digits_cut(16)"


class TestNormalPath:
    def test_clear_entry_keeps_the_expression_and_zeroes_the_input(self):
        """実測：`5 + 123` → 入力のクリア → 式 `5 +`・表示 0。"""
        _, view = keys(("clear",), ("digit", "5"), ("op", "+"), ("digit", "1"),
                       ("digit", "2"), ("digit", "3"), ("ce",))
        assert view["expression"] == "5 +"
        assert view["display"] == "0"

    def test_multi_digit_entry_and_plain_division_survive(self):
        _, view = keys(("clear",), ("digit", "1"), ("digit", "2"), ("digit", "3"), ("eq",))
        assert view["display"] == "123"
        _, view = keys(("clear",), ("digit", "0"), ("op", "÷"), ("digit", "3"), ("eq",))
        assert view["display"] == "0"
        assert view["history"] == ["0 ÷ 3="]

    def test_a_normal_chain_division_reuses_the_running_result(self):
        _, view = keys(("clear",), ("digit", "12"), ("op", "÷"), ("digit", "3"),
                       ("op", "÷"), ("digit", "2"), ("eq",))
        assert view["display"] == "2"

    def test_walkthrough_covers_the_recorded_paths(self):
        walked = gate_walkthrough()
        assert len(walked) == 15
        assert walked["エラー中に数字（新規計算）"]["display"] == "7"
        assert walked["C 経由なら MR が戻る"]["display"] == "7"

    def test_the_divisor_drops_out_of_the_expression_line(self):
        """実測：エラー時の式欄は `5 ÷ 0` ではなく `5 ÷`。"""
        _, view = keys(("clear",), ("digit", "5"), ("op", "÷"), ("digit", "0"), ("eq",))
        assert view["expression"] == "5 ÷"

    @pytest.mark.parametrize("key, expression, expected", (
        ("clear", "0=", "3"),
        ("ce", "5 +", "8"),
    ))
    def test_c_and_ce_clear_different_parts_of_a_pending_calculation(self, key, expression, expected):
        calc, view = keys(("digit", "5"), ("op", "+"), ("digit", "123"), (key,))
        assert view["expression"] == expression
        assert view["display"] == "0"
        view = calc.press_all((("digit", "3"), ("eq",)))
        assert view["display"] == expected
        assert view["gate"] is None

    @pytest.mark.parametrize("key", ("clear", "ce"))
    def test_c_and_ce_preserve_memory_and_completed_history(self, key):
        calc, _ = keys(("digit", "7"), ("save",), ("clear",),
                       ("digit", "2"), ("op", "+"), ("digit", "3"), ("eq",))
        view = calc.press(key)
        assert view["memory"] == "7"
        assert view["history"] == ["2 + 3="]
        assert view["display"] == "0"

    def test_clear_button_recovers_a_numeric_value_unlike_clear_board(self):
        from division_systems import ClearBoard

        lost = ClearBoard.of(1).divide(ClearBoard.of(0))
        assert lost.add(ClearBoard.of(3)).cleared
        _, view = keys(("digit", "1"), ("op", "÷"), ("digit", "0"), ("eq",),
                       ("clear",), ("op", "+"), ("digit", "3"), ("eq",))
        assert view["display"] == "3"
        assert view["gate"] is None

    def test_clear_walkthrough_records_the_scope_difference(self):
        walked = gate_walkthrough()
        assert walked["5 + 123 → C → 3 ="]["display"] == "3"
        assert walked["5 + 123 → CE → 3 ="]["display"] == "8"

    def test_unknown_key_is_rejected(self):
        calc = GateCalculator()
        with pytest.raises(ValueError, match="未知のキー"):
            calc.press("cube")
