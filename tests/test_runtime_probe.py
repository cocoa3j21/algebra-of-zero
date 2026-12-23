"""`division_runtime_probe` の実測を落ちつけるテスト。

バージョンで挙動が変わる前提なので、**今の環境で何が観測されたか**を固定する。
NumPy / pandas / node が無い環境では該当テストをスキップして、例外系だけ検証する。
"""

import json
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from division_runtime_probe import (absorption_probe, attempt, const_gate_probe,
                                    divide_by_zero_probe, environment, escape_probe,
                                    external_cell, external_data, node_data, verdict)

try:
    import numpy
except ImportError:
    numpy = None

try:
    import pandas
except ImportError:
    pandas = None


def rows():
    return {row["runtime"]: row for row in divide_by_zero_probe()}


def cell(call):
    return attempt(call)


class TestGates:
    """値を立てる前に塞ぐ系。実電卓の第四方式と同じ型に入る。"""

    @pytest.mark.parametrize("call", [lambda: 1 / 0, lambda: 1.0 / 0.0,
                                      lambda: complex(1, 0) / complex(0, 0),
                                      lambda: Fraction(1) / Fraction(0)])
    def test_cpython_raises_rather_than_returning_ieee_inf(self, call):
        got = cell(call)
        assert got["status"] == "例外"
        assert got["category"] == "gate"

    def test_cpython_float_is_not_plain_ieee_754(self):
        """IEEE 754 は 1÷0 を inf で黙るが、CPython は選ぶ方を変えている。"""
        assert cell(lambda: 1.0 / 0.0)["detail"].startswith("ZeroDivisionError")
        assert cell(lambda: float("inf") * 0)["shown"] == "nan"

    def test_decimal_splits_the_two_zero_cases_into_two_fruits(self):
        """`DivisionByZero` と `DivisionUndefined` の 2 分類＝実電卓の 2 文言と同じ区別。"""
        one = cell(lambda: Decimal(1) / Decimal(0))
        zero = cell(lambda: Decimal(0) / Decimal(0))
        assert (one["category"], zero["category"]) == ("gate", "gate")
        assert "DivisionByZero" in one["detail"]
        assert "DivisionUndefined" in zero["detail"]
        assert verdict(one, zero) == "ゲート同じ・文言別"
        assert rows()["decimal.Decimal"]["matches"] == "第四方式（実電卓と同じ型）・2 文言"


class TestSilentValues:
    """黙って特殊元を立てる系。`a÷0` と `0÷0` で型が違うのが主眼。"""

    @pytest.mark.skipif(numpy is None, reason="numpy が無い環境では測らない")
    def test_numpy_float_division_returns_two_different_kinds(self):
        row = rows()["numpy float64 ( / )"]
        assert row["one_over_zero"] == "inf（RuntimeWarning）"
        assert row["zero_over_zero"] == "nan（RuntimeWarning）"
        assert row["verdict"] == "別の型"
        assert row["matches"] == "transreal + clear（式ごとに型が違う）"

    @pytest.mark.skipif(numpy is None, reason="numpy が無い環境では測らない")
    def test_numpy_integer_floor_division_lands_on_the_meadow_shape(self):
        """`1//0` も `0//0` も 0。警告は出るが値は返るので、Q₀ の出力形と同じ並びになる。

        床除算の 0 は商の代替（埋め値）なので、meadow を実装している主張には使えない。
        """
        row = rows()["numpy int64 ( // )"]
        assert row["one_over_zero"] == row["zero_over_zero"] == "0（RuntimeWarning）"
        assert row["verdict"] == "同じ型"
        assert row["matches"] == "Q₀（involutive meadow）の出力形"

    @pytest.mark.skipif(pandas is None, reason="pandas が無い環境では測らない")
    def test_pandas_silences_the_warning_numpy_emits(self):
        row = rows()["pandas Series ( / )"]
        assert row["one_over_zero"] == "inf" and row["zero_over_zero"] == "nan"
        assert "Warning" not in row["one_over_zero"]

    def test_sqlite_answers_with_null_and_no_complaint(self):
        row = rows()["SQLite 3"]
        assert row["one_over_zero"] == row["zero_over_zero"] == "NULL"
        assert row["matches"] == "clear（NULL＝型を知らない吸収状態）"

    @pytest.mark.skipif(node_data() is None, reason="node が無い環境では測らない")
    def test_javascript_numbers_are_silent_but_bigint_raises(self):
        row = rows()["JavaScript (node)"]
        assert row["one_over_zero"].startswith("Infinity")
        assert "RangeError" in row["one_over_zero"]
        assert row["zero_over_zero"] == "NaN"


class TestAbsorption:
    """特殊元が後続を呑むか、自分と等しいか。"""

    def test_nan_absorbs_and_refuses_self_equality(self):
        got = {row["element"]: row for row in absorption_probe()}["float nan"]
        assert (got["plus_one"], got["times_zero"], got["self_equal"]) == ("nan", "nan", "False")

    def test_infinity_absorbs_addition_but_zero_pulls_it_down(self):
        got = {row["element"]: row for row in absorption_probe()}["float inf"]
        assert got["plus_one"] == "inf"
        assert got["times_zero"] == "nan"
        assert got["self_equal"] == "True"

    def test_sql_null_breaks_the_comparison_axis_too(self):
        """`NULL = NULL` が真にならない。clear の吸収状態より一段強く、等値まで失う。"""
        got = {row["element"]: row for row in absorption_probe()}["NULL (sqlite)"]
        assert (got["plus_one"], got["times_zero"], got["self_equal"]) == ("NULL", "NULL", "NULL")

    @pytest.mark.skipif(numpy is None, reason="numpy が無い環境では測らない")
    def test_the_meadow_shaped_zero_does_not_absorb(self):
        """`1//0` が返した 0 は普通の 0 なので、+1 で 1 に戻り自分と等しい。"""
        got = {row["element"]: row for row in absorption_probe()}["numpy int64 ( // ) の 0"]
        assert (got["plus_one"], got["times_zero"], got["self_equal"]) == ("1", "0", "True")

    @pytest.mark.skipif(node_data() is None, reason="node が無い環境では測らない")
    def test_javascript_nan_matches_the_python_nan_shape(self):
        got = {row["element"]: row for row in absorption_probe()}["NaN (javascript)"]
        assert (got["plus_one"], got["times_zero"], got["self_equal"]) == ("NaN", "NaN", "false")


class TestRestoration:
    """要求 (ii) `b·(a÷b)=a` が実装で回復するか。代表元が載っていないので全滅する。"""

    def test_no_runtime_pulls_the_original_number_back(self):
        for row in divide_by_zero_probe():
            restores = row["restores"]
            assert restores is None or "戻らない" in restores or "届かない" in restores, row["runtime"]

    def test_the_exception_runtimes_do_not_even_reach_the_check(self):
        for name in ("CPython int", "CPython float", "complex", "fractions.Fraction",
                     "decimal.Decimal"):
            assert rows()[name]["restores"] is None


class TestEscape:
    """割らなかったことにする脱出経路が、どの値に埋まるか。"""

    def test_seven_devices_choose_zero_as_the_filler(self):
        got = [row for row in escape_probe() if row["zero_chosen"]]
        assert len(got) == 7
        assert {row["language"] for row in got} == {"Python", "NumPy", "SQLite", "C",
                                                    "PostgreSQL", "MySQL"}
        assert "IFNULL(1/NULLIF(0,0), 0)" in {row["device"] for row in got}

    def test_the_meadow_shape_is_a_sql_idiom(self):
        """`IFNULL(a/NULLIF(b,0), 0)` は慣用句で、着地は 0＝Q₀ の埋め値と同じ形。"""
        row = {r["device"]: r for r in escape_probe()}["IFNULL(1/NULLIF(0,0), 0)"]
        assert row["lands"] == "0"
        assert row["zero_chosen"] is True

    def test_no_escape_device_returns_the_original_number(self):
        for row in escape_probe():
            assert not row["lands"].startswith("2"), row["device"]

    def test_null_and_nan_escapes_do_not_pick_zero(self):
        got = {row["device"]: row["lands"] for row in escape_probe()}
        assert got["1/NULLIF(0,0)（慣用句）"] == "NULL"
        assert got["np.errstate + np.where で nan"] == "nan"


class TestExternalRuntimes:
    """Java / .NET / PHP。実行系が無い環境（CI の JDK 無しも含む）ではスキップする。"""

    def _skip(self, kind):
        if external_data(kind)["data"] is None:
            pytest.skip(f"{kind} が無い環境では測らない")

    def test_java_bigdecimal_splits_the_two_zero_cases_like_python_decimal(self):
        """`Division by zero` / `Division undefined` の 2 分類＝CPython の Decimal と同じ割れ方。"""
        self._skip("java")
        row = rows()["Java BigDecimal"]
        assert "Division by zero" in row["one_over_zero"]
        assert "Division undefined" in row["zero_over_zero"]
        assert row["verdict"] == "ゲート同じ・文言別"
        assert row["matches"] == "第四方式（実電卓と同じ型）・2 文言"

    def test_java_integer_raises_but_double_stays_ieee(self):
        self._skip("java")
        assert rows()["Java int ( / )"]["matches"].startswith("第四方式")
        got = rows()["Java double ( / )"]
        assert (got["one_over_zero"], got["zero_over_zero"]) == ("Infinity", "NaN")
        assert got["verdict"] == "別の型"

    def test_dotnet_uses_one_gate_message_for_int_and_decimal(self):
        """Java の BigDecimal と違い、.NET は int と decimal で同じ文言を返す。"""
        self._skip("dotnet")
        for name in (".NET int ( / )", ".NET decimal ( / )"):
            row = rows()[name]
            assert row["verdict"] == "ゲート 1 種", name
            assert row["matches"] == "第四方式（実電卓と同じ型）", name
        assert rows()[".NET int ( / )"]["one_over_zero"] == rows()[".NET decimal ( / )"]["one_over_zero"]

    def test_php_operator_gates_even_for_float_and_only_fdiv_returns_values(self):
        """`/` は int でも float でも門。IEEE の無限大が必要なら `fdiv` を呼ぶ設計になっている。"""
        self._skip("php")
        for name in ("PHP int ( / )", "PHP float ( / )"):
            assert rows()[name]["matches"].startswith("第四方式"), name
        got = rows()["PHP fdiv()"]
        assert (got["one_over_zero"], got["zero_over_zero"]) == ("INF", "NAN")
        assert got["matches"] == "transreal + clear（式ごとに型が違う）"

    def test_no_external_runtime_pulls_the_original_number_back(self):
        for kind in ("java", "dotnet", "php"):
            self._skip(kind)
        for name in ("Java double ( / )", ".NET double ( / )"):
            assert "戻らない" in rows()[name]["restores"], name

    def test_external_infinity_absorbs_addition_and_refuses_times_zero(self):
        got = {row["element"]: row for row in absorption_probe()}
        for name, plus in (("Infinity (java double)", "Infinity"),
                           ("Infinity (.NET double)", "Infinity"),
                           ("INF (php fdiv)", "INF"),
                           ("inf (C double)", "inf")):
            if name not in got:
                continue
            assert got[name]["plus_one"] == plus, name
            assert "NAN" in got[name]["times_zero"].upper(), name
            assert got[name]["self_equal"] == "true", name

    def test_fdiv_is_an_official_escape_that_does_not_choose_zero(self):
        self._skip("php")
        got = {row["device"]: row for row in escape_probe()}
        row = got["fdiv(1,0)（言語が公式に用意した回り道）"]
        assert row["lands"] == "INF"
        assert row["zero_chosen"] is False


class TestCRuntimes:
    """C / C++（GCC 系）。同じ型の中で `a÷0` と `0÷0` が別の壊れ方をするのが主眼。"""

    def _skip(self, kind):
        if external_data(kind)["data"] is None:
            pytest.skip(f"{kind} が無い環境では測らない")

    def test_c_int_divide_by_zero_traps_but_zero_over_zero_returns_zero(self):
        self._skip("c")
        row = rows()["C int ( / ) -O0"]
        assert "STATUS_INTEGER_DIVIDE_BY_ZERO" in row["one_over_zero"]
        assert row["zero_over_zero"] == "0"
        assert row["verdict"] == "別の型"

    def test_optimised_c_lands_both_cases_on_the_meadow_shape(self):
        """-O2 は 1÷0 を 0 に畳む。保証が無いから着地できる値で、meadow の実装ではない。"""
        self._skip("c_o2")
        row = rows()["C int ( / ) -O2"]
        assert row["one_over_zero"] == row["zero_over_zero"] == "0"
        assert row["matches"] == "Q₀（involutive meadow）の出力形"

    def test_cpp_agrees_with_c_on_every_measured_division_cell(self):
        self._skip("c")
        self._skip("cpp")
        got = rows()
        for c_name, cpp_name in (("C int ( / ) -O0", "C++ int ( / ) -O0"),
                                 ("C double ( / )", "C++ double ( / )")):
            for key in ("one_over_zero", "zero_over_zero", "matches"):
                assert got[c_name][key] == got[cpp_name][key], (cpp_name, key)

    def test_overflowed_division_faults_with_a_different_code(self):
        """`INT_MIN ÷ −1` は 0 除算ではなく桁溢れで止まる（同じ割り算命令でも別のゲート）。"""
        self._skip("c")
        got = external_cell("c", "int INT_MIN/-1")
        assert got["status"] == "例外"
        assert "STATUS_INTEGER_OVERFLOW" in got["detail"]

    def test_c_double_is_ieee_and_does_not_restore(self):
        self._skip("c")
        got = rows()["C double ( / )"]
        assert (got["one_over_zero"], got["zero_over_zero"]) == ("inf", "nan")
        assert "戻らない" in got["restores"]

    def test_c_has_no_gate_so_the_guard_is_written_by_hand(self):
        self._skip("c")
        row = {r["device"]: r for r in escape_probe()}["b ? a/b : 0（自分で分岐を書く）"]
        assert row["lands"] == "0"
        assert row["zero_chosen"] is True

    def test_const_expression_is_the_c_form_that_stops_the_build(self):
        got = {row["language"]: row for row in const_gate_probe()}
        row = got.get("C++ constexpr")
        if row is None or row["accepted"] == "未実施":
            pytest.skip("g++ が無い環境では測らない")
        assert row["accepted"] == "通らない"
        assert "is not a constant expression" in row["note"]

    def test_compiler_notes_do_not_carry_the_temp_directory(self):
        for row in const_gate_probe():
            assert "AppData" not in row["note"], row["language"]


class TestDatabaseRuntimes:
    """PostgreSQL / MySQL。サーバーを立ててクエリで測る（ポータブル版が無ければスキップ）。"""

    def _skip(self, kind):
        if external_data(kind)["data"] is None:
            pytest.skip(f"{kind} が無い環境では測らない")

    def test_postgres_gates_every_numeric_type_with_one_message(self):
        """int も float8 も 0 除算は例外で塞ぐ。文言は 1 種で割れない。"""
        self._skip("postgres")
        for name in ("PostgreSQL int ( / )", "PostgreSQL float8 ( / )"):
            row = rows()[name]
            assert row["one_over_zero"] == row["zero_over_zero"] == "ERROR: division by zero", name
            assert row["verdict"] == "ゲート 1 種", name
            assert row["matches"] == "第四方式（実電卓と同じ型）", name

    def test_postgres_has_infinity_and_nan_as_literals_only(self):
        """0 除算では値を作れない。リテラルで立てた Infinity は吸収し、NaN は自分と等しい。"""
        self._skip("postgres")
        row = {r["element"]: r for r in absorption_probe()}["Infinity (PostgreSQL float8)"]
        assert (row["plus_one"], row["times_zero"], row["self_equal"]) == ("Infinity", "NaN", "t")

    def test_mysql_returns_null_with_a_warning_so_both_cases_share_one_type(self):
        self._skip("mysql")
        for name in ("MySQL ( / )", "MySQL DIV"):
            row = rows()[name]
            assert row["one_over_zero"].startswith("NULL"), name
            assert "Warning (Code 1365): Division by 0" in row["one_over_zero"], name
            assert row["verdict"] == "同じ型", name
            assert row["matches"] == "clear（NULL＝型を知らない吸収状態）", name

    def test_mysql_escape_picks_zero_with_decimal_scale(self):
        self._skip("mysql")
        row = {r["device"]: r for r in escape_probe()}["IFNULL(1/NULLIF(0,0), 0)（MySQL）"]
        assert row["lands"] == "0.0000"
        assert row["zero_chosen"] is True

    def test_database_guards_choose_zero(self):
        if external_data("postgres")["data"] is not None:
            assert external_cell("postgres", "guard")["value"] == "0"
        else:
            pytest.skip("postgres が無い環境では測らない")
        if external_data("mysql")["data"] is not None:
            assert external_cell("mysql", "guard")["value"] == "0.0000"


class TestConstGate:
    """定数 `1/0` を書いたとき門が立つ位置。止めるのは .NET と C++ の定数式だけ。"""

    def test_the_plain_statement_forms_compile_and_only_dotnet_rejects(self):
        got = {row["language"]: row["accepted"] for row in const_gate_probe()}
        if got.get(".NET") == "未実施":
            pytest.skip("csc.exe が無い環境では測らない")
        assert got[".NET"] == "通らない"
        for name in ("Python", "JavaScript", "Java", "PHP", "C", "C++ 通常文"):
            assert got[name] == "通る", name

    def test_dotnet_error_code_is_recorded_without_the_temp_path(self):
        got = {row["language"]: row["note"] for row in const_gate_probe()}
        assert "error CS0020" in got[".NET"]
        assert "Users" not in got[".NET"]

    def test_dotnet_constant_float_division_compiles_and_prints_infinity(self):
        row = {r["language"]: r for r in const_gate_probe()}.get(".NET float")
        if row is None or row["accepted"] == "未実施":
            pytest.skip("csc.exe が無い環境では測らない")
        assert row["accepted"] == "通る"
        assert "∞" in row["note"]


class TestArtifacts:
    def test_environment_records_every_version_used(self):
        got = environment()
        assert set(got) == {"python", "numpy", "pandas", "sqlite", "node",
                            "java", "dotnet", "php", "c", "cpp", "postgres", "mysql"}
        assert all(str(value) for value in got.values())

    def test_committed_json_matches_the_live_probe(self):
        """環境番号節を除いて突合する（バージョンは実行毎に変わってよい）。"""
        path = (Path(__file__).resolve().parent.parent / "results"
                / "runtime_division_probe.json")
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert payload["divide_by_zero"] == divide_by_zero_probe()
        assert payload["absorption"] == absorption_probe()
        assert payload["escape"] == escape_probe()
        assert payload["const_gate"] == const_gate_probe()
        assert payload["patterns"]["zero"].startswith("0 を返す")
