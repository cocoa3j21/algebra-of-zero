"""台を体から落としたときの 3 条件の分離を固定する（2026-12-20 全列挙実測）。

`ring_probe.py` は標準ライブラリだけの総当たりなので、この期待値は**証明ではなく
列挙された台に対する実測**。「0 でない」「取消可能」「単元」の 3 条件が
どの台で一致しどの台で割れるかをセルとして留める。

`Z` は `-4..4` で切った部分集合で、閉ではない。`Z` のセルは範囲内列挙の結論であり、
「`Z` に零因子が無い」自体は整数の積分性から来る（このテストはそれを再現しない）。
"""


import pytest

from ring_probe import (
    PROBE_RINGS,
    duals,
    failure_kinds,
    integers,
    is_cancellative,
    is_unit,
    modulo,
    separations,
    show,
    solutions,
)

NAMES = [ring.name for ring in PROBE_RINGS]


def test_probe_rings_cover_both_sides_of_the_field_axiom():
    """体と非体、有限閉環と閉でない `Z` の両方を含む。"""
    assert NAMES == ["Z", "Z/5", "Z/4", "Z/6", "Z/8",
                     "Z/3[ε]/(ε²)", "Z/4[ε]/(ε²)"]
    assert [ring.closed for ring in PROBE_RINGS] == [False, True, True, True,
                                                       True, True, True]


class TestThreeConditions:
    """「0 でない / 取消可能 / 単元」は 3 別々の条件で、一致する台だけ特別。"""

    def test_zero_is_never_cancellative_on_any_ring(self):
        """0 を除外するのは論理の必然。試した全台で 0 は取消不可能側に落ちる。"""
        for ring in PROBE_RINGS:
            assert separations(ring)["zero_is_cancellative"] is False
            assert solutions(ring, ring.zero, ring.zero) == list(ring.elements)

    def test_field_keeps_nonzero_and_cancellative_together(self):
        """`Z/5`（体）は 3 条件がすべて一致する。"""
        s = separations(modulo(5))
        assert s["counts"] == (5, 4, 4, 4)
        assert s["nonzero_eq_cancellative"] is True
        assert s["cancellative_eq_unit"] is True
        assert s["zero_factors"] == []

    def test_composite_rings_split_nonzero_from_cancellative(self):
        """合成数 `Z/n` では 0 でないのに割れない元（零因子）が残る。"""
        assert separations(modulo(4))["zero_factors"] == [2]
        assert separations(modulo(6))["zero_factors"] == [2, 3, 4]
        assert separations(modulo(8))["zero_factors"] == [2, 4, 6]

    @pytest.mark.parametrize("n,units", [(4, 2), (6, 2), (8, 4)])
    def test_on_finite_rings_cancellative_and_unit_coincide(self, n, units):
        """有限環では取消可能 ⟺ 単元。`Z` だけがこの同値性を壊す。"""
        s = separations(modulo(n))
        assert s["cancellative_eq_unit"] is True
        assert s["counts"][3] == units

    def test_integers_have_no_zero_factors_but_almost_no_units(self):
        """`Z` は「0 でない ⟺ 取消可能」が成り立つのに、単元は ±1 の 2 個だけ。

        ユーザーの「0 以外のすべての数で割ってよい」は**この軸では正しい**。
        壊れるのは「割った結果が台に載る」の方。
        """
        s = separations(integers(4))
        assert s["nonzero_eq_cancellative"] is True
        assert s["zero_factors"] == []
        assert s["cancellative_eq_unit"] is False
        assert sorted(s["not_units"]) == [-4, -3, -2, 2, 3, 4]
        assert [b for b in integers(4).elements if is_unit(integers(4), b)] == [-1, 1]


class TestDualNumbers:
    """`ε²=0` の双数環。0 でない元が明示的に零因子になる最小の台。"""

    def test_epsilon_is_a_nonzero_zero_factor(self):
        ring = duals(mod=3)
        eps = (0, 1)
        assert eps != ring.zero
        assert ring.multiply(eps, eps) == ring.zero
        assert is_cancellative(ring, eps) is False
        assert is_unit(ring, eps) is False

    def test_epsilon_and_multiples_of_the_modulus_are_the_zero_factors(self):
        s = separations(duals(mod=4))
        assert s["counts"] == (16, 15, 8, 8)
        assert s["zero_factors"] == [(0, 1), (0, 2), (0, 3),
                                     (2, 0), (2, 1), (2, 2), (2, 3)]
        assert s["cancellative_eq_unit"] is True


class TestFailureKindsAreExclusive:
    """`b≠0` の割算の壊れ方は 3 種に排他に分かれ、総組数と一致する。"""

    @pytest.mark.parametrize("ring", PROBE_RINGS, ids=NAMES)
    def test_three_kinds_partition_the_nonzero_divisors(self, ring):
        k = failure_kinds(ring)
        broken = len(ring.elements) * (len(ring.elements) - 1)
        assert len(k["unique"]) + len(k["no_solution"]) + len(k["many_solutions"]) == broken
        assert k["zero_column"] == len(ring.elements)

    def test_field_breaks_nowhere_except_at_zero(self):
        k = failure_kinds(modulo(5))
        assert k["no_solution"] == []
        assert k["many_solutions"] == []

    def test_integers_only_lack_elements_never_split(self):
        """`Z` は解が複数になる組が 1 つも無く、壊れる組は全部「載らない」側。"""
        k = failure_kinds(integers(4))
        assert k["many_solutions"] == []
        assert len(k["no_solution"]) == 32
        assert k["no_solution_by_zero_factor"] == 0

    def test_composite_ring_failures_all_come_from_zero_factors(self):
        """`Z/6` は閉なので「載らない」は起きず、壊れる組は全部零因子起因。"""
        k = failure_kinds(modulo(6))
        assert len(k["no_solution"]) + len(k["many_solutions"]) == 18
        assert k["no_solution_by_zero_factor"] + k["many_by_zero_factor"] == 18
        assert (2, 2) in [(a, b) for a, b, _ in k["many_solutions"]]

    @pytest.mark.parametrize("ring", PROBE_RINGS, ids=NAMES)
    def test_solution_count_decides_the_divisor_not_the_other_way_round(self, ring):
        """一意解なら除数は取消可能、複数解なら零因子（可換環なら解の個数が先）。

        `b·x=b·y` は `b·(x−y)=0` なので、b が取消可能なら解は高々 1 個。
        逆に零因子なら解は 0 個か 2 個以上。よって `unique` に零因子は入らない。
        """
        k = failure_kinds(ring)
        assert all(is_cancellative(ring, b) for _, b in k["unique"])
        assert all(not is_cancellative(ring, b) for _, b, _ in k["many_solutions"])


class TestConcreteCounterexamples:
    """README の表に載せる 1 例 each をセルとして固定する。"""

    def test_dividing_by_two_in_z6_splits_the_answer(self):
        ring = modulo(6)
        assert solutions(ring, 2, 2) == [1, 4]
        assert solutions(ring, 3, 3) == [1, 3, 5]

    def test_dividing_by_two_in_z_has_no_answer_on_the_ring(self):
        ring = integers(4)
        assert solutions(ring, 1, 2) == []
        assert solutions(ring, 4, 2) == [2]
        assert solutions(ring, -4, 2) == [-2]

    def test_dividing_by_a_unit_always_returns(self):
        ring = integers(4)
        assert solutions(ring, 3, -1) == [-3]
        assert solutions(ring, 6, 2) == [3]


class TestShow:
    def test_tuple_elements_render_as_dual_numbers(self):
        ring = duals(mod=3)
        assert show((0, 1)) == "0+1ε"
        assert show((2, 0)) == "2+0ε"
        assert show(-3) == "-3"
