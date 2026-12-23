"""実言語の 0 除算を、比較表側の「壊れ方の型」へ写す対照。

`division_systems.py` が借り物の代数体系で測ったセルを、そのものを実装している
ランタイムで測る。物理や数学の新規結果ではなく、**既存の実装がどの型に落ちるかの実測**。

測るのは 3 軸だけ。
1. 値を立てるか、例外で塞ぐか、黙って無を返すか（第四方式との対応）
2. `a÷0` と `0÷0` に**同じ型が載っているか**（系を跨いで混ぜる主因）
3. 出てきた特殊元が後続を吸収するか、自分と等しいか（clear / 比較の壊れ方）

`inf` は transreal の `±∞`、`nan` は clear の吸収状態、例外は実電卓の入力ゲート、
`NULL` は型を持たない吸収状態として読む。対応は注釈であって、各言語の仕様書の代わりではない。
また「同じ出力形になる」は「その系を実装している」を意味しない。**結果の並びの一致**だけを見ている。
"""

import argparse
import json
import sqlite3
import subprocess
import sys
import warnings
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

# 比較表側の語へ写すための対応表（このモジュールが測するのは実装の挙動だけ）。
PATTERNS = {
    "gate": "例外で塞ぐ＝実電卓の入力ゲートと同じ型（第四方式）",
    "zero": "0 を返す＝Q₀（involutive meadow）の出力形",
    "infinity": "無限大を立てる＝transreal の ±∞ / wheels の ⊙ 側",
    "nan": "非数を立てる＝clear の吸収状態",
    "null": "黙って無を返す＝clear の吸収状態の型なし版",
    "other": "型付け不能（実測値を見る）",
}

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

NODE_BIN = "node"


# ---- 実行と記録

def _show(value):
    if value is None:
        return "NULL"
    if hasattr(value, "item"):
        try:
            return str(value.item())
        except ValueError:
            pass
    if hasattr(value, "iloc"):
        return str(value.tolist())
    return str(value)


def _category(shown):
    text = (shown or "").lower()
    if text in ("inf", "infinity", "+inf"):
        return "infinity"
    if text in ("nan", "-nan"):
        return "nan"
    if shown == "NULL":
        return "null"
    if _is_zero(text):
        return "zero"
    return "other"


def _is_zero(text):
    """数として 0 か。`0` と `0.0`（NumPy の float）を同じ型に寄せるために見る。"""
    try:
        return float(text) == 0
    except (TypeError, ValueError):
        return False


def attempt(call):
    """1 式を実行して、値・例外・警告をそのまま拾う。合否は callers 側で見る。"""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            value = call()
        except Exception as exc:
            return {"status": "例外", "value": None, "shown": None,
                    "detail": f"{type(exc).__name__}: {exc}", "category": "gate", "warning": None}
        shown = _show(value)
        warning = "; ".join(dict.fromkeys(w.category.__name__ for w in caught)) or None
    return {"status": "値", "value": value, "shown": shown,
            "detail": f"{shown}（{warning}）" if warning else shown,
            "category": _category(shown), "warning": warning}


def _sql(expr):
    con = sqlite3.connect(":memory:")
    try:
        return con.execute(expr).fetchone()[0]
    finally:
        con.close()


def _plain_equal(value, target):
    try:
        return bool(value == target)
    except Exception:
        return False


def _first_equal(value, target):
    try:
        return bool(value.iloc[0] == target)
    except Exception:
        return False


# ---- node（別プロセスで 1 回だけ走らせ、結果を使い回す）

JS_SOURCE = """
const rows = {};
const tryIt = (label, fn) => {
  try { rows[label] = {value: String(fn())}; }
  catch (e) { rows[label] = {error: e.constructor.name + ": " + e.message}; }
};
tryIt("one", () => 1 / 0);
tryIt("zero", () => 0 / 0);
tryIt("restore", () => (2 / 0) * 0);
tryIt("bigint", () => 1n / 0n);
tryIt("nanPlusOne", () => (0 / 0) + 1);
tryIt("infTimesZero", () => (1 / 0) * 0);
rows.nanSelfEqual = String(NaN === NaN);
process.stdout.write(JSON.stringify(rows));
"""

_JS_CACHE = {}


def node_data():
    if "data" not in _JS_CACHE:
        try:
            done = subprocess.run([NODE_BIN, "-e", JS_SOURCE], capture_output=True, text=True,
                                  encoding="utf-8", timeout=30)
            _JS_CACHE["data"] = json.loads(done.stdout)
            _JS_CACHE["version"] = subprocess.run([NODE_BIN, "-v"], capture_output=True, text=True,
                                                  encoding="utf-8", timeout=30).stdout.strip()
        except Exception as exc:
            _JS_CACHE["data"] = None
            _JS_CACHE["version"] = f"未実施（{type(exc).__name__}）"
    return _JS_CACHE["data"]


def node_cell(key):
    data = node_data()
    if data is None:
        return "未実施", "other"
    got = data.get(key, {})
    if "error" in got:
        return got["error"], "gate"
    value = got.get("value", "?")
    return value, _category(value)


# ---- 計測ケース

def build_cases():
    """(名前, 割り算, 掛け算, 等値) の組。掛け算と等値が無い系は標準の演算に寄せる。"""
    rows = []

    def add(name, divide, multiply=None, equal=None):
        rows.append((name, divide, multiply or (lambda x, y: x * y), equal or _plain_equal))

    add("CPython int", lambda a, b: a / b)
    add("CPython float", lambda a, b: a / b)
    add("complex", lambda a, b: complex(a, 0) / complex(b, 0))
    add("fractions.Fraction", lambda a, b: Fraction(a) / Fraction(b))
    add("decimal.Decimal", lambda a, b: Decimal(a) / Decimal(b))
    if NUMPY is not None:
        add("numpy float64 ( / )", lambda a, b: NUMPY.float64(a) / NUMPY.float64(b))
        add("numpy int64 ( / )", lambda a, b: NUMPY.int64(a) / NUMPY.int64(b))
        add("numpy int64 ( // )", lambda a, b: NUMPY.int64(a) // NUMPY.int64(b))
    if PANDAS is not None:
        add("pandas Series ( / )",
            lambda a, b: PANDAS.Series([float(a)]) / PANDAS.Series([float(b)]),
            lambda x, y: x * y, _first_equal)
    return rows


def verdict(one, zero):
    """同じ実行系の中で `a÷0` と `0÷0` が同じ型に載るか。ゲートの文言差を分ける。"""
    if one["category"] == "gate" and zero["category"] == "gate":
        return "ゲート同じ・文言別" if one["detail"] != zero["detail"] else "ゲート 1 種"
    return "別の型" if one["category"] != zero["category"] else "同じ型"


def matches(one, zero):
    """実測の並びを比較表側の語で呼ぶ（実装の同一性ではない）。"""
    pair = (one["category"], zero["category"])
    if pair == ("zero", "zero"):
        return "Q₀（involutive meadow）の出力形"
    if pair == ("infinity", "nan"):
        return "transreal + clear（式ごとに型が違う）"
    if pair == ("null", "null"):
        return "clear（NULL＝型を知らない吸収状態）"
    if pair[0] == "gate":
        return "第四方式（実電卓と同じ型）" + ("・2 文言" if "文言別" in verdict(one, zero) else "")
    return PATTERNS.get(pair[0], PATTERNS["other"])


def divide_by_zero_probe():
    """`1÷0`・`0÷0`・`(2÷0)×0 == 2` を 1 系ずつ見る。"""
    rows = []
    for name, divide, multiply, equal in build_cases():
        one = attempt(lambda: divide(1, 0))
        zero = attempt(lambda: divide(0, 0))
        restored = None if one["status"] == "例外" else attempt(lambda: multiply(divide(2, 0), 0))
        rows.append({
            "runtime": name,
            "one_over_zero": one["detail"],
            "zero_over_zero": zero["detail"],
            "verdict": verdict(one, zero),
            "matches": matches(one, zero),
            "restores": None if restored is None else (
                f"{restored['detail']} → {'戻る' if equal(restored['value'], 2) else '戻らない'}"),
        })

    one = attempt(lambda: _sql("SELECT 1.0/0"))
    zero = attempt(lambda: _sql("SELECT 0.0/0.0"))
    restored = attempt(lambda: _sql("SELECT (2.0/0)*0"))
    rows.append({
        "runtime": "SQLite 3",
        "one_over_zero": one["detail"],
        "zero_over_zero": zero["detail"],
        "verdict": verdict(one, zero),
        "matches": matches(one, zero),
        "restores": f"{restored['detail']} → "
                    f"{'戻る' if _plain_equal(restored['value'], 2) else '戻らない'}",
    })

    one_val, one_cat = node_cell("one")
    zero_val, zero_cat = node_cell("zero")
    restore_val, _ = node_cell("restore")
    bigint_val, _ = node_cell("bigint")
    data = node_data()
    node_row = {
        "runtime": "JavaScript (node)",
        "one_over_zero": f"{one_val} / bigint {bigint_val}",
        "zero_over_zero": zero_val,
        "verdict": "別の型" if one_cat != zero_cat else "同じ型",
        "matches": matches({"category": one_cat}, {"category": zero_cat}),
        "restores": None,
    }
    if data is not None:
        node_row["restores"] = (f"{restore_val} → 戻らない"
                                f"（NaN === NaN は {data['nanSelfEqual']}）")
    rows.append(node_row)
    return rows


def absorption_probe():
    """特殊元を後続の演算に掛けたとき本当に呑まれるか、自分と等しいか。各言語側で評価する。"""
    rows = []

    def record(name, plus_one, times_zero, self_equal):
        rows.append({"element": name,
                     "plus_one": _show(attempt(plus_one)["value"]),
                     "times_zero": _show(attempt(times_zero)["value"]),
                     "self_equal": _show(attempt(self_equal)["value"])})

    record("float inf", lambda: float("inf") + 1, lambda: float("inf") * 0,
           lambda: float("inf") == float("inf"))
    record("float nan", lambda: float("nan") + 1, lambda: float("nan") * 0,
           lambda: float("nan") == float("nan"))
    if NUMPY is not None:
        record("numpy int64 ( // ) の 0",
               lambda: (NUMPY.int64(1) // NUMPY.int64(0)) + 1,
               lambda: (NUMPY.int64(1) // NUMPY.int64(0)) * 0,
               lambda: (NUMPY.int64(1) // NUMPY.int64(0)) == 0)
    record("NULL (sqlite)", lambda: _sql("SELECT (1.0/0)+1"), lambda: _sql("SELECT (1.0/0)*0"),
           lambda: _sql("SELECT (1.0/0)=(1.0/0)"))
    data = node_data()
    if data is not None:
        rows.append({"element": "NaN (javascript)",
                     "plus_one": data["nanPlusOne"]["value"],
                     "times_zero": data["infTimesZero"]["value"],
                     "self_equal": data["nanSelfEqual"]})
    return rows


def _py_try_zero():
    try:
        return 2 / 0
    except ZeroDivisionError:
        return 0


def escape_probe():
    """割らなかったことにする脱出経路が、どの値に埋まるかを測る。

    代数側の「ゲートから脱出する」（電卓の `=` 押し直しで 0 着地）に対応する実装を探す。
    復元ではなく**埋め値**なので、元の `a` は戻らないはずだが、選ぶ値が系で揃うかを見る。
    """
    rows = []

    def add(name, device, value, note):
        got = attempt(value)
        rows.append({"language": name, "device": device,
                     "lands": got["detail"], "zero_chosen": got["category"] == "zero",
                     "note": note})

    add("Python", "try / except で 0 に着地", _py_try_zero,
        "例外を握り潰して 0 を代入（電卓の `=` 押し直しの 0 着地に対応）")
    add("Python", "if b else None", lambda: (2 / 0) if 0 else None,
        "型を失う（以後の演算が壊れる）")
    if NUMPY is not None:
        add("NumPy", "np.errstate + np.where で nan", lambda: _numpy_where("nan"),
            "警告を黙らせて nan を埋める")
        add("NumPy", "np.nan_to_num で 0", lambda: _numpy_where("zero"),
            "nan を 0 に潰す")
    add("SQLite", "1/NULLIF(0,0)（慣用句）", lambda: _sql("SELECT 1.0/NULLIF(0,0)"),
        "NULL が返る（除数を無にする）")
    add("SQLite", "IFNULL(1/NULLIF(0,0), 0)", lambda: _sql("SELECT IFNULL(1.0/NULLIF(0,0), 0)"),
        "既定値に 0 を選ぶ＝Q₀ の埋め値と同じ着地")
    add("SQLite", "CASE WHEN で分岐して 0", lambda: _sql("SELECT CASE WHEN 0=0 THEN 0 ELSE 1.0/0 END"),
        "割る前に塞ぐ＝電卓の入力ゲートと同じ型")
    return rows


def _numpy_where(mode):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        a = NUMPY.array([2.0])
        b = NUMPY.array([0.0])
        with NUMPY.errstate(divide="ignore", invalid="ignore"):
            quotient = a / b
        filled = NUMPY.where(b != 0, quotient, NUMPY.nan)
        return NUMPY.nan_to_num(filled) if mode == "zero" else filled


def environment():
    node_data()
    return {"python": sys.version.split()[0],
            "numpy": getattr(NUMPY, "__version__", "無し"),
            "pandas": getattr(PANDAS, "__version__", "無し"),
            "sqlite": sqlite3.sqlite_version,
            "node": _JS_CACHE.get("version", "無し")}


def report():
    print(f"実測環境: {environment()}")
    print("\n0 除算の壊れ方（同じ実行系でも a÷0 と 0÷0 が別の型になる）")
    for row in divide_by_zero_probe():
        print(f"  {row['runtime']}")
        print(f"    1÷0 = {row['one_over_zero']} / 0÷0 = {row['zero_over_zero']} → {row['verdict']}")
        print(f"    対応: {row['matches']} / (2÷0)×0 = {row['restores']}")
    print("\n特殊元の吸収性（後続が呑まれるか、自分と等しいか）")
    for row in absorption_probe():
        print(f"  {row['element']}: +1 → {row['plus_one']} / ×0 → {row['times_zero']} / "
              f"x==x → {row['self_equal']}")
    print("\n脱出経路（割らなかったことにして埋める値）")
    for row in escape_probe():
        mark = "0 を選んでいる" if row["zero_chosen"] else "0 を選んでいない"
        print(f"  {row['language']} / {row['device']} → {row['lands']}（{mark}）")
    print("\n対応表（この probe が測るのは実装の挙動だけで、仕様書の代わりではない）")
    for key in ("gate", "zero", "infinity", "nan", "null"):
        print(f"  {PATTERNS[key]}")
    print("CPython は IEEE 754 が inf / nan で黙るところを例外で止めている。NumPy は逆に黙る。")


def main() -> None:
    parser = argparse.ArgumentParser(description="実言語の 0 除算を比較表側の型へ写す")
    parser.add_argument("--json", type=Path, help="実測表を JSON に書き出す（表の出力は止める）")
    args = parser.parse_args()
    if args.json:
        payload = {"environment": environment(),
                   "divide_by_zero": divide_by_zero_probe(),
                   "absorption": absorption_probe(),
                   "escape": escape_probe(),
                   "patterns": PATTERNS}
        args.json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")
        print(f"書き出し: {args.json}")
        return
    report()


if __name__ == "__main__":
    main()
