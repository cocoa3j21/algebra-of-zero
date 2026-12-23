"""`division_representative` が本当に元を取り戻すかを落ちつける。

probe 側が「全実行系で `(2÷0)×0` は戻らない」と測ったのに対し、**この実装だけ戻る**
ことを対照として固定する。同時に、単独の商が数を返さない（＝無限大を隠していない）
ことも測る。丸めと単位は先に潰す（float は二進の厳密有理数、inf / nan は拒否）。
"""

import json
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from division_representative import (CASES, Unobservable, divide, divide_each, environment,
                                     rational, restoration_rows, restore_each)
from division_runtime_probe import attempt, escape_probe

try:
    import numpy
except ImportError:
    numpy = None

try:
    import pandas
except ImportError:
    pandas = None


class TestRestoration:
    """要求 (ii) `b·(a÷b)=a` が、代表元を載せると実装で回復する。"""

    def test_the_roundtrip_pulls_the_original_number_back(self):
        assert divide(2, 0).times(0).number() == Fraction(2)

    def test_every_measured_case_lands_on_the_original(self):
        rows = restoration_rows()
        assert len(rows) == len(CASES)
        assert [row["restores"] for row in rows] == ["戻る"] * len(CASES)

    def test_the_bare_quotient_refuses_to_be_a_number(self):
        """`2÷0` は数を返さない。無限大を立てていないので `inf` でも無い。"""
        with pytest.raises(Unobservable):
            divide(2, 0).number()
        assert str(divide(2, 0)) == "(2 + 1*t^1)/(1*t^1)"

    def test_ordinary_division_still_returns_the_quotient(self):
        assert divide(6, 3).number() == Fraction(2)
        assert divide(2, 5).number() == Fraction(2, 5)

    def test_zero_over_zero_lands_on_the_regime_value(self):
        """Q(t) は 0 を `t` に挿げ替えるので `0÷0 = 1`。規約の帰結であって商ではない。"""
        assert divide(0, 0).number() == Fraction(1)

    def test_floats_convert_to_numbers_when_multiplied_out(self):
        assert float(divide(2, 0).times(0)) == 2.0


class TestRationalisation:
    """実言語の値を載せるときの丸めと拒否の境界。"""

    def test_float_becomes_its_exact_binary_value(self):
        assert rational(0.1) == Fraction(3602879701896397, 36028797018963968)
        assert rational(Decimal("0.1")) == Fraction(1, 10)

    def test_the_roundtrip_keeps_the_rational_without_spreading(self):
        assert divide(0.1, 0).times(0).number() == rational(0.1)
        assert divide(Decimal("0.1"), 0).times(0).number() == Fraction(1, 10)

    def test_infinity_and_nan_cannot_be_loaded(self):
        for value in (float("inf"), float("-inf"), float("nan")):
            with pytest.raises(TypeError):
                rational(value)

    def test_non_numbers_are_rejected(self):
        for value in ("2", None, [2]):
            with pytest.raises(TypeError):
                divide(value, 0)


class TestAgainstProbe:
    """probe が測った「戻らない」との差分を 1 箇所で固定する。"""

    def test_escape_devices_never_return_the_original_number(self):
        """脱出経路は埋め値（0 や NULL）であって復元ではない、という probe 側の主張。"""
        for row in escape_probe():
            assert not row["lands"].startswith("2"), row["device"]

    def test_the_same_expression_fails_in_plain_numpy(self):
        if numpy is None:
            pytest.skip("numpy が無い環境では測らない")
        nums = numpy.array([2.0, 3.0, 4.0])
        dens = numpy.array([0.0, 1.0, 0.0])
        assert "nan" in attempt(lambda: nums / dens * dens)["detail"]

    def test_the_representative_layer_restores_what_numpy_drops(self):
        if numpy is None:
            pytest.skip("numpy が無い環境では測らない")
        nums = numpy.array([2.0, 3.0, 4.0])
        dens = numpy.array([0.0, 1.0, 0.0])
        assert restore_each(nums, dens) == [("観測不能", "2"), ("3", "3"), ("観測不能", "4")]

    def test_numpy_scalars_load_without_type_errors(self):
        if numpy is None:
            pytest.skip("numpy が無い環境では測らない")
        assert divide(numpy.float64(2.0), numpy.int64(0)).times(0).number() == Fraction(2)


@pytest.mark.skipif(pandas is None, reason="pandas が無い環境では測らない")
class TestSeries:
    def test_series_keep_their_index_and_hold_the_quotients(self):
        nums = pandas.Series([2.0, 3.0], index=["a", "b"])
        dens = pandas.Series([0.0, 1.0], index=["a", "b"])
        got = divide_each(nums, dens)
        assert list(got.index) == ["a", "b"]
        assert got.dtype == object
        assert [cell.times(b).number() for cell, b in zip(got, dens)] == [Fraction(2), Fraction(3)]

    def test_a_plain_pandas_division_still_lands_on_inf(self):
        nums = pandas.Series([2.0, 3.0])
        dens = pandas.Series([0.0, 1.0])
        assert (nums / dens).tolist() == [float("inf"), 3.0]


class TestArtifacts:
    def test_environment_names_the_versions_used(self):
        assert set(environment()) == {"python", "numpy", "pandas"}
        assert all(str(value) for value in environment().values())

    def test_committed_json_matches_the_live_rows(self):
        """probe と同じ規律。環境番号節を除いて実測と突合する。"""
        path = (Path(__file__).resolve().parent.parent / "results"
                / "representative_division.json")
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert payload["restoration"] == restoration_rows()
