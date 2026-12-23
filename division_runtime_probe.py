"""実言語の 0 除算を、比較表側の「壊れ方の型」へ写す対照。

`division_systems.py` が借り物の代数体系で測ったセルを、そのものを実装している
ランタイムで測る。物理や数学の新規結果ではなく、**既存の実装がどの型に落ちるかの実測**。

測るのは 4 軸だけ。
1. 値を立てるか、例外で塞ぐか、黙って無を返すか（第四方式との対応）
2. `a÷0` と `0÷0` に**同じ型が載っているか**（系を跨いで混ぜる主因）
3. 出てきた特殊元が後続を吸収するか、自分と等しいか（clear / 比較の壊れ方）
4. ソースに定数 `1/0` を書いたとき、門が立つのが**実行前か実行時か**（コンパイル言語だけの軸）

`inf` は transreal の `±∞`、`nan` は clear の吸収状態、例外は実電卓の入力ゲート、
`NULL` は型を持たない吸収状態として読む。対応は注釈であって、各言語の仕様書の代わりではない。
また「同じ出力形になる」は「その系を実装している」を意味しない。**結果の並びの一致**だけを見ている。
"""

import argparse
import atexit
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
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


# ---- 外部ランタイム（probes/ のソースを 1 系 1 プロセスで走らせる）

PROBE_DIR = Path(__file__).resolve().parent / "probes"
JAVA_BIN = "java"
JAVAC_BIN = "javac"
PHP_BIN = "php"
CSC_ROOTS = [r"C:\Windows\Microsoft.NET\Framework64", r"C:\Windows\Microsoft.NET\Framework"]
EXTERNAL_SOURCES = {"java": "ZeroProbe.java", "dotnet": "ZeroProbe.cs", "php": "zero_probe.php"}

_EXTERNAL_CACHE = {}


def _parse_kv(stdout):
    """`label TAB status TAB value [TAB note]` の連なりを dict にする（未知の行は捨てる）。"""
    rows = {}
    for line in (stdout or "").splitlines():
        parts = line.rstrip("\r").split("\t")
        if len(parts) in (3, 4):
            rows[parts[0]] = tuple(parts[1:])
    return rows


def find_csc():
    """.NET Framework 同梱の csc.exe を探す（dotnet SDK のプロジェクト作成を要求しない）。"""
    candidates = []
    for root in CSC_ROOTS:
        if Path(root).is_dir():
            candidates.extend(Path(root).glob("v*/csc.exe"))
    if not candidates:
        return None

    def key(path):
        return tuple(int(n) for n in re.findall(r"\d+", path.parent.name))

    return str(max(candidates, key=key))


def _decode(raw):
    """UTF-8 で読めればそれを、駄目なら cp932（csc は日本語ロケールで Shift_JIS を出す）。"""
    if not raw:
        return ""
    for codec in ("utf-8", "cp932"):
        try:
            return raw.decode(codec)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def _run(argv, cwd=None, env=None):
    done = subprocess.run(argv, capture_output=True, timeout=180, cwd=cwd, env=env)
    return subprocess.CompletedProcess(argv, done.returncode, _decode(done.stdout),
                                       _decode(done.stderr))


# ---- C / C++（GCC 系）。整数 0 除算はプロセスごと殺すので 1 ケース 1 プロセスで回す。

CC_ROOTS = [r"C:\msys64\mingw64\bin", r"C:\msys64\ucrt64\bin", r"C:\msys64\clang64\bin",
            r"C:\msys64\mingw32\bin"]
CC_KINDS = {"c": ("-O0", "gcc"), "cpp": ("-O0", "g++"), "c_o2": ("-O2", "gcc")}
CC_CASES = ["runtime", "int 1/0", "int 0/0", "int 2%0", "int INT_MIN/-1", "const int 1/0",
            "const int 0/0", "double 1.0/0.0", "double 0.0/0.0", "double (2.0/0.0)*0.0",
            "double Infinity+1.0", "double Infinity*0.0", "Infinity == Infinity", "NaN == NaN",
            "guard int 1/0"]
# Windows の未処理例外コード。0 除算と桁溢れと不正命令は別々に届くので分けて数える。
NTSTATUS = {0xC0000094: "STATUS_INTEGER_DIVIDE_BY_ZERO", 0xC0000095: "STATUS_INTEGER_OVERFLOW",
            0xC000001D: "STATUS_ILLEGAL_INSTRUCTION", 0xC0000096: "STATUS_PRIVILEGED_INSTRUCTION"}

_CC_DIR = None
_CC_CACHE = {}


def find_cc(bin_name):
    """MSYS2 / MinGW のコンパイラを探す（PATH に無くても.installed を直接見る）。"""
    for root in CC_ROOTS:
        exe = Path(root) / f"{bin_name}.exe"
        if exe.is_file():
            return str(exe)
    return None


def _cc_env():
    """gcc 本体は動いても cc1.exe が同梱 DLL を探せないことがあるので bin を PATH に足す。"""
    exe = find_cc("gcc")
    if exe is None:
        return None
    return dict(os.environ, PATH=str(Path(exe).parent) + os.pathsep + os.environ.get("PATH", ""))


def _cc_workdir():
    global _CC_DIR
    if _CC_DIR is None:
        _CC_DIR = tempfile.mkdtemp(prefix="zero_cc_")
        atexit.register(shutil.rmtree, _CC_DIR, True)
    return _CC_DIR


def _cc_exe(kind):
    if kind not in _CC_CACHE:
        entry = {"exe": None, "reason": None}
        opt, bin_name = CC_KINDS[kind]
        cc = find_cc(bin_name)
        source = PROBE_DIR / "ZeroProbe.c"
        try:
            if cc is None:
                raise FileNotFoundError(f"{bin_name}.exe が見つからない（MinGW 未インストール）")
            if not source.is_file():
                raise FileNotFoundError(f"{source} が無い")
            out = Path(_cc_workdir()) / f"ZeroProbe_{kind}.exe"
            flags = ["-x", "c++"] if bin_name.endswith("++") else []
            built = _run([cc, "-static", opt, *flags, "-o", out.as_posix(), source.as_posix()],
                         cwd=_cc_workdir(), env=_cc_env())
            if not out.is_file():
                raise RuntimeError("ビルド失敗: "
                                   + _scrub(built.stdout + built.stderr, _cc_workdir())[-180:])
            entry["exe"] = str(out)
        except Exception as exc:
            entry["reason"] = f"{type(exc).__name__}: {exc}"
        _CC_CACHE[kind] = entry
    got = _CC_CACHE[kind]
    if got["exe"] is None:
        raise RuntimeError(got["reason"] or "ビルド結果不明")
    return got["exe"]


def _cc_stdout(kind):
    """`label TAB status TAB value` の連なりに揃える。死んだケースは例外コードを立てる。"""
    exe = _cc_exe(kind)
    env = _cc_env()
    lines = []
    head = _run([exe, "runtime"], env=env)
    pair = (head.stdout or "").strip().split("\t")
    version = pair[1] if len(pair) > 1 and pair[0] == "runtime" else "version 取得できず"
    lines.append(f"runtime\tvalue\t{CC_KINDS[kind][1]} {version}（{CC_KINDS[kind][0]}）")
    for label in CC_CASES[1:]:
        done = _run([exe, label], env=env)
        shown = None
        for line in (done.stdout or "").splitlines():
            parts = line.rstrip("\r").split("\t")
            if len(parts) == 2 and parts[0] == label:
                shown = parts[1]
        if shown is not None and done.returncode == 0:
            lines.append(f"{label}\tvalue\t{shown}")
        else:
            code = done.returncode & 0xFFFFFFFF
            lines.append(f"{label}\traise\t{NTSTATUS.get(code, '例外')} (0x{code:08X})")
    return "\n".join(lines)


# ---- ポータブルの DB（PostgreSQL / MySQL）。1 回の実行でサーバーを 1 つ立て、終わってから落とす。
# 0 除算の門は言語の型ではなく実装の内側にあるので、クエリを流して測る。

DB_ROOTS = {
    "postgres": [r"C:\tmp_build\pgsql\bin", r"C:\Program Files\PostgreSQL\17\bin",
                 r"C:\Program Files\PostgreSQL\16\bin"],
    "mysql": [r"C:\tmp_build\mysql-8.4.5-winx64\bin",
              r"C:\Program Files\MySQL\MySQL Server 8.4\bin",
              r"C:\Program Files\MySQL\MySQL Server 8.0\bin"],
}
DB_PORTS = {"postgres": 5433, "mysql": 3307}
DB_CASES = {
    "postgres": [
        ("int 1/0", "SELECT 1/0"),
        ("int 0/0", "SELECT 0/0"),
        ("float8 1/0", "SELECT 1.0::float8/0.0::float8"),
        ("float8 0/0", "SELECT 0.0::float8/0.0::float8"),
        ("float8 Infinity+1", "SELECT 'Infinity'::float8+1"),
        ("float8 Infinity*0", "SELECT 'Infinity'::float8*0"),
        ("float8 Infinity=Infinity", "SELECT 'Infinity'::float8='Infinity'::float8"),
        ("guard", "SELECT COALESCE(1/NULLIF(0,0),0)"),
    ],
    "mysql": [
        ("int 1/0", "SELECT 1/0"),
        ("int 0/0", "SELECT 0/0"),
        ("DIV 1/0", "SELECT 1 DIV 0"),
        ("DIV 0/0", "SELECT 0 DIV 0"),
        ("guard", "SELECT IFNULL(1/NULLIF(0,0),0)"),
    ],
}


def _db_bin(kind, name):
    roots = []
    extra = os.environ.get(f"ZERO_{kind.upper()}_BIN")
    if extra:
        roots.append(extra)
    roots.extend(DB_ROOTS[kind])
    for root in roots:
        exe = Path(root) / f"{name}.exe"
        if exe.is_file():
            return str(exe)
    return None


def _wait_for(check, seconds):
    deadline = time.time() + seconds
    while time.time() < deadline:
        if check():
            return True
        time.sleep(0.3)
    return False


def _error_line(text, prefix):
    for line in (text or "").splitlines():
        line = line.strip()
        if line.startswith(prefix):
            return " ".join(line.split())
    return " ".join((text or "").split())[-120:] or "エラー (詳細なし)"


def _postgres_stdout():
    initdb = _db_bin("postgres", "initdb")
    postgres = _db_bin("postgres", "postgres")
    psql = _db_bin("postgres", "psql")
    isready = _db_bin("postgres", "pg_isready")
    pg_ctl = _db_bin("postgres", "pg_ctl")
    if not all((initdb, postgres, psql, isready)):
        raise FileNotFoundError("PostgreSQL の bin が見つからない（C:/tmp_build/pgsql か Program Files に未展開）")
    workdir = tempfile.mkdtemp(prefix="zero_pg_")
    data = str(Path(workdir) / "data")
    port = str(DB_PORTS["postgres"])
    proc = None
    try:
        built = _run([initdb, "-D", data, "-U", "postgres", "-A", "trust", "-E", "UTF8",
                      "--locale=C"])
        if built.returncode != 0:
            raise RuntimeError("initdb 失敗: " + _error_line(built.stderr, "FATAL"))
        proc = subprocess.Popen([postgres, "-D", data, "-p", port,
                                 "-c", "listen_addresses=127.0.0.1"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def ready():
            return proc.poll() is None and _run(
                [isready, "-h", "127.0.0.1", "-p", port, "-q"]).returncode == 0

        if not _wait_for(ready, 40):
            raise RuntimeError("PostgreSQL の起動待ちがタイムアウト")
        lines = []
        base = [psql, "-X", "-A", "-t", "-h", "127.0.0.1", "-p", port, "-U", "postgres",
                "-d", "postgres"]
        version = _run(base + ["-c", "SELECT version()"]).stdout.strip()
        lines.append("runtime\tvalue\t" + (version.split(" on ")[0] or "PostgreSQL"))
        for label, sql in DB_CASES["postgres"]:
            got = _run(base + ["-c", sql])
            if got.returncode == 0:
                lines.append(f"{label}\tvalue\t{got.stdout.strip()}")
            else:
                lines.append(f"{label}\traise\t{_error_line(got.stderr, 'ERROR:')}")
        return "\n".join(lines)
    finally:
        if proc is not None:
            if pg_ctl:
                _run([pg_ctl, "-D", data, "-m", "fast", "stop"])
            try:
                proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                proc.kill()
        shutil.rmtree(workdir, ignore_errors=True)


def _mysql_stdout():
    mysqld = _db_bin("mysql", "mysqld")
    mysql = _db_bin("mysql", "mysql")
    admin = _db_bin("mysql", "mysqladmin")
    if not all((mysqld, mysql, admin)):
        raise FileNotFoundError("MySQL の bin が見つからない（C:/tmp_build/mysql-* か Program Files に未展開）")
    base_dir = str(Path(mysqld).parent.parent)
    workdir = tempfile.mkdtemp(prefix="zero_my_")
    data = str(Path(workdir) / "data")
    port = str(DB_PORTS["mysql"])
    proc = None
    try:
        built = _run([mysqld, "--no-defaults", "--initialize-insecure",
                      f"--basedir={base_dir}", f"--datadir={data}"])
        if built.returncode != 0 or not Path(data).is_dir():
            raise RuntimeError("mysqld --initialize 失敗: " + _error_line(built.stderr, "ERROR"))
        proc = subprocess.Popen([mysqld, "--no-defaults", "--console",
                                 f"--basedir={base_dir}", f"--datadir={data}",
                                 f"--port={port}", "--bind-address=127.0.0.1", "--mysqlx=0"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def ready():
            if proc.poll() is not None:
                return False
            return _run([admin, "--no-defaults", "-h", "127.0.0.1", "-P", port, "-u", "root",
                         "ping"]).returncode == 0

        if not _wait_for(ready, 120):
            raise RuntimeError("MySQL の起動待ちがタイムアウト")
        lines = []
        base = [mysql, "--no-defaults", "-h", "127.0.0.1", "-P", port, "-u", "root",
                "--skip-column-names", "-B"]
        version = _run(base + ["-e", "SELECT VERSION()"]).stdout.strip()
        lines.append(f"runtime\tvalue\tMySQL {version}")
        for label, sql in DB_CASES["mysql"]:
            got = _run(base + ["--show-warnings", "-e", sql])
            if got.returncode != 0:
                lines.append(f"{label}\traise\t{_error_line(got.stderr, 'ERROR')}")
                continue
            # --show-warnings は警告を stderr でなく stdout の 2 行目以降に出す。
            out = got.stdout.splitlines()
            value = out[0].strip() if out else ""
            warn = _error_line("\n".join(out[1:]), "Warning")
            note = warn if warn.startswith("Warning") else ""
            lines.append(f"{label}\tvalue\t{value}\t{note}".rstrip())
        return "\n".join(lines)
    finally:
        if proc is not None:
            _run([admin, "--no-defaults", "-h", "127.0.0.1", "-P", port, "-u", "root",
                  "shutdown"])
            try:
                proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                proc.kill()
        shutil.rmtree(workdir, ignore_errors=True)


def _db_stdout(kind):
    return _postgres_stdout() if kind == "postgres" else _mysql_stdout()


def _external_stdout(kind):
    if kind in CC_KINDS:
        return _cc_stdout(kind)
    if kind in DB_ROOTS:
        return _db_stdout(kind)
    source = PROBE_DIR / EXTERNAL_SOURCES[kind]
    if not source.is_file():
        raise FileNotFoundError(f"{source} が無い")
    if kind == "java":
        return _run([JAVA_BIN, str(source)]).stdout
    if kind == "php":
        return _run([PHP_BIN, str(source)]).stdout
    csc = find_csc()
    if csc is None:
        raise FileNotFoundError("csc.exe が見つからない")
    with tempfile.TemporaryDirectory() as tmp:
        exe = str(Path(tmp) / "ZeroProbe.exe")
        built = _run([csc, "-nologo", f"-out:{exe}", str(source)])
        if not Path(exe).is_file():
            raise RuntimeError("ビルド失敗: " + (built.stdout + built.stderr)[-200:])
        return _run([exe]).stdout


def external_data(kind):
    """{label: (status, value[, note])} と version。実行系が無ければ data は None。"""
    if kind not in _EXTERNAL_CACHE:
        entry = {"data": None, "version": None, "reason": None}
        try:
            rows = _parse_kv(_external_stdout(kind))
        except Exception as exc:
            entry["reason"] = f"{type(exc).__name__}: {exc}"
            _EXTERNAL_CACHE[kind] = entry
            return entry
        runtime = rows.pop("runtime", None)
        entry["version"] = runtime[1] if runtime and len(runtime) > 1 else None
        entry["data"] = rows or None
        if not rows:
            entry["reason"] = "出力が空（0 件を成功と読まない）"
        _EXTERNAL_CACHE[kind] = entry
    return _EXTERNAL_CACHE[kind]


def external_cell(kind, label):
    got = external_data(kind)
    if got["data"] is None or label not in got["data"]:
        return {"status": "未実施", "value": None, "shown": None, "detail": "未実施",
                "category": "other", "warning": None}
    record = got["data"][label]
    status, value = record[0], record[1]
    note = record[2] if len(record) > 2 else ""
    if status == "raise":
        return {"status": "例外", "value": None, "shown": None, "detail": value,
                "category": "gate", "warning": None}
    return {"status": "値", "value": value, "shown": value,
            "detail": f"{value}（{note}）" if note else value,
            "category": _category(value), "warning": note or None}


def _external_restores(kind, label):
    if label is None or external_data(kind)["data"] is None:
        return None
    got = external_cell(kind, label)
    if got["status"] == "例外":
        return f"{got['detail']} → 例外で届かない"
    back = got["value"] in ("2", "2.0", "2.00")
    return f"{got['detail']} → {'戻る' if back else '戻らない'}"


def external_division_rows():
    """Java / .NET / PHP / C / C++ の `a÷0` と `0÷0`。同じ言語の中で型ごとに壊れ方が違う。"""
    cases = [
        ("Java int ( / )", "java", "int 1/0", "int 0/0", None),
        ("Java double ( / )", "java", "double 1.0/0.0", "double 0.0/0.0",
         "double (2.0/0.0)*0.0"),
        ("Java BigDecimal", "java", "BigDecimal 1/0", "BigDecimal 0/0", None),
        (".NET int ( / )", "dotnet", "int 1/0", "int 0/0", None),
        (".NET double ( / )", "dotnet", "double 1.0/0.0", "double 0.0/0.0",
         "double (2.0/0.0)*0.0"),
        (".NET decimal ( / )", "dotnet", "decimal 1m/0m", "decimal 0m/0m", None),
        ("PHP int ( / )", "php", "int 1/0", "int 0/0", None),
        ("PHP float ( / )", "php", "float / float zero", "0.0 / 0.0", None),
        ("PHP fdiv()", "php", "fdiv(1,0)", "fdiv(0,0)", None),
        ("C int ( / ) -O0", "c", "int 1/0", "int 0/0", None),
        ("C double ( / )", "c", "double 1.0/0.0", "double 0.0/0.0", "double (2.0/0.0)*0.0"),
        ("C++ int ( / ) -O0", "cpp", "int 1/0", "int 0/0", None),
        ("C++ double ( / )", "cpp", "double 1.0/0.0", "double 0.0/0.0",
         "double (2.0/0.0)*0.0"),
        ("C int ( / ) -O2", "c_o2", "int 1/0", "int 0/0", None),
        ("PostgreSQL int ( / )", "postgres", "int 1/0", "int 0/0", None),
        ("PostgreSQL float8 ( / )", "postgres", "float8 1/0", "float8 0/0", None),
        ("MySQL ( / )", "mysql", "int 1/0", "int 0/0", None),
        ("MySQL DIV", "mysql", "DIV 1/0", "DIV 0/0", None),
    ]
    rows = []
    for name, kind, one_key, zero_key, restore_key in cases:
        if external_data(kind)["data"] is None:
            rows.append({"runtime": name, "one_over_zero": "未実施", "zero_over_zero": "未実施",
                         "verdict": "未実施", "matches": external_data(kind)["reason"] or "未実施",
                         "restores": None})
            continue
        one, zero = external_cell(kind, one_key), external_cell(kind, zero_key)
        rows.append({"runtime": name, "one_over_zero": one["detail"],
                     "zero_over_zero": zero["detail"], "verdict": verdict(one, zero),
                     "matches": matches(one, zero),
                     "restores": _external_restores(kind, restore_key)})
    return rows


def external_absorption_rows():
    """外部ランタイムの無限大が後続を呑むか、自分と等しいか（nan は CPython / JS 側で測る）。"""
    cases = [
        ("Infinity (java double)", "java", "double Infinity+1.0", "double (2.0/0.0)*0.0",
         "Infinity == Infinity"),
        ("Infinity (.NET double)", "dotnet", "double Infinity+1.0", "double (2.0/0.0)*0.0",
         "inf == inf"),
        ("INF (php fdiv)", "php", "INF+1", "INF*0", "INF == INF"),
        ("inf (C double)", "c", "double Infinity+1.0", "double Infinity*0.0",
         "Infinity == Infinity"),
        ("Infinity (PostgreSQL float8)", "postgres", "float8 Infinity+1", "float8 Infinity*0",
         "float8 Infinity=Infinity"),
    ]
    rows = []
    for name, kind, plus, times, equal in cases:
        if external_data(kind)["data"] is None:
            continue
        rows.append({"element": name,
                     "plus_one": external_cell(kind, plus)["detail"],
                     "times_zero": external_cell(kind, times)["detail"],
                     "self_equal": external_cell(kind, equal)["value"]})
    return rows


# ---- 定数 0 除算が「どの時点で」止まるか

CONST_SNIPPETS = {
    "Python": ("const_zero.py", "x = 1 / 0\n"),
    "JavaScript": ("const_zero.js", "const x = 1 / 0;\n"),
    "Java": ("ConstZero.java", "public class ConstZero { public static void main(String[] a)"
                               " { System.out.println(1 / 0); } }\n"),
    ".NET": ("ConstZero.cs", "class ConstZero { static void Main() {"
                             " System.Console.WriteLine(1 / 0); } }\n"),
    "PHP": ("const_zero.php", "<?php $x = 1 / 0;\n"),
    "C": ("const_zero.c", "int main(void) { int r = 1 / 0; (void)r; return 0; }\n"),
    "C++ 通常文": ("const_zero.cpp", "int main(void) { int r = 1 / 0; (void)r; return 0; }\n"),
    "C++ constexpr": ("const_expr.cpp", "constexpr int kDiv = 1 / 0;\n"
                                       "int main(void) { return kDiv == 0; }\n"),
}

CONST_VALUE_SNIPPETS = {
    ".NET float": ("ConstZeroD.cs", "class ConstZeroD { static void Main() {"
                                    " System.Console.WriteLine(1.0 / 0.0); } }\n"),
    "C float": ("const_zero_d.c", '#include <stdio.h>\n'
                                  'int main(void) { printf("%f", 1.0 / 0.0); return 0; }\n'),
}


def _diagnostics(text, tmp, limit=200):
    """コンパイラ出力から `warning:` / `error:` 行だけ拾う（コード引用行は長いので落とす）。"""
    picked = [line.strip() for line in (text or "").splitlines()
              if re.search(r":\s(warning|error):", line)]
    return _scrub(" / ".join(picked), tmp)[-limit:]


def _check(kind, path, tmp):
    if kind == "Python":
        try:
            compile(path.read_text(encoding="utf-8"), str(path), "exec")
            return True, ""
        except SyntaxError as exc:
            return False, f"SyntaxError: {exc}"
    if kind == "Java":
        done = _run([JAVAC_BIN, "-d", tmp, str(path)])
        return done.returncode == 0, _scrub(done.stdout + done.stderr, tmp)[-160:]
    if kind == ".NET":
        csc = find_csc()
        if csc is None:
            return None, "csc.exe 無し"
        out = str(Path(tmp) / (path.stem + ".exe"))
        done = _run([csc, "-nologo", f"-out:{out}", str(path)])
        return done.returncode == 0, _scrub(done.stdout + done.stderr, tmp)[-160:]
    if kind == "PHP":
        done = _run([PHP_BIN, "-l", str(path)])
        return done.returncode == 0, _scrub(done.stdout + done.stderr, tmp)[-160:]
    if kind == "C" or kind.startswith("C++"):
        bin_name = "gcc" if kind == "C" else "g++"
        cc = find_cc(bin_name)
        if cc is None:
            return None, f"{bin_name}.exe 無し"
        exe = (Path(tmp) / (path.stem + ".exe")).as_posix()
        done = _run([cc, "-o", exe, path.as_posix()], cwd=tmp, env=_cc_env())
        return done.returncode == 0, _diagnostics(done.stdout + done.stderr, tmp)
    done = _run([NODE_BIN, "--check", str(path)])
    return done.returncode == 0, _scrub(done.stdout + done.stderr, tmp)[-160:]


def _scrub(text, tmp):
    """一時ディレクトリの絶対パス（ユーザー名を含む）を記録から落とす。"""
    if not text:
        return ""
    out = re.sub(re.escape(tmp), "<tmp>", text, flags=re.IGNORECASE)
    return re.sub(re.escape(Path(tmp).as_posix()), "<tmp>", out, flags=re.IGNORECASE)


def _c_runtime_note():
    """C の定数 `1/0`：ビルドは通った上で実行時にどの例外で死ぬかを、最適化別に測る。"""
    o0 = external_cell("c", "const int 1/0")["detail"]
    o2 = external_cell("c_o2", "const int 1/0")["detail"]
    return f"[-Wdiv-by-zero] だけ出して通る。実行すると -O0 は {o0}、-O2 は {o2}"


def const_gate_probe():
    """ソースに定数 `1/0` を書いたとき、門が立つのは実行前か実行時か値を通るか。"""
    rows = []
    tmp = tempfile.mkdtemp(prefix="zero_const_")
    try:
        for kind, (name, source) in CONST_SNIPPETS.items():
            path = Path(tmp) / name
            path.write_text(source, encoding="utf-8")
            passed, note = _check(kind, path, tmp)
            note = _scrub(note, tmp)
            if passed is None:
                rows.append({"language": kind, "accepted": "未実施", "note": note})
                continue
            rows.append({"language": kind, "accepted": "通る" if passed else "通らない",
                         "note": note.strip()})
            if kind == "C" and external_data("c")["data"] is not None:
                rows[-1]["note"] = _c_runtime_note()
        for kind, (name, source) in CONST_VALUE_SNIPPETS.items():
            path = Path(tmp) / name
            path.write_text(source, encoding="utf-8")
            passed, _ = _check(kind.split(" ")[0], path, tmp)
            exe = Path(tmp) / (path.stem + ".exe")
            shown = None
            if passed and exe.is_file():
                done = _run([str(exe)])
                shown = done.stdout.strip()
            rows.append({"language": kind, "accepted": "通る" if passed else "通らない",
                         "note": f"実行すると {_scrub(shown, tmp)}" if shown else ""})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return rows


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
    rows.extend(external_division_rows())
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
    rows.extend(external_absorption_rows())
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
    if external_data("php")["data"] is not None:
        add("PHP", "fdiv(1,0)（言語が公式に用意した回り道）",
            lambda: external_cell("php", "fdiv(1,0)")["value"],
            "`/` は型を問わず例外。値が要るなら別の関数を呼ぶ設計")
    if external_data("java")["data"] is not None:
        add("Java", "int を捨てて double で割る",
            lambda: external_cell("java", "double 1.0/0.0")["value"],
            "同じ言語の中で型だけ乗り換えると門が消える")
    if external_data("c")["data"] is not None:
        add("C", "b ? a/b : 0（自分で分岐を書く）",
            lambda: external_cell("c", "guard int 1/0")["value"],
            "門が無いので除数の検査を自分のコードに書く。着地は 0")
    if external_data("postgres")["data"] is not None:
        add("PostgreSQL", "COALESCE(1/NULLIF(0,0), 0)",
            lambda: external_cell("postgres", "guard")["value"],
            "NULL を既定値に差し替える。着地は 0")
    if external_data("mysql")["data"] is not None:
        add("MySQL", "IFNULL(1/NULLIF(0,0), 0)（MySQL）",
            lambda: external_cell("mysql", "guard")["value"],
            "NULL（警告つき）を既定値に差し替える。着地は 0（DECIMAL の桁付き）")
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
            "node": _JS_CACHE.get("version", "無し"),
            "java": _external_version("java"),
            "dotnet": _external_version("dotnet"),
            "php": _external_version("php"),
            "c": _external_version("c"),
            "cpp": _external_version("cpp"),
            "postgres": _external_version("postgres"),
            "mysql": _external_version("mysql")}


def _external_version(kind):
    got = external_data(kind)
    return got["version"] or f"未実施（{got['reason'] or ' version 取得できず'}）"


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
    print("\n定数 1÷0 が門で止まる時点（実行前／実行時／値を通る）")
    for row in const_gate_probe():
        print(f"  {row['language']}: {row['accepted']}"
              + (f" / {row['note']}" if row["note"] else ""))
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
                   "const_gate": const_gate_probe(),
                   "patterns": PATTERNS}
        args.json.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")
        print(f"書き出し: {args.json}")
        return
    report()


if __name__ == "__main__":
    main()
