# algebra_of_zero — 0で割る8つの答え方を同じ二式で並べる

「6÷3=2 は保ったまま 0÷0=1 を言いたい」という要求を、**既存の代数体系5つと自前2つ、
それに外部の約定1つ（Lean 4 の Mathlib）** に加えて同じ形で投げた検証の置き場です。
物理や数学の新結果ではなく、**借りた体系で何が起きて何が落ちるかの
整理**として読んでください。

## 出自（2026-12-20 移設／2026-12-23 独立リポジトリ化）

- 元は個人ワークスペースの `fortune_ledger`（旧フォルダ名 `math_engine`／表示名「数理エンジン」）の
  `tools/` と `hypotheses/` に同居していた。原典と照合できる代数検証と、AI の出現回数を数える
  自己申告型の調査を同じ棚に置かない方針に移したため、この 4 点だけを切り出した。
  - `tools/zero_division_two_hints.py` → `zero_division_two_hints.py`
  - `tools/calculator_zero_toy.py` → `calculator_zero_toy.py`
  - `hypotheses/2026-11-30-zero-box-theory.md` → `hypotheses/zero-box.md`
  - `Labs/blackhole_sim/division_systems.py` → `division_systems.py`（集約）
- 移設前の検証の履歴は `fortune_ledger` 側のコミット `0e90410…481321e` に残る。
- 動機側（金運電卓・数字人格）の記録は移設元に置く。ここでは**動機の正しさではなく
  演算の振る舞いだけ**を扱う。
- 公開先は [cocoa3j21/algebra-of-zero](https://github.com/cocoa3j21/algebra-of-zero)（`main`）。

## 八体系

| 系 | 借りた元 | 0 の逆元の扱い |
|---|---|---|
| **Q₀** involutive meadow | Bergstra & Ponse, arXiv:1406.6878v4 Table 1 | `0⁻¹=0`（総定義） |
| **Mathlib `GroupWithZero`** | Lean 4 の Mathlib、`Mathlib.Algebra.GroupWithZero.Defs`（`Field` はこれを extends する） | member の `inv_zero : 0⁻¹ = 0`（仮定なし）＋`div_eq_mul_inv`。`a / 0 = 0` は定理 |
| **Q_a** common meadow | 同 Table 2 | `0⁻¹=a`（追加値、+·−⁻¹ に伝播） |
| **wheels** `⊙_S Q` | Carlström, *Wheels – On Division by Zero*, LMCS 14(1):143–184 (2004) | 元は分数の組 `[x,y]`、`/[x,y]=[y,x]` |
| **transreal** `Rᵀ` | Anderson, Völker & Adams, *Perspex Machine VIII*, Proc. SPIE 6499 (2007) | `0⁻¹=∞` [A20]、`0÷0=Φ`（§4 の `Φ = k/0 (k=0)`） |
| **Q(t)** 共有揺らぎ | 本モデル（表示 a を `a+t` の有理関数状態として保持） | 表示0は非零元 t。最後だけ観測 |
| **`*ℝ` + sh** の限定モデル | standard part を有理係数の有理関数で模した対照（超実数全体・超積・移行原理は構成しない） | **0 で割れない**（台が体）。`sh(ε÷ε)=1` は 0 でない無限小の話 |
| **clear** 盤面全消し | 吸収状態へ送る対照（自前、C/AC ボタンとは異なる） | 値を作らず**盤面を捨てる**（後続演算に伝播） |

transreal の公理・定理番号は原典 PDF を直接読んで引いた（OA 版は Zenodo record 810883 の
`PerspexMachineVIII.pdf`、13 ページ）。`Φ` は Ginger 実装文書の `𝜱` と同じ元で、
「transreal は `0/0=Φ`」という以前のメモ書きは原典 §4 と一致していた。

## 実測（`python division_systems.py` の出力と一致）

| 性質 | Q₀ | Mathlib `GroupWithZero` | Q_a | wheels | transreal | Q(t) | `*ℝ`+sh | clear |
|---|---|---|---|---|---|---|---|---|
| `6÷3` | 2 | 2 | 2 | `[6,3]` = 2 | 2 | 観測 2 | 2 | 2 |
| `0÷0` | 0 | 0 | a | ⊥ = `[0,0]` | **Φ** | **1** | 元を作らない | 盤面消去 |
| `1÷0` | 0 | 0 | a | ∞ = `[1,0]` | ∞ | 観測拒否 | 元を作らない | 盤面消去 |
| `(2×0)÷0` | 0 | 0 | a | ⊥ | Φ | 2 | 元を作らない | 盤面消去 |
| `b≠0` の逆演算 | 厳密成立 | 厳密成立 | 厳密成立 | 厳密成立 | 厳密成立¹ | 厳密成立 | 厳密成立 | 厳密成立 |
| 0 の代表元 x で `(a·x)÷x` | 0 で 0/2 | 0 で 0/2 | 0 で 0/2 | 0 で 0/2 | 0 で 0/2 | **t で 2/2** | **ε で 2/2** | 0 で 0/2 |
| `0·x=0` が壊れる元 | なし | なし | `a` | `⊥` と `∞` | `∞`, `−∞`, `Φ` | なし | **なし** | なし |
| `0÷0=1` を立てるには | 系を自明化 | **自明化が閉じている**（`exists_pair_ne` を要求） | 追加値 a を 1 と同一視 → 自明化 | S に 0 を入れる → 自明 wheel | Φ を 1 と同一視 → 自明化 | 分子と分母に同じ揺らぎ t を共有させる規約 | 0 を**0 でない無限小 ε**に差し替える（`ε÷ε=1`） | 消えた盤面を復活させる別 sort |

¹ 標本の `b` は有理数だけ。`b` を `∞` や `Φ` に選ぶと `(a÷b)×b = Φ` に潰れる
（[A15] `Φ×a=Φ` の吸収）。`b≠0` という条件では無限大を除外できない。
**同じ穴は台の内側にもある**：台が体でないと `b≠0` でも割れない元が残る（`Z/6` の `2÷2` は 2 解）。
上の行はすべて「台が体」を前提にしている——「## 台を体から落すと」節で測った。

**読み方**：八体系すべてで `6÷3=2` は成り立つ。真のゼロ元どうしの `0÷0` は 1 にならず、
Q(t) 列の表示 `0÷0=1` だけは真のゼロでなく `t÷t` を計算している。
値を立てる**先頭四系（Q₀・Mathlib・Q_a・wheels）は `0÷0=1` のために系を潰す**必要がある。潰さずに 1 を返すのは Q(t) だけだが、それは

1. 分子と分母に**同じ揺らぎ t を共有させる**規約
2. 極をもつ状態を**観測から外す**規約（`1÷0` の対称平均は 0 に有限で出る。採用しないのは別規約）

を代価として払った結果であり、**規約なしに得られた値ではない**。

**値を立てない二系が増えた**：`*ℝ`+sh は台が体なので 0 割りが元を作らず、clear は盤面を捨てる。
どちらも「0÷0 に何を返すか」を回避する代わりに別のものを払う——sh は**無限小を 0 に潰す**
（`sh(0·ε)=sh(1·ε)=sh(2·ε)=0`、`ε÷ε` の主部だけ 1。`sh` の核が無限小全体）、clear は
**後続の計算ごと捨てる**（`+3=` が続かない）。電卓の実測（第四・第五の節）は
clear でも sh でもなく「入力を塞いで 0 に着地させる」第三の形だった。

**Mathlib 列は Q₀ 列と同じ地点に着く**：`build_matrix()` の 12 セルを機械突合すると差分は注記列の
1 本だけで、値を出すセル（`6÷3` / `0÷0` / `1÷0` / `(2×0)÷0` / `b≠0` の逆演算 / 代表元の復元率 /
`0·x=0` が壊れる元）はすべて一致した（2026-12-22 実測）。条文が生えているのは `Field` ではなく
`GroupWithZero` の層で（`Field` はこれを extends する）、`inv_zero : 0⁻¹ = 0` は仮定なしの
typeclass member、`a * a⁻¹ = 1` は同じ層で **`a ≠ 0` 付きの member** として並んでいる
（導出の途中で落ちるのではなく、系を選ぶ段階で無条件に書けない）。クラス説明の原文は
「a monoid with zero element (distinct from `1`) … and the inverse of `0` must be `0`」で、
規約であることを Mathlib 自身が明文化している。`Basic.lean` の Implementation notes も
「As is usual in mathlib, we extend the inverse function to the zero element, and require
`0⁻¹ = 0`.」で、総除算はライブラリ共通の**慣例**だと書かれている。だから **本ラボの
(i) 反転できる／(ii) 掛けると戻るの分離を外部の系が公式に自認している**
ことになる。ただし Mathlib が 0 で手放すのは (ii) の「1 に戻す」形だけで、
`div_zero : a / 0 = 0` と `a * a * a⁻¹ = a` / `a * a⁻¹ * a = a` / `a⁻¹ * a * a = a` は
**仮定なしの定理**（ソースコードの証明は 4 つとも `by_cases h : a = 0` して 0 側を `inv_zero` と
`mul_zero` に落とし、コメントは「whether or not `a` is zero」）。同じ形の
`a * b * b⁻¹ = a`（Defs L256）と割り算を含む一般形 `a * b⁻¹ * b = a` ＝ `a / b * b = a`
（Basic L362 の `inv_mul_cancel_right₀`）は `b ≠ 0` を要求して外せない。一方 **同じ元を 2 回使う
形は無条件**で、`a * a / a = a`（L440）と `a / a * a = a`（L445）が定理として並ぶ。
`div_zero` の証明に至っては `rw [div_eq_mul_inv, inv_zero, mul_zero]` の 3 手。つまり Mathlib は (ii) を
「掛けた元に戻す」形に弱め、**引数が 1 本に縮む式だけ**を 0 でも保つ形で実装している（2026-12-23、commit 5159a47）。
ただし `GroupWithZero` は `Nontrivial` を extends している
（`exists_pair_ne : ∃ x y, x ≠ y`）。だから Q₀ 列が「系を自明化すれば届く」と
書いた唯一の先が、Mathlib では `Field` より手前の層で最初から閉じている。

**この分離は Mathlib 固有でないと 4 系のソースコードで確認した**（2026-12-23）。Isabelle/HOL master は
`src/HOL/Fields.thy:68-72` の `class division_ring` の `assumes` に `inverse_zero [simp]: "inverse 0 = 0"`
（仮定なし）と `a ≠ 0` 付きの `left_inverse` / `right_inverse` を並べ、`divide_inverse: "a / b = a * inverse b"`
まで公理に載せている。Coq/Rocq V8.20.0 は `theories/Reals/Rdefinitions.v:196-209` の `Rinv` が
`Req_appart_dec` で 0 を `R0` に落とす**定義**（コメント原文 `/ 0 is undefined, we take 0 arbitrarily`）で、
`Rinv_l` / `Rinv_r` だけが `r <> 0` 付き。mathcomp 2.6.0 の `divalg.v` は `invr0 : 0^-1 = 0` を**導出 lemma**
（L249）に置き、`invrK`（L213）は無条件、factory `ComNzRing_isField`（L751-755）は `mulVf`（`x != 0` 付き）と
`invr0` を明示データで要求する。Lean 3 の `group_with_zero/defs.lean:168-190` は member 名・型・仮定まで
Lean 4 と一致。→ 可除性を total な関数に載せる系は 4 つとも同じ割り方をしていて、違うのは**値を立てる位置が
公理か、定義・lemma か**だけだ（詳細と未追跡の範囲は [`hypotheses/zero-box.md`](hypotheses/zero-box.md) の
「総除算の層は 4 系のソースコードに同じ形で写る」節）。

transreal は `0÷0` を規約なしに `Φ` へ決める（§4 の `Φ = k/0 (k=0)`）。ただし原典が
[T19]/[T28] で `0 ≠ Φ` と `1 ≠ Φ` を機械検証しているとおり **Φ は 1 ではない**し、
`(2×0)÷0` も Φ に潰れるので逆演算は回復しない。wheels の `⊥` と同じ立場で、
「割った結果を別元として立てる」型である。原典 §4 の注（nullity behaves like the object
bottom in some algebras）もこれを認めているが、同時に bottom と同一ではないと断っている。

## どの系より前にある判定：`b·x=a` の解集合

割算を「`b` に掛けて `a` に戻る数」と読み直すと、**台 Q 上では 8 系のどの規約にも従わない
3 分類**ができる。`python division_systems.py` の `equation_solution_sets()` がこれを出す。

| 式 | 解集合 | Q₀ | Q_a | wheels | transreal | Q(t) | sh | clear | 実電卓（2026-12-20 実測） |
|---|---|---|---|---|---|---|---|---|---|
| `6÷3` | 一意 | 満たす | 満たす | 満たす | 満たす | 満たす | 満たす | 満たす | `2` |
| `0÷3` | 一意 | 満たす | 満たす | 満たす | 満たす | 満たす | 満たす | 満たす | `0` |
| `3÷0` | **空** | 満たさない | 満たさない | 満たさない | 満たさない | 満たす¹ | 値を返さない | 満たさない | 0 で割ることはできません |
| `0÷0` | **全域** | 満たす | 満たさない | 満たさない | 満たさない | 満たす | 値を返さない | 満たさない | 結果が定義されていません |

「満たす」は**その系が返した値 `v` を、その系自身の乗法で `b·v=a` に代入**して実測した
（`returned_value_solves_equation`）。比較は型の等値。wheels の交差積同値は `⊥` と `0` を
潰さない（`Wheel.of(0).divide(Wheel.of(0)) != Wheel.of(0)`）ので、この列は読める。

**読み方**：値を立てた四系は**解集合が空のセルで例外なく嘘をつく**（`0·0=0≠3`、
`0·∞=Φ≠3`、`0·a=a≠3`）。`0÷0` の全域セルでも Q_a・wheels・transreal は解でない値を返すので
**二回嘘をつく**。解を返しているのは Q₀（`0` を選んだ）と Q(t)（`1` を選んだ）だけ。

**新 2 系は壊れ方が別列**：sh は `3÷0` で `ValueError` を投げて**表に値を出さない**（台が体なので
元が無い）。clear は盤面消去を返すがそれは数ではないので「解でない数を出す」嘘にはならず
**失格**で止まる（`0÷0` も同じ）。空セルで嘘をつくかは値を立てる系の属性で、値を立てない 2 系は
この列に入らない。

¹ Q(t) の `3÷0` は商 `(3+t)/t` を**観測できない**。0 を掛けると `3+t` に厳密に戻って初めて
読めるので、これは「値を立てて満たした」ではなく「状態を保つ限り壊れない」の方の成立。

**電卓の 2 種の文言は、この空/全域の区別と 4/4 で一致する**（`6÷3`・`0÷3` は計算結果を返す）。
Windows 電卓は値でも盤面リセットでもない **第三の sort（原因つきのメッセージ）** を返していて、
その原因の分け方が解集合の基数そのものになっている。細部は
[`hypotheses/zero-box.md`](hypotheses/zero-box.md) の「実電卓のゼロ除算挙動」。

ただし電卓の場合、そのメッセージは**値ではなく入力の状態**だった（演算子もメモリ操作も
`disabled` になり、`=` を押し直すと 0 に着地して計算が続く）。同じ軸で値を立てた Q₀ も
`x÷0=0` なので、**電卓は押し直すと Q₀ になる**。この 4 方式（吸収／全消し／値の棄却／入力ゲート）
を同じ 13 経路で並べた toy が [`calculator_zero_toy.py`](calculator_zero_toy.py) の
`GateCalculator` と `gate_walkthrough()`（テスト 36 件で実測値を固定）。

## ゲートは原因を問わない：電卓の第三の文言

`3÷0` と `0÷0` を 2 種の文言で分ける電卓は、**割算以外の壊れ方では別の文言**を出す。`9` の 2 乗を
6 回押すと `e+255 → e+1023 → e+2047 → e+4095 → e+8191` を経て **`オーバーフロー`** になる
（2026-12-20 実機実測）。このとき `MemRecall` と `plusButton` は `disabled`、`=` を押し直すと
表示 **0**・演算子復活で `5 + 2 =` → `7` が続く——**ゼロ除算ゲートと同一の状態機械**だった。

解集合が空か全域かは**方程式の軸**、値が台に載らないのは**表現域の軸**で、代数としては別々の失敗。
電卓はそれをゲート 1 個に乗せて文言だけ増やしている。toy も `decimal_exponent()` → `_gate()` で
同じ `self.gate` スロットに書く（閾値は玩具値、実測表は
[`hypotheses/zero-box.md`](hypotheses/zero-box.md) の「第三の文言」節）。

## 電卓は三通りに壊れる：台は 10 進厳密、入力は黙って 16 桁

`1÷3` を `×3,000,000` すると **`1,000,000` ちょうど**、`9999999999999999 × 10` は
**`9.999999999999999e+16`**（二進 `double` なら `2^53 = 9.007e15` を越えた瞬間 `1.e+17` に飛ぶ）。
`0.1+0.2−0.3` も `1÷3×3−1` も **`0`**。つまり電卓の台は **10 進の厳密有理**で、丸めた残差は
内部に無い。ソースコード側でも `src/CalcManager/Ratpack/ratpak.h` の `BASEX = 0x80000000` /
`BASEXPWR = 31L`（2 進 31 ビット digit の多倍長有理）と合い、表示だけ 16〜17 桁に丸めている。

そのうえで壊れ方は**三通り**に分かれた（2026-12-20 実機実測）。

| 壊れ方 | 電卓の扱い | 値を立てる系なら |
|---|---|---|
| `3÷0`（解が無い）／`0÷0`（解が多すぎる） | **ゲート**：別々の文言＋演算子 `disabled` | transreal `∞`/`Φ`、wheels `∞`/`⊥` |
| `e+8191` の 2 乗＝**一意だが台に載らない** | **ゲート**：第三の文言 `オーバーフロー` | 0 割りと**同じ `∞`** に潰れる |
| 入力の 17 桁目＝**台の外の入力** | **何も言わず 16 桁で切る** | 表現できない（入力は台の内側を仮定する） |

`1` + `0` を 17 回打っても表示は `1,000,000,000,000,000`（18 桁目も無効）で、`disabled` は立たない。
**失敗 1 件につき 1 機構ではなく、ゲートに載らないものは黙って丸めている**のが電卓の設計だった。

toy 側も同じ 3 軸を持てる：`MAX_INPUT_DIGITS`（桁打ち切り＝ログのみ）、`MAX_DECIMAL_EXPONENT`
（溢れ＝ゲート）、`GateCalculator(integer_only=True)`（台を `Z` に削る）。`Z` 台では `3÷2` が
**一意なのに** `NOT_IN_BASE` ゲートに着地して `=` で 0 に脱出するが、`0÷0` は依然
「結果が定義されていません」＝**解集合の軸が台の軸より先に検査される**。実測表と transreal との
対比（値の側で潰すか入力の側で潰すかの逆向き）は
[`hypotheses/zero-box.md`](hypotheses/zero-box.md) の「台の実測」節。

## 台を Q から拡げると何が動くか

原典 §2.2 は台を実数 `R` にする。ここでは厳密さを保つため **Q(√2)**（`a+b√2` の可算な代数的部分体）で測った。`float` は 0 判定と符号判定を汚すので台に使わない（[A23]/[A24] は `a>0` を引く）。

| 台 | 表の 8 セル | `6÷3` | 無理数を除数にした逆演算 |
|---|---|---|---|
| `Q` | 基準 | 2 | — |
| `Q(√2)` | **差分ゼロ** | 2 | `3÷√2 = (3/2)√2`、×√2 で 3 に厳密に戻る |
| `Z`（体でない） | 試した 7 式のうち 4 式が閉じない | 計算不能（`1/3` が台に無い） | — |

**読み方**：台を拡げてもセルは動かない。transreal が要求するのは「台が R であること」ではなく**台が体であること**で、`Z` に落とした瞬間に 6÷3 ですら [A17] を通せない。逆に 0 に関するセル（`0÷0=Φ`・`1÷0=∞`・`(2×0)÷0=Φ`・`0·x=0` の壊れる元）は台の元を必要としないので、`Z` 台でも同じ値が出る — `0⁻¹=∞` は台の外に出るが、それは transreal が自分で立てた元だから。

`R` である必然性はこの表の外にある。極限・順序の完備性・超越関数（*Perspex Machine IX*）は Q でも Q(√2) でも測れない。台は `transreal_cells(field)` と `transreal_closure(field, pairs)` で差し替えられる。

## 台を体から落すと「0 でない」は 3 条件に割れる

`b≠0` という条件は 1 つの要求のように見えるが、**元ごとに 3 別の性質**に割れる。`python ring_probe.py` が可算な環を全列挙して、この 3 性質がどこで一致しどこで分離するかを実測する（2026-12-20）。

- **0 でない**：`b ≠ 0`
- **取消可能**：`b·x=0` が `x=0` 以外に解を持たない（掛けた後に区別が消えない）
- **単元**：`b·x=1` が台の中に解を持つ（掛けて `1` に戻せる＝いつでも割って元に戻れる）

| 台 | 元数 | 0 でない | 取消可能 | 単元 | nonzero=cancel | cancel=unit |
|---|---|---|---|---|---|---|
| `Z`（`-4..4`） | 9 | 8 | 8 | **2** | **True** | **False** |
| `Z/5`（体） | 5 | 4 | 4 | 4 | True | True |
| `Z/4` | 4 | 3 | 2 | 2 | **False** | True |
| `Z/6` | 6 | 5 | 2 | 2 | **False** | True |
| `Z/8` | 8 | 7 | 4 | 4 | **False** | True |
| `Z/3[ε]/(ε²)` | 9 | 8 | 6 | 6 | **False** | True |
| `Z/4[ε]/(ε²)` | 16 | 15 | 8 | 8 | **False** | True |

**読み方**：

- **0 が取消可能側に回ることは全台で無い**（`zero_is_cancellative` は全台 False）。0 を除外するのは論理の必然で、規約の選択ではない。
- **`Z` では「0 でない ⟺ 取消可能」が成立する**。この台にかぎると「0 以外なら割ってよい」は正しい。ただし壊れる 32 組が全部**単元でないこと**由来（`1÷2` が解 0 個）で、**取消可能でも割れるとは限らない**。
- **`Z/n`（合成数）では逆に「0 でない」が先に壊れる**。零因子が残り、`Z/6` の **`2÷2` の解は `[1,4]` の 2 個**（`2·1=2` かつ `2·4=8≡2`）。`0÷0` の全域性ではなく、**0 でない元で割ったのに一意解が消える**。
- 有限環では取消可能 ⟺ 単元（全台 True）。分離して見えるのは閉でない `Z` だけ。

`b≠0` の割算の壊れ方を機構で分けると、台がはっきり対照になる（`a` を全元、`b` を 0 以外の元）：

| 台 | 一意 | 解ゼロ | 解ゼロ**かつ零因子** | 解複数 | 解複数**かつ零因子** |
|---|---|---|---|---|---|
| `Z` | 40 | 32 | **0** | 0 | 0 |
| `Z/5` | 20 | 0 | 0 | 0 | 0 |
| `Z/6` | 12 | 10 | **10** | 8 | **8** |
| `Z/4[ε]/(ε²)` | 128 | 86 | **86** | 26 | **26** |

`Z` は壊れる組が全部「零因子でなく**台が足りない**」側、`Z/6` は全部「零因子」側に出る。**電卓が `Z` 台で `3÷2` を `その台に載せられません` と弾いたのと同じ軸**が `Z` の列、`Z/6` の列が**値を立てても戻らない**系側の軸に対応する。可換環では解が複数になる除数は必ず零因子（`b·x=b·y ⇒ b·(x−y)=0`）で、この対応は試した全台で崩れなかった（`tests/test_ring_probe.py`）。

## 割算には 2 つの要求がある：反転できることと戻ること

「分母と分子を組にして反転させれば、割ることと反転させるのは同じ事になるのでは」という問いは、**割算に入っている 2 要求を分離して書く**と答えが出る。

- **(i) 反転が常にできる**：`b⁻¹`（または分数の組 `[b,a]`）が例外なく元になる
- **(ii) 反転したものを掛けると戻る**：`b·(a÷b) = a`

台が体で **`b≠0` の間は** (i) と (ii) がともに成り立つが、**`b=0` では両立しない**。上表の既存実測（`1÷0` 行と `returned_value_solves_equation`）を 2 要求で読み直すと：

| 系 | (i) `1÷0` が返す | (ii) `0·(1÷0) = 1` | 0 のところで捨てた方 |
|---|---|---|---|
| Q₀ | `0` | `0·0=0` → 不成立 | (ii)。`0·x=0` が全台で立つので**決して戻らない** |
| Q_a | `a` | `0·a=a` → 不成立 | (ii) |
| wheels | `∞`（`/[x,y]=[y,x]` は常時定義） | `0·∞=⊥` → 不成立 | (ii) |
| transreal | `∞` [A20] | `0×∞=Φ` [T78] → 不成立 | (ii) |
| Q(t) | 商 `(1+t)/t` を状態として保つ（観測拒否） | 観測しなければ厳密に `1+t` が戻る | **(i)**。値に落とすことを諦める |
| sh（限定モデル） | **返さない**（`ValueError`。体なので `1/0` の元が無い） | 項が未定義 | (i) の全域性を拒否し、(ii) を非零除数に限定 |
| clear（盤面全消し） | `盤面消去`（数ではない結果） | `0·盤面消去=盤面消去` → `1` に着かない | 数としての (i) を放棄。吸収状態を含む実装の等値では (ii) も不成立 |

**読み方**：(i) を全元に残す設計は、例外なく (ii) を捨てる。**分数の組で反転させる方案は (ii) を保たない**——これは方案の欠陥ではなく、`b=0` で 2 要求が同時に立たないことが**台の側の事実**（上の `ring_probe` の表）だから。`(i)∧(ii)` を望むなら、除数を**台の単元に限定する**しかない（wheels が `S` に 0 を入れない理由、transreal が `∞` を別 sort に置く理由）。

**sh はその限定を実際にやる**：0 を割る代わりに 0 でない無限小 `ε` で割ると 2 要求が同時に立つ。

```
sh(ε ÷ ε) = 1        ε · (1 ÷ ε) の sh = 1
```

これは `0÷0=1` の証明ではなく、**割る元を 0 でない単元に挿げ替えた**成立。
`sh_standard_part_probe()` の結果は `python division_systems.py` の通常出力に含まれる
（`--json` は比較表のみ）。電卓でクリアして打ち直す操作は、元の除算の逆演算ではなく別の計算である。

Q(t) は逆向きで、(ii) を保つために (i) を「状態では保つが観測できない」に逃がした。**電卓もこの向き**：`1÷0` を値にせず**入力を塞ぐ**（第三の sort）ことで、戻らない値を作る事故を避けている。


## sh の列照合と消去範囲（2026-12-22）

`sh_sequence_probe()` は `ε=1/n` を `n=10,100,1000` で厳密な有理数として代入する。
新しい超実数系を構成したのではなく、限定モデルの主部と有限標本の独立した照合である。

| 式 | n=10 | n=100 | n=1000 | 主部 sh |
|---|---|---|---|---|
| `ε÷ε` | 1 | 1 | 1 | 1 |
| `ε÷(2ε)` | 1/2 | 1/2 | 1/2 | 1/2 |
| `ε²÷ε` | 1/10 | 1/100 | 1/1000 | 0 |
| `(2+ε)÷(1+ε)` | 21/11 | 201/101 | 2001/1001 | 2 |
| `1÷ε` | 10 | 100 | 1000 | 有限な sh 無し |

`(2+1/n)/(1+1/n)=2−1/(n+1)` なので、有限 n では 2 に一致しない。
有限標本だけで収束を証明したとはしない。`ε÷ε` の代表式へ厳密な 0 を代入すると分母が 0 になり、
`evaluate_at(0)` は拒否する（約分による連続延長とは別操作）。非零の代入点に極がある場合も拒否する。

**C と CE は、clear の吸収状態とは別**。以下は既存 `GateCalculator` のモデル検証であり、
今回新たに Windows 電卓を実機測定した結果ではない。

| 入力 `5 + 123` の後 | 消去直後の式・表示 | 続けて `3 =` |
|---|---|---|
| C（AC 相当の計算リセット） | `0=`・0 | 3 |
| CE（現在入力だけ消去） | `5 +`・0 | 8 |
| clear の吸収状態 | 数値を失い、演算でも復帰しない | `None + 3` も盤面消去 |

C と CE は完了済み履歴・メモリを残す。C 後の 0 は再び計算できる値だが、
`ClearBoard(None)` は吸収状態なので `+3` でも数値に戻らない。したがって両者を同じ方式とは呼ばない。

## 0 の代表元を挿げ替えると情報が戻る（2026-12-22）

「最善手はあるか」に表で答えるため、`(a·x)÷x` が `a` を取り戻すかを 1 セルにした。
`x` は**系が 0 の代わりに認める元**で、Q(t) は `t`、sh は `ε`、他の 5 系は挿げ替え先を
持たないので真の 0 をそのまま割る。実測（`representative_restoration`、a=2,3）：

| 系 | x | `(2·x)÷x` が返す元 | 観測 | 復元（厳密一致） |
|---|---|---|---|---|
| Q(t) | `t` | `(2t+t²)/t` ＝ `2+t` | 2 | **2/2（2/2）** |
| sh | `ε` | `(2t)/(1t)` ＝ `2` | 2 | **2/2（2/2）** |
| Q₀ | 0（代表元なし） | `0` | 0 | 0/2（0/2） |
| Q_a | 0 | `a` | a | 0/2（0/2） |
| wheels | 0 | `[0,0]` | ⊥ | 0/2（0/2） |
| transreal | 0 | `Φ` | Φ | 0/2（0/2） |
| clear | 0 | 盤面消去 | 盤面消去 | 0/2（0/2） |

**読み方**：復元するのは代表元を持つ 2 系だけだが、**戻る元が違う**。Q(t) は揺らぎごと
`2+t` を取り戻し（= `of("Q(t)", 2)` に交差積で厳密一致）、sh は数 `2` そのものに戻す
（= `of("sh", 2)` に厳密一致）。どちらの場合も立っているのは
「**0 でない元で割れば情報は消えない**」という 1 事実で、`0÷0=1` ではない。
`0÷0` は Q(t) では `t÷t`、sh では元が存在しない。

逆に真の 0 を掛けた方は `sh(0÷ε)=0` で情報が残らない（上の列照合の実測）。
**「0 でない元を選ぶ」ことが利益の源泉で、その選択をした瞬間に元の 0 は語れなくなる**
のが交換条件である。

## 実言語の 0 除算は八体系のどれに落ちるか（2026-12-22 実測）

代数の表を借りず、**そのものを実装しているランタイム**で同じ 2 式を測った
（`division_runtime_probe.py`＋`probes/` の Java / C# / PHP / C ソース）。実測環境：
CPython 3.14.3 / NumPy 2.5.2 / pandas 3.1.2 / SQLite 3.50.4 / node v24.13.1 /
OpenJDK 17.0.20 / .NET Framework csc 4.0.30319 / PHP 8.5.1 / GCC 16.2.0（MSYS2 MinGW-w64）/
PostgreSQL 17.6（ポータブル版）/ MySQL 8.4.5（ポータブル版）。

| 実行系 | `1÷0` | `0÷0` | 同じ型か | 比較表側で呼ぶ型 |
|---|---|---|---|---|
| CPython int / float / complex / Fraction | `ZeroDivisionError` | `ZeroDivisionError` | ゲート 1 種 | 第四方式（実電卓と同じ型） |
| `decimal.Decimal` | `DivisionByZero` | `InvalidOperation`（`DivisionUndefined`） | **ゲート同じ・文言別** | 第四方式・2 文言 |
| NumPy float64 / int64（`/`） | `inf`（RuntimeWarning） | `nan`（RuntimeWarning） | **別の型** | transreal + clear |
| pandas Series（`/`） | `inf` | `nan` | **別の型**（警告も出ない） | transreal + clear |
| NumPy int64（`//`） | `0`（RuntimeWarning） | `0`（RuntimeWarning） | 同じ型 | **Q₀（involutive meadow）の出力形** |
| SQLite 3 | `NULL` | `NULL` | 同じ型 | clear（型を知らない吸収状態） |
| JavaScript Number / BigInt | `Infinity` / `RangeError` | `NaN` | **別の型** | transreal + clear |
| Java int | `ArithmeticException: / by zero` | 同上 | ゲート 1 種 | 第四方式 |
| Java `BigDecimal` | `ArithmeticException: Division by zero` | `ArithmeticException: Division undefined` | **ゲート同じ・文言別** | 第四方式・2 文言 |
| .NET int / decimal | `DivideByZeroException` | 同上（**int と decimal で同じ 1 文言**） | ゲート 1 種 | 第四方式 |
| PHP `/`（int・float 問わず） | `DivisionByZeroError` | `DivisionByZeroError` | ゲート 1 種 | 第四方式 |
| PHP `fdiv()` | `INF`（警告なし） | `NAN`（警告なし） | **別の型** | transreal + clear |
| C int（`-O0`） | プロセスが死ぬ（`STATUS_INTEGER_DIVIDE_BY_ZERO 0xC0000094`） | `0`（命令が発行されない） | **別の型** | 第四方式＋Q₀ の出力形が同居 |
| C double | `inf` | `nan` | **別の型** | transreal + clear |
| C int（`-O2`） | `0` | `0` | 同じ型 | **Q₀（involutive meadow）の出力形** |
| PostgreSQL int（`/`） | `ERROR: division by zero` | 同上 | ゲート 1 種 | 第四方式（実電卓と同じ型） |
| PostgreSQL float8（`/`） | `ERROR: division by zero` | 同上 | ゲート 1 種 | 第四方式（実電卓と同じ型） |
| MySQL int（`/`） | `NULL`（Warning 1365: Division by 0） | 同上 | 同じ型 | clear（NULL＝型を知らない吸収状態） |
| MySQL `DIV` | `NULL`（Warning 1365: Division by 0） | 同上 | 同じ型 | clear（NULL＝型を知らない吸収状態） |

見えたのは 9 点：

- **同じ実行系の中で `a÷0` と `0÷0` が別の型に乗る**（NumPy・pandas・JS）。代数の表で
  「`0÷0` のセルを他式と混ぜるな」と言ったことの、実装側の写像そのまま。
- **`Decimal` の 2 分類は、実電卓で観測した 2 文言と同型の区別**である。電卓の実測が
  IEEE 854/754 側の仕様独立にも現れた（単一ソース依存の減り）。
- **NumPy の整数 floor 除算は警告だけ出して `0` を返す**。Q₀ の `0⁻¹=0` と**出力形が同じ**だが、
  `//` の 0 は商が存在しないときの**埋め値**なので「meadow を実装している」意味ではない。
- **要求 (ii) `(2÷0)×0=2` を満たす実行系は 0 個**。値を返した系は `nan` / `NULL` / `0` に潰れ、
  例外系は検査に届かない。代数側で復元した 2 系が載っていた**代表元が、実装には存在しない**。
  Java・.NET・PHP・C/C++ を足しても 0 個のまま（12 系統 30 行）。
- **`Decimal` の 2 分類は移植されていた**：Java の `BigDecimal` が `Division by zero` /
  `Division undefined` を同じ例外クラスから出し分け、.NET は int と decimal で 1 文言に揃う。
  門の粒度は実装判断だが、「0 で割った／0 を 0 で割った」を分ける直感は 2 言語に現れる。
- **門が立つ位置もばらばら**：定数 `1 / 0` は CPython / JavaScript / Java / PHP / C / C++ を素通りして
  実行時に落ちるが、**C# は `error CS0020` でビルドが止まる**。しかも C# は整数の定数しか
  止めず、`1.0 / 0.0` は定数のまま `∞` に畳む（同じ言語内で型ごとに門の位置が違う）。
- **C には門が無いので、壊れ方が 1 式の中で二つに割れる**。`1÷0` は機械語の `idiv` に直結して
  `0xC0000094` でプロセスが死ぬが、`0÷0` は gcc が `-O0` でも `0` に畳んで命令自体を発行しないので
  例外が出ない（アセンブリで `movl $0, %eax` を実測）。`-O2` は `1÷0` も `0` に畳むので
  **最適化が Q₀ の出力形を作る**。逆に定数 `1/0` は `-O2` で `0xC000001D`（不正命令）に化ける。
  C++ は測った全セルで C と一致し、ただ `constexpr int kDiv = 1 / 0;` だけがビルドを止めた。
- **PostgreSQL は型を問わず 1 文言で塞ぐ**。int も float8 も `ERROR: division by zero` の実行時エラーで、
  `0÷0` との文言差も無い。IEEE の特殊元は**リテラルでしか入れられない**（`'Infinity'::float8`）。
  `0÷0` で作れないのはもちろん、`1÷0` の代わりに無限大を生やす経路が無い。逆に `'Infinity'::float8 * 0` は
  `NaN` になり、PostgreSQL の `NaN` は自分自身と等しい（`t`）——同じ「非数」でも比較の答えが実装で反転する。
- **MySQL は `SELECT` なら `NULL` を返し、警告を添える**（Warning 1365: Division by 0）。整数も `DIV` も
  同じ 1 種の型に落ちる（`clear` の型なし版）。ただし同じ式でも `INSERT` では `sql_mode` の
  `ERROR_FOR_DIVISION_BY_ZERO` が効いて `ERROR 1365 (22012): Division by 0` で止まる（既定 `sql_mode` で実測）。
  「`SELECT` の結果」と「表に入れるとき」で挙動が変わる。

吸収性は一段壊れる：`NULL = NULL` は真にならず `NULL`、`NaN === NaN` は `false`。
値を捨てるだけでなく**等値の軸まで失う**ので、`if x == 0` の分岐が特殊元を拾えない。

### 脱出経路は「割らなかったことにして 0 を埋める」

電卓の `=` 押し直し（0 に着地して演算子が戻る）に対応する実装を数えた：

| 経路 | 着地 | 0 を選んでいる |
|---|---|---|
| Python `try / except` | `0` | **是** |
| Python `if b else None` | `NULL` | 否 |
| NumPy `np.errstate` + `np.where(..., nan)` | `nan` | 否 |
| NumPy `np.nan_to_num` | `0.0` | **是** |
| SQLite `1/NULLIF(0,0)`（慣用句） | `NULL` | 否 |
| SQLite `IFNULL(1/NULLIF(0,0), 0)` | `0` | **是** |
| SQLite `CASE WHEN b=0 THEN 0 ELSE a/b END` | `0` | **是** |
| PHP `fdiv(1,0)`（`/` は型を問わず門） | `INF` | 否 |
| Java `int` をやめて `double` で割る | `Infinity` | 否 |
| C `b ? a/b : 0`（自分で分岐） | `0` | **是** |
| PostgreSQL `COALESCE(1/NULLIF(0,0), 0)` | `0` | **是** |
| MySQL `IFNULL(1/NULLIF(0,0), 0)` | `0.0000` | **是** |

**埋め値に 0 を選ぶ経路が 7 つ**揃った。SQL の `IFNULL(a/NULLIF(b,0), 0)` は定石として書かれる形そのもの
で、着地は Q₀（involutive meadow）の `0⁻¹=0` と同じ形である。ただしどの経路も**元の `a` を返さない**
（`2` に着いた行は 0 個）ので、これは復元ではなく回避——実装には代表元が無いという上の実測と同じ帰結。
PHP の `fdiv` と Java の型乗り換えは門を回す公式の書き方で、着地は埋め値でなく IEEE の特殊元。
それでも `2` は戻らないので、復元ではなく回避という側は同じ。

### 復元する方を書くとどうなるか（代表元を持つ `divide`）

「実装には代表元が無い」なら載せるとどうなるか測ったのが `division_representative.py`。
土台は代数側そのままの `SharedArc`（Q(t)）で、新規に書いているのは NumPy / pandas / float /
Decimal を有理数へ寄せる層だけ。実測環境：CPython 3.14.3 / NumPy 2.5.2 / pandas 3.1.2。

| 式 | 保たれる元 | 単独の商 | `×b` した後 |
|---|---|---|---|
| `2÷0` | `(2 + 1*t^1)/(1*t^1)` | **観測不能** | `2`（戻る） |
| `0÷0` | `(1*t^1)/(1*t^1)` | `1` | `0`（戻る） |
| `3÷1` | `(3 + 1*t^1)/(1 + 1*t^1)` | `3` | `3`（戻る） |
| `1/10÷0` | `(1/10 + 1*t^1)/(1*t^1)` | 観測不能 | `1/10`（戻る） |
| `2÷5` | `(2 + 1*t^1)/(5 + 1*t^1)` | `2/5` | `2`（戻る） |
| `0.1÷0` | `(1/10 + 1*t^1)/(1*t^1)` | 観測不能 | `1/10`（戻る） |

**NumPy 配列で同じ式を素の実装と並べると差が見える**（`[2,3,4] ÷ [0,1,0]`）：

- 素の NumPy：商 `[inf 3 inf]` → 掛け戻し `[nan 3 nan]`（元の `2` と `4` は失われる）
- 代表元：商「観測不能 / `3` / 観測不能」→ 掛け戻し `2 / 3 / 4`（**全要素が元の数**）

弱点も同じ重さで書いておく。

- **`÷0` した瞬間に数を返さない**ので、下流が `float` を要求する場所では使えない。埋め値を
  返す既存の慣用句より誠実だが、実用性は低い。表の「観測不能」を呼び出し側が捌けることが前提。
- **Q₀ の実装ではない**。Q₀ は `0÷0` に `0` を載せるが、ここでは `t` が約分されて `1` になる。
  `0÷0 = 1` は 0 を `t` に挿げ替えた**規約の帰結**で、真の商の主張ではない。
- **float は厳密な二進値に寄せる**（`0.1` → `3602879701896397/36028797018963968`）。上の表で
  `0.1÷0` が `1/10` に戻る見え方は `Fraction(0.1)` の約分であって、丸め誤差が消えた話ではない。

## 実行

```powershell
# このリポジトリのルートで実行
PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8 python division_systems.py
PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8 python division_systems.py --json results/division_systems_matrix.json
PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8 python division_runtime_probe.py
PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8 python division_runtime_probe.py --json results/runtime_division_probe.json
PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8 python division_representative.py
PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8 python division_representative.py --json results/representative_division.json
PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8 python -m pytest -q      # 387件・15,328サブテスト（2026-12-23）
PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8 python -m pytest -q tests/test_division_systems.py zero_division_two_hints.py      # 230件（表 78＋法則 152）
PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8 python calculator_zero_toy.py
PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8 python ring_probe.py
```

## 構成

| パス | 役割 |
|---|---|
| `division_systems.py` | 八体系の最小実装と比較表（標準ライブラリのみ） |
| ↑ 内の台クラス | transreal に注入する台の層。`Quad` / `RationalField`（Q）/ `QuadraticField`（Q(√2)、符号は二乗比較）/ `IntegerField`（Z、体でない対照）。`Transreal(kind, value, field=)` の既定は Q |
| ↑ 内の多項式商の基底 | `PolyFraction`（分子・分母の組 + 加減乗除 + `principal_part()` / `observable()`）。`SharedArc`（Q(t) の共有揺らぎ、観測は位数比較）と `HyperReal`（第六の系 sh、`of` は標準元＝定数多項式、`variable` は ε、**厳密ゼロで割ると `ValueError`**）が同じ基底を共有。`ClearBoard`（第七の系、`value: Fraction \| None` で値を捨てる）は別の持ち方 |
| `zero_division_two_hints.py` | 網羅検証 152件（旧 `math_engine/tools/` から中身そのまま移設） |
| `calculator_zero_toy.py` | 表示値と演算履歴を分けた電卓 toy（`zero_division_two_hints.py` が import）。`GateCalculator` は実電卓実測準拠の入力ゲート。溢れ・`Z` 台・入力の桁打ち切りを `_gate()` / `_accept()` の 1 経路で扱う |
| `ring_probe.py` | 台を体から落とした実測。`Z`（範囲切り）/ `Z/n` / `Z/n[ε]/(ε²)` を全列挙して「0 でない・取消可能・単元」の分離と、割算が壊れる機構（載らない vs 零因子）を数える |
| `division_runtime_probe.py` | 実言語（CPython / Decimal / NumPy / pandas / SQLite / node / Java / .NET / PHP / C / PostgreSQL / MySQL）の 0 除算を測り、比較表の型へ写す対照。`a÷0` と `0÷0` の型の分岐、吸収性、`(2÷0)×0` の復元、定数 `1/0` が門で止まる位置を数える。**外部依存は node / JDK / csc.exe / php / MinGW gcc・g++ と PostgreSQL / MySQL のポータブル bin（`ZERO_POSTGRES_BIN` / `ZERO_MYSQL_BIN`）と NumPy/pandas の有無**（無ければ該当行が未実施になる。DB は一時 datadir を毎回作って起動・停止・削除する） |
| `probes/` | 上の probe が別プロセスで走らせる Java / C# / PHP / C のソース。出力は `label TAB status TAB value` の 1 行 1 ケース（コメントを ASCII に絞って環境依存のエンコーディング事故を避けている）。`ZeroProbe.c` だけが 1 プロセス 1 ケース（整数 0 除算がプロセスを殺すので、まとめて出すと残りの行が測れない） |
| `division_representative.py` | 実言語の数を載せて商を代表元として持つ実装（`SharedArc` 再利用）。`divide(a,b)` は数を返さず、`×b` で元の `a` に戻る。float / Decimal / NumPy / pandas を有理数へ寄せる層が本体 |
| `complexity_probe.py` | 計算量の比喩を実測する物差し。**数字型**（ナップサックの金額・容量の桁、丸めた表の広さ）／**形型**（数独の唯一解が消える境、盤拡大で必要な手と調べ手数）／**持ち方**（n人n仕事の総当たり本数と部分集合表の状態数）、**境界**（予算0.1秒/1.0秒に収まる最大盤を4顔で実測）。新規の定理でなく「盤を一回り大きくしたら何が壊れるか」の計測 |
| `hypotheses/zero-box.md` | 射程・TIAR・判定と限界の整理（旧ゼロ箱理論カード） |
| `hypotheses/shape-vs-digits.md` | 数字型／形型の3列カード（たとえ／本当は何か／壊れる場所）に 2026-12-23 の実測値を乗せたもの |
| `hypotheses/eth-refutation.md` | 2026-10 の ETH 反証（OpenAI・Anthropic の準指数 3-SAT）を数式なしの3列カードにした要約。数字は原典の要旨から、未確認は明記 |
| `interpolation_split_probe.py` | 補間と「目印で群に分ける」の最小実演。小さな 3-CNF（変数6・節4・2群）で「a=1 の分割計算＝直接計算」「a=0 の答えを補間で読み戻す」を確かめる。分離できる点は1つだけという壁も見せる |
| `tests/test_interpolation_split_probe.py` | その検証 5件（分割と直接の一致・補間が #SAT に戻る・定数項が元の変数・次数が 3×節数 以下で時に 1 超・節の割り当て違いでも答え同じ） |
| `results/interpolation_split_probe.json` | 最小実演の実測表（seed ごとの #SAT・H(1)・補間値・曲線の次数） |
| `sat_threshold_probe.py` | 3-SAT の探索手数を節の密度で振る実測。素朴なバックトラックの節点数が n=12 で密度4.5〜5に山になり密度6で減り始める。小さい盤では山が右（6.0）に寄る |
| `tests/test_sat_threshold_probe.py` | その検証 5件（全8節は UNSAT・1節は SAT・節点は探索木の上限内・同じ seed で同じ式・高密度側で SAT 率が下がる） |
| `results/sat_threshold_probe.json` | 実測表（n・密度ごとの SAT 率と節点中央値/最大・秒） |
| `tests/test_division_systems.py` | 比較表と追加照合を固定する 76件（`SYSTEMS` の登録突合、JSON drift、台 Q / Q(√2) / Z、sh の列照合・代表式の極・有限元上の加法と乗法、clear の消去伝播、0 の代表元の復元率を含む） |
| `tests/test_calculator_gate.py` | 入力ゲートと消去範囲の検証 36件（既存の実電卓実測準拠の経路、C/CE の左辺・入力・履歴・メモリ、clear の吸収状態との区別） |
| `tests/test_ring_probe.py` | 台の 3 条件の分離 31件（0 は全台で取消不可能、`Z` は nonzero=cancel が立ち cancel=unit が壊れる、合成数 `Z/n` は零因子が残り、壊れた組の機構分解と一意解/複数解の同値性） |
| `tests/test_runtime_probe.py` | 実言語の実測を固定する 47件（ゲート系・`Decimal` と Java `BigDecimal` の 2 分類・NumPy の型分岐と meadow 形の 0・NULL の比較破壊・`(2÷0)×0` が全滅であること・C の `0÷0` が例外にならず 0 に着くことと `-O2` で `1÷0` も 0 になること・脱出経路の埋め値・定数 0 除算の門の位置・PostgreSQL の 1 文言ゲートとリテラル限定の Infinity・MySQL の `SELECT` は NULL＋警告／`INSERT` はエラー・両 DB の埋め値 0・JSON drift）。NumPy / pandas / node / JDK / csc / php / MinGW / PostgreSQL / MySQL が無い環境は該当テストをスキップ |
| `tests/test_representative_divide.py` | 代表元実装の検証 18件（`(a÷b)×b` が 6 ケース全件で厳密に戻る・単独の商は数を返さない・`0÷0=1` は規約・float は二進の厳密値・NumPy 配列で素の実装が nan に潰す対照・pandas の index 保持・脱出経路は 1 も `a` を返さない・JSON drift） |
| `tests/test_complexity_probe.py` | 物差し自体の検証 15件（既知の小盤で最適価値一致・丸めた解が厳密を超えない・数独の解盤が縦横箱すべて全値・矛盾手を0と読む・9×9 の生成が詰まらない（敷式＋shuffle へ直した根拠）・削り止めた盤が本当に唯一解で1本戻しても壊れない・部分集合表と総当たりの最適値一致。境界節は「予算内の実測だけ残す」「順列で待ち伏せしない」を検証） |
| `results/division_systems_matrix.json` | 表の機械可読版（テストが `build_matrix()` と突合するので手で更新を忘れると失敗する） |
| `results/complexity_probe.json` | 計算量の実測表の機械可読版（桁ごとのセル数と秒数、盤別の手の数と調べ手数、割当の本数） |
| `results/runtime_division_probe.json` | 実言語表の機械可読版。`environment` 節は実行毎に変わるので突合から除外し、表だけ照合する |
| `results/representative_division.json` | 代表元実装の実測表の機械可読版（同じく `environment` 節は突合から除外） |
| `pytest.ini` | `python -m pytest -q` で tests と網羅検証の両方走らせる設定 |

## これは何で、何でないか

- **是**：借りた代数系の公理を機械的に確認し、`0÷0` がどこへ着くかを並べる比較装置。
- **非**：ゼロ除算の新解法ではない。「0÷0=1」は Q(t) の**規約の帰結**で、既存数学の矛盾を
  解いた主張は含まない。有限テストは証明ではない（網羅するのは標本範囲のみ）。
- **非**：物理の量子性・数秘術の裏付けを示すものでもない。ブラックホールは比喩ですら
  ここでは使わない（比喩 API は別リポジトリ [cocoa3j21/quantum-zero](https://github.com/cocoa3j21/quantum-zero) 側）。

## 未到達

- transreal の**一貫性証明は再現していない**。原典は Isabelle/HOL で公理 [A1]–[A32] の
  模型構成と機械検証を行っており（§2.3、proof files は web 配布）、ここでは標本確認だけ。
  台を拡げた効果は Q(√2) で測った（上の節）が、**真の R**（非可算・完備順序）での極限や
  超越関数は未着手。
- transreal 解析（超越関数まわり、*Perspex Machine IX*）は未着手
- ローラン級数 `k((t))` への拡張（既に表示0を非零元として扱う設計と距離が近い）
- 台を `Q[t]` に選んだ wheels 再現（`t÷t=1` と逆演算の厳密復元が同時に立つ）は
  移設元の実測どおり、ここでは `division_systems.py` の Q(t) 側に相当する系のみ再掲

## ライセンス

MIT（[`LICENSE`](LICENSE)）。検証コード・比較表・`results/` の JSON・`articles/` の草稿を含めてリポジトリ内のファイルが対象で、[cocoa3j21/quantum-zero](https://github.com/cocoa3j21/quantum-zero) と同一文面。Zenn に投稿した記事本文の扱いは投稿先の設定に従う。
