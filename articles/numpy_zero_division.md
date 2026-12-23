# [2,3,4] / [0,1,0] が返すもの — NumPy で 0 で割ったときに情報が消えるを実測する

実測環境: CPython 3.14.3 / NumPy 2.5.2 / pandas 3.1.2 / SQLite 3.50.4 / node v24.13.1 / OpenJDK 17.0.20 / .NET Framework csc 4.0.30319 / PHP 8.5.1 / GCC 16.2.0（MSYS2 MinGW-w64, `-O0` と `-O2`）/ PostgreSQL 17.6（EDB ポータブル版）/ MySQL 8.4.5（Win64 ポータブル版）（Windows 11）。
以下に置く数値と出力は、すべて上の環境で自分の手を動かして得たもの。推測は推測と分かるように書く。

## まずこれだけ再現する

分母がたまたま 0 になる、というだけの話である。

```python
import numpy as np

a = np.array([2, 3, 4], dtype=np.float64)
b = np.array([0, 1, 0], dtype=np.float64)

q = a / b
print("q =", q)
print("q*b =", q * b)
```

出力は次のとおり（警告が 2 行出る。これは `python -c` で実行したときの表示で、ファイルとして走らせれば `<string>` の位置がファイル名になる）。

```
<string>:6: RuntimeWarning: divide by zero encountered in divide
<string>:8: RuntimeWarning: invalid value encountered in multiply
q = [inf  3. inf]
q*b = [nan  3. nan]
```

`inf` が問題というより、**掛け戻した瞬間に `nan` になって元の `2` と `4` が二度と出てこない**のが効いてくる。`3` の位置だけが助かっている。割った結果は数を返すのに、その数を元の 0 で掛け戻すと情報を失う。この非対称が、以下で実行系ごとに形を変えて現れる。

整数でも同じである。`dtype=np.int64` で `/` を打つと商は float 配列になり、同じく `[inf 3. inf]`、掛け戻しは `[nan 3. nan]`（実測）。

## 壊れ方は実行系で揃っていない

同じ `1÷0` と `0÷0` を、12 系統 30 行で測った。例外で止まる系もあれば、黙って値を返す系もある。

| 実行系 | `1÷0` | `0÷0` | 型の分岐 | 掛け戻し `(2÷0)×0` |
|---|---|---|---|---|
| CPython int | `ZeroDivisionError: division by zero` | `ZeroDivisionError: division by zero` | ゲート 1 種 | 例外で掛け算に届かない |
| CPython float | `ZeroDivisionError: division by zero` | 同上 | ゲート 1 種 | 同上 |
| complex | `ZeroDivisionError: division by zero` | 同上 | ゲート 1 種 | 同上 |
| `fractions.Fraction` | `ZeroDivisionError: Fraction(1, 0)` | 同上 | ゲート 1 種 | 同上 |
| `decimal.Decimal` | `DivisionByZero` | `InvalidOperation`（`DivisionUndefined`） | **ゲート同じ・文言別** | 例外 |
| NumPy float64（`/`） | `inf`（RuntimeWarning） | `nan`（RuntimeWarning） | **別の型** | `nan` → 戻らない |
| NumPy int64（`/`） | `inf`（RuntimeWarning） | `nan`（RuntimeWarning） | **別の型** | `nan` → 戻らない |
| NumPy int64（`//`） | `0`（RuntimeWarning） | `0`（RuntimeWarning） | 同じ型 | `0` → 戻らない |
| pandas Series（`/`） | `inf` | `nan` | **別の型**（警告も出ない） | `nan` → 戻らない |
| SQLite 3 | `NULL` | `NULL` | 同じ型 | `NULL` → 戻らない |
| JavaScript Number | `Infinity` | `NaN` | **別の型** | `NaN` → 戻らない |
| JavaScript BigInt | `RangeError: Division by zero` | `RangeError: Division by zero` | ゲート 1 種 | 例外で掛け算に届かない |
| Java int（`/`） | `ArithmeticException: / by zero` | 同上 | ゲート 1 種 | 例外 |
| Java double（`/`） | `Infinity` | `NaN` | **別の型** | `NaN` → 戻らない |
| Java `BigDecimal` | `ArithmeticException: Division by zero` | `ArithmeticException: Division undefined` | **ゲート同じ・文言別** | 例外 |
| .NET int（`/`） | `DivideByZeroException: 0 で除算しようとしました。` | 同上 | ゲート 1 種 | 例外 |
| .NET double（`/`） | `Infinity` | `NaN` | **別の型** | `NaN` → 戻らない |
| .NET decimal（`/`） | `DivideByZeroException: 0 で除算しようとしました。` | 同上 | ゲート 1 種 | 例外 |
| PHP int（`/`） | `DivisionByZeroError: Division by zero` | 同上 | ゲート 1 種 | 例外 |
| PHP float（`/`） | `DivisionByZeroError: Division by zero` | 同上 | ゲート 1 種 | 例外 |
| PHP `fdiv()` | `INF`（警告なし） | `NAN`（警告なし） | **別の型** | 使えない（`/` が門で届かない） |
| C int（`/`, `-O0`） | `STATUS_INTEGER_DIVIDE_BY_ZERO (0xC0000094)` でプロセスが死ぬ | `0` | **別の型** | 例外で掛け算に届かない |
| C double（`/`） | `inf` | `nan` | **別の型** | `nan` → 戻らない |
| C++ int（`/`, `-O0`） | 同上（`0xC0000094`） | `0` | **別の型** | 同上 |
| C++ double（`/`） | `inf` | `nan` | **別の型** | `nan` → 戻らない |
| C int（`/`, `-O2`） | `0` | `0` | 同じ型 | `0` → 戻らない |
| PostgreSQL int（`/`） | `ERROR: division by zero` | 同上 | ゲート 1 種 | 例外 |
| PostgreSQL float8（`/`） | `ERROR: division by zero` | 同上 | ゲート 1 種 | 例外 |
| MySQL int（`/`） | `NULL`（Warning 1365: Division by 0） | 同上 | 同じ型 | `NULL` → 戻らない |
| MySQL `DIV` | `NULL`（Warning 1365: Division by 0） | 同上 | 同じ型 | `NULL` → 戻らない |

表を読み下すと 12 点見える。

- **`(2÷0)×0 = 2` に戻った実行系は 0 個**。値を返した系は `nan` / `NULL` / `0` に潰れ、例外系は掛け算まで到達しない。
- **pandas は沈黙する**。NumPy が `RuntimeWarning` を出すところで、Series 同士の `/` は警告すら出さない（実測）。データ処理に 0 が紛れ込んでも音がしない。
- **NumPy の整数 floor 除算 `//` は警告だけ出して `0` を返す**。`np.array([2,3,4]) // np.array([0,1,0])` → `[0 3 0]`、掛け戻しても `[0 3 0]`。この `0` は商が存在しないときの埋め値であって、`0⁻¹ = 0` を持つ環を意図して載せている意味はない。書けるのは**出力の形が一致する**ところまでである。
- **Java の `BigDecimal` は CPython の `Decimal` とまったく同じ割れ方をする**。`Division by zero` と `Division undefined` の 2 文言を同じ例外クラスから出し分けている。1 実装の偶然ではなく、**「0 で割った」と「0 を 0 で割った」を分ける直感は移植される**らしい。
- **.NET は int と decimal で同じ 1 文言**（`0 で除算しようとしました。`）で、Python の Decimal とは逆に割れていない。同じ「十進の厳密数」でも、門の粒度は実装の判断である。
- **PHP は型を問わず `/` が門で、IEEE の無限大が欲しいときだけ `fdiv()` を呼ぶ**。言語自身が「門を回す公式の経路」を持っている例は、測った 10 系統ではここだけだった（C は門を持たないので回しようがない）。
- **C には門が無い**。`1÷0` は機械語の割り算命令に直結して実行時に `STATUS_INTEGER_DIVIDE_BY_ZERO (0xC0000094)` を投げ、プロセスが丸ごと死ぬ。ところが**同じ型の `0÷0` は死なずに `0` を返す**——gcc は `-O0` でも `0 / x` を `0` に畳んで命令を発行しない（アセンブリは `movl $0, %eax`、`idiv` 無し・実測）。**同じ `/` の中で片方は死んで片方は黙る**実行系は、測った 10 系統ではここだけだった。
- **`-O2` は `1÷0` まで `0` に畳む**（例外すら出ない・実測）。規格が「保証しない」と書いた式は、コンパイラが都合のいい値へ作り替えられる。逆に**ソースに定数で書いた `1/0` は `-O2` で不正命令 `STATUS_ILLEGAL_INSTRUCTION (0xC000001D)` に化ける**ので、門の位置だけでなく死に方まで最適化に依存する。
- **`INT_MIN ÷ -1` は 0 除算ではなく `STATUS_INTEGER_OVERFLOW (0xC0000095)` で止まる**。同じ割り算命令でも別のゲートに届く。
- **C++ は測った全セルで C と一致した**（同じフロントエンドなので当然ではある）。違うのは書き方を変えたときで、`constexpr int kDiv = 1 / 0;` は**ビルドが止まる**（`error: division by zero is not a constant expression`）。同じ g++ の普通の文では警告だけ通る。
- **PostgreSQL は型を問わず 1 文言で塞ぐ**。int も float8 も `ERROR: division by zero` の実行時エラーで、`0÷0` との文言差も無い（ゲート 1 種）。IEEE の特殊元は**リテラルでしか入れられない**（`'Infinity'::float8`）。`0÷0` で作れないのはもちろん、`1÷0` の代わりに無限大を生やす経路が無い。
- **MySQL は `SELECT` なら `NULL` を返し、警告を添える**（Warning 1365: Division by 0）。整数も `DIV` も同じ 1 種の型に落ちる（`clear` の型なし版）。ただし同じ式でも `INSERT` では `sql_mode` の `ERROR_FOR_DIVISION_BY_ZERO` が効いて `ERROR 1365 (22012): Division by 0` で止まる（既定 sql_mode で実測）。「`SELECT` の結果」と「表に入れるとき」で挙動が変わる。

## 門が立つのは実行前か実行時か

上の表は全部「実行した結果」だが、ソースに `1 / 0` と**定数で書いた**ときに止まる言語がある。8 系統に同じ 1 行を通してみた。

| 系統 | 定数 `1 / 0` | 定数 `1.0 / 0.0` |
|---|---|---|
| CPython | 通る（実行時に `ZeroDivisionError`） | 通る（同上） |
| JavaScript | 通る（`Infinity` になる） | 通る |
| Java | `javac` が通る（実行時に `ArithmeticException`） | 通る |
| PHP | `php -l` が通る（実行時に `DivisionByZeroError`） | 通る |
| .NET (C#) | **`error CS0020: 定数 0 による除算です。` でビルドが止まる** | **通る（`∞` に畳まれる）** |
| C (gcc) | 通る（`[-Wdiv-by-zero]` の警告だけ。実行すると `-O0` は `0xC0000094`、`-O2` は `0xC000001D`） | 通る（警告も出ず、実行時に `inf`） |
| C++ (g++) 普通の文 | 通る（同上の警告） | — |
| C++ (g++) `constexpr` | **`error: division by zero is not a constant expression` でビルドが止まる** | — |

測った範囲で実行前に止めるのは C# と、C++ の定数式を書いたときだけだった。しかも C# は**整数の定数しか止めず、浮動小数の定数は `∞` に畳む**——同じ言語の中で型によって門の位置が違う。GCC も同じで、**整数の定数は警告、`constexpr` の中はエラー、浮動小数の定数は無警告で `inf`** と、書き方 3 通りに 3 つの反応を返す。

これは「安全そうに見えて、実は門の位置が言語ごとにバラバラ」という話の続きで、`0 ÷ 0` を書く前に効いてくる。移植やリファクタのとき、**コンパイルが通ることと意味が決まることは別**だと分かっていれば、`1.0/0.0` を定数で書いた瞬間に型ごとに意味が変わるのを疑える。

## 分断の軸は「0 で割ったか」より「分子も 0 だったか」

NumPy・pandas・JavaScript の 3 系では、**同じ実行系の中にいるのに `a÷0` と `0÷0` が別の型に乗る**。

```python
q1 = np.float64(1) / np.float64(0)  # RuntimeWarning: divide by zero encountered in scalar divide
q2 = np.float64(0) / np.float64(0)  # RuntimeWarning: invalid value encountered in scalar divide
print(repr(q1), repr(q2))
# np.float64(inf) np.float64(nan)
```

`inf` は大きさが発散した値のたぐいで、`nan` は値そのものを捨てる状態。この 2 つは性質が違う。吸収性を 1 歩ずつ測ると次のとおりになった。

```
float inf: +1 → inf / ×0 → nan / x == x → True
float nan: +1 → nan / ×0 → nan / x == x → False
numpy int64 ( // ) の 0: +1 → 1 / ×0 → 0 / x == x → True
NULL (sqlite): +1 → NULL / ×0 → NULL / x == x → NULL
NaN (javascript): +1 → NaN / ×0 → NaN / x == x → false
Infinity (PostgreSQL float8): +1 → Infinity / ×0 → NaN / x == x → t
```

`NaN === NaN` が `false`、SQLite の `NULL = NULL` は真にならず `NULL`。つまり値を捨てるだけでなく**等値の軸まで失う**ので、`if x == 0:` のような分岐が特殊元を拾えない。後段のフィルタや結合キーで黙って取りこぼす。PostgreSQL の `NaN` は逆で、自分自身と等しい（`t`）——同じ「非数」でも比較の答えが実装で反転する。

`division_runtime_probe.py` は同じセクションにもう 1 例出す。NumPy の `//` が返す `0` だけで、この列で唯一 `+1 → 1` になる。**他の 5 つが後続演算を呑むのに対して、これはただの数である**。だから「`0` を返すから安全」とは言えない（上の表で元の `2` に戻らないのもこの列）。

その一方で、CPython も Decimal も SQLite も `a÷0` と `0÷0` を同じ型にまとめている。この差は、実装側が場合分けを書いたかどうかの話ではないか（機構は未追跡）。NumPy は IEEE 754 の結果を配列にそのまま載せるため 2 通りに分かれ、CPython は 1 個の例外で塞ぐ方を選んでいる。Decimal は真ん中で、同じ例外階層のうち**メッセージだけを 2 通りに分けている**（`DivisionByZero` と `DivisionUndefined`）。型が分かれる手前の状態である。

実務的な帰結は単純で、`fillna` や埋め値を当てる前に、**自分の系が `a÷0` と `0÷0` を区別しているかを確認する**必要がある。区別している系で `inf` と `nan` を同じ扱いにすると、意味の違う 2 群を 1 つに潰す。

## 脱出経路は元を返していない。埋めているだけ

0 で割ると困るので、割らなかったことにする書き方が広くある。どこに埋まるかを数えた。

| 経路 | 着地 | 0 を選んでいる | 元の `a`（= 2）が戻る |
|---|---|---|---|
| Python `try / except ZeroDivisionError: return 0` | `0` | はい | いいえ |
| Python `(2 / 0) if b else None` | `None` | いいえ | いいえ |
| NumPy `errstate` + `np.where(b != 0, q, nan)` | `nan` | いいえ | いいえ |
| NumPy ↑ + `np.nan_to_num` | `0.0` | はい | いいえ |
| SQLite `SELECT a / NULLIF(b, 0)` | `NULL` | いいえ | いいえ |
| SQLite `SELECT IFNULL(a / NULLIF(b, 0), 0)` | `0` | はい | いいえ |
| SQLite `CASE WHEN b = 0 THEN 0 ELSE a / b END` | `0` | はい | いいえ |
| PHP `fdiv(1, 0)` | `INF` | いいえ | いいえ |
| Java `int` をやめて `double` で割る | `Infinity` | いいえ | いいえ |
| C `b ? a / b : 0`（自分で分岐を書く） | `0` | はい | いいえ |
| PostgreSQL `COALESCE(a / NULLIF(b, 0), 0)` | `0` | はい | いいえ |
| MySQL `IFNULL(a / NULLIF(b, 0), 0)` | `0.0000` | はい | いいえ |

SQL の `IFNULL(a / NULLIF(b, 0), 0)` は定石としてそのまま書かれる形だ。`a = 2, b = 0` の行を作って測ると:

```
select a/b                                        -> [(None,)]
select a/NULLIF(b,0)                              -> [(None,)]
select ifnull(a/NULLIF(b,0), 0)                   -> [(0,)]
select case when b=0 then 0 else a/b end          -> [(0,)]
select null = null                                -> [(None,)]
```

**埋め値に 0 を選ぶ経路が 7 つ揃った**。だが元の `a` に着いた行は 0 個である。2 を入れて 0 か NULL が出てくるので、これは復元ではなく回避。分母が 0 のときに「その行の値はいくらなのか」を、実装は答えとして持っていない。

PHP の `fdiv` と Java の型乗り換えは、例外を避ける公式の書き方で、着地は埋め値ではなく IEEE の特殊元になっている。それでも `2` は戻らない——**門を回しても代表元は手に入らない**という点では、上の 5 経路と同じ側に立つ。

もう 1 つ、`np.nan_to_num` は単品では 0 に着かない。既定は `inf` を float の最大値に潰す。

```python
q = np.array([2., 3., 4.]) / np.array([0., 1., 0.])  # RuntimeWarning
print(np.nan_to_num(q))
# [1.79769313e+308 3.00000000e+000 1.79769313e+308]
```

`0.0` に落としたいなら、上の表の経路のように `np.where` で `inf` を先に `nan` へ退避してから `nan_to_num` を掛ける（`filled` → `[nan 3. nan]`、`nan_to_num(filled)` → `[0. 3. 0.]`、実測）。`posinf` / `neginf` の引数で直接潰す手もあるが、そのときは「`inf` を 0 と同じ穴に落としている」ことをコメントに残したい。

## 代表元を持つ `divide` を書くと、戻る

「実装は元の `a` を返さない」なら、**割り算を数に評価せず商のまま保持**するとどうなるか試した。分母を真の 0 にしないよう微小量に置き換えて式を生かし続ける方法である。

```python
from division_representative import divide, observe

q = divide(2, 0)
print(repr(q))               # (2 + 1*t^1)/(1*t^1)
print(observe(q))            # 観測不能
print(observe(q.times(0)))   # 2  ← 戻る
```

実測:

```
observe(divide(2,0)) = 観測不能
times(0) = 2
repr = (2 + 1*t^1)/(1*t^1)
0÷0 -> 1 | ×0 -> 0
restore_each([2.0, 3.0, 4.0], [0.0, 1.0, 0.0])
  -> [('観測不能', '2'), ('3', '3'), ('観測不能', '4')]
```

配列で素の実装と並べると差がそのまま出る。`[2.0, 3.0, 4.0] ÷ [0.0, 1.0, 0.0]` について、

- 素の NumPy: 商 `[inf  3. inf]` → 掛け戻し `[nan  3. nan]`
- 代表元を持つ方: 商「観測不能 / `3` / 観測不能」→ 掛け戻し `2 / 3 / 4`（全要素が元の数）

ただし代価が 3 つある。隠さない。

- **`÷0` した瞬間に数を返さない**。`observe()` は文字列 `観測不能` を返し、`float(q)` は `Unobservable: 両標本が有限極限を持たない（対称平均だけでは有限に出る）` で例外になる（実測）。下流が `float` や `float64` 配列を要求する場所では使えない。埋め値を返す慣用句より誠実だが、実用性は低い。
- **`0÷0 = 1` は割り当てた規約の帰結**で、真の商を主張したものではない。上の実測に出る `1` は、0 の代わりに立てた変数が約分された結果である。
- **float は厳密な二進値に寄せている**。`divide(0.1, 0)` は元 `(3602879701896397/36028797018963968 + 1*t^1)/(1*t^1)` として乗り、掛け戻すと `3602879701896397/36028797018963968` で戻る（`division_representative.py` の末尾の例）。同じ 0.1 でも `Decimal("0.1")` を載せた方は `1/10` に着くので、表示で見たいならそちらを載せる。いずれにせよ丸め誤差が消えた話ではない。

つまり本記事の実用的な結論は前半側にある。**0 で割る式は「どの値が埋まるか」を先に決めて書く**ほうが、後で商を保持する層を足すより安い。分母が 0 になる理由（欠損・未集計・母数 0）を業務側で知っていることも多い。

## 何が分かっていないか

- **バージョン依存**：この記事の数値は上記の版で 1 回測ったもの。NumPy の警告文言や pandas の `inf` 挙動はバージョン間で変わる余地があるが、他版では測っていない。
- **C 層の挙動**：浮動小数の 0 除算が IEEE 754 の結果に従うのは知られているとおり。NumPy の `//` がどの経路を経て `0` に着くかは C 実装を追わず、出力だけ見た。整数の 0 除算が規格上「未定義動作」である話は今回 C を直接測ったので、**動作ではなく保証の話**として確認できた（同じソースが `-O0` では `0xC0000094`、`-O2` では `0xC000001D`、変数経由では `0` に着地した）。
- **未実施の言語**：Excel の数式は測っていない（手元に Excel が無い）。C / C++ は手元に MSYS2 の GCC 16.2.0 しかなかったので、**Clang・MSVC では数え直していない**（未定義動作なので実装ごとに違うのが当然で、`-O2` の `1÷0 = 0` も同じ理由で版依存になりうる）。.NET は Framework 4.0 同梱の `csc.exe` でしか測っていないので、他の .NET 版では数え直していない（例外メッセージや `∞` の文字列表現は版で変わりうる）。PostgreSQL / MySQL は 17.6 と 8.4.5 の 1 版ずつだけで、他の版・設定は測っていない。MySQL の `INSERT` がエラーになるのは既定 `sql_mode` の話なので、`ERROR_FOR_DIVISION_BY_ZERO` を外したときは測っていない（`SELECT` は `sql_mode` に関係なく警告付き `NULL` だった）。
- **等値・順序の軸**：`inf` / `nan` / `NULL` の自己同値は端だけ見た。ソート安定性や `groupby` のキー結合でどこが欠けるかは数えていない。
- **先行資料**：同じ 12 系統 30 行を同じ表にまとめた先行記事があるかは検索していない。重複の可能性は残る。
- **代数系との距離**：出力形が別の系と一致する、という記述にとどめて、「その系を実装している」主張はしていない。同じディレクトリの検証（`python -m pytest -q` → 387 passed / 15,328 subtests）は標本範囲の照合であって証明ではない。

再現にはこのリポジトリのルートディレクトリで 2 つの実行系 probe を走らせる（Git Bash）。`division_runtime_probe.py` は JDK（`java`）、.NET Framework の `csc.exe`、`php`、MinGW の `gcc` / `g++` が無い環境では該当行を「未実施」にして他を続ける。PostgreSQL と MySQL はポータブル版の bin を `C:/tmp_build/pgsql/bin` と `C:/tmp_build/mysql-8.4.5-winx64/bin` に置いた環境（または `ZERO_POSTGRES_BIN` / `ZERO_MYSQL_BIN` で指定）でだけ測り、サーバーが無ければ「未実施」になる。

```bash
PYTHONIOENCODING=utf-8 python division_runtime_probe.py
PYTHONIOENCODING=utf-8 python division_representative.py
```
