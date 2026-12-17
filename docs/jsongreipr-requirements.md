# Jsongreipr 要求仕様書

**Phase 1　要求分析・仕様策定**　｜　第2版　2026年12月17日

Jsongreipr は、Python の値を JSON テキストに変換するライブラリである。文字列を得るには `dumps()`、テキストストリームに書き込むには `dump()` を使う。独自の型を扱うときは `JSONEncoder` を拡張できる。

既定では、変換に成功した結果が [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259.html) の文法に従うことを保証する。たとえば `dumps([1, float("nan")])` は `ValueError` となる。明示的に `allow_nan=True` を指定した場合に限り、互換機能として非標準の数値表記を許す。

**第2版の変更点**　同じ JSON オブジェクト内で名前が重複すると、既定で `ValueError` を送出する。たとえば `{1: "a", "1": "b"}` のキーはどちらも `"1"` になる。両方を出力する場合は `allow_duplicate_keys=True` を指定する。

## 1. 確定事項と対象範囲

### 1.1 確定事項

| 項目 | 要求 |
| --- | --- |
| 名称 | プロジェクト名は **Jsongreipr**。Python の命名慣例に合わせ、配布名とインポート名には `jsongreipr` を用いる。 |
| 機能 | Python で JSON シリアライザを実装する。公開インタフェースは標準ライブラリ `json` のシリアライズ機能を踏襲する。 |
| 既定値 | `dump()`、`dumps()`、`JSONEncoder` のすべてで `allow_nan=False`、`allow_duplicate_keys=False` とする。非有限数と名前の重複はそれぞれ独立に制御する。 |
| 保守性 | 変更の理由が異なる処理を関数やクラスに分け、個別に検証できるようにする。 |
| 公開 | ライブラリとしての配布を想定し、ライセンスに **ISC** を採用する。 |
| 言語 | README、仕様書、利用ガイド、変更履歴などの独立した文書は日本語で記述する。ソースコード内のコメント、docstring、テストコードや掲載例のコメントは英語で記述する。 |

### 1.2 初回リリースの範囲

第2節では標準仕様の要求と Jsongreipr が採用した方針を区別する。第3〜7節では、それらを公開 API の動作と受入条件に具体化する。対応環境などの暫定条件は第8節にまとめる。

- **対象**　単一の値の変換、入れ子、文字列のエスケープ、出力書式、逐次出力、循環参照の検出、未対応型の変換。
- **対象外**　`load()`、`loads()`、`JSONDecoder`、コマンドラインツール、バイナリ出力、複数文書の区切り処理、署名用の JSON 正規化。
- **Phase 1 の成果物**　本書の要求と受入条件。内部のモジュール構成、アルゴリズム、開発ツールは後続の設計で選定する。

## 2. 準拠と互換性の境界

[RFC 8259 第10節](https://www.rfc-editor.org/rfc/rfc8259.html#section-10) は生成結果に JSON 文法への準拠を求める。文法が許す範囲では、同じ Python バージョンの `json` にオプションをそろえ、文字列の内容・空白・順序・例外の型を比較する。Jsongreipr の既定動作を比較するときは、標準側に `allow_nan=False` を指定する。

| 論点 | 根拠・標準ライブラリの挙動 | Jsongreipr の扱い |
| --- | --- | --- |
| 非有限数 | RFC 第6節は数値として許さない。Python の既定は `allow_nan=True`。 | `allow_nan=True` を指定して非有限数を値として出力した場合は、RFC 準拠の保証外とする。 |
| 書式文字 | RFC 第2節が許す空白は半角空白、タブ、LF、CR の4種類。Python は `indent="--"` なども受け付ける。 | 不正な JSON を生成し得る書式は出力前に拒否する。 |
| サロゲート | RFC 第8.2節は単独のサロゲートを表すエスケープの相互運用性に注意を促す。Python は `ensure_ascii=False` で生のサロゲートを残す場合がある。 | 入力に含まれる U+D800〜U+DFFF は常に `\uXXXX` で表し、出力を UTF-8 に変換できるようにする。 |
| 変換後の名前の重複 | [RFC 第4節](https://www.rfc-editor.org/rfc/rfc8259.html#section-4) は名前の一意性を推奨する。標準の `json` は重複した名前も出力する。 | Jsongreipr は既定で `ValueError` を送出する。`allow_duplicate_keys=True` の場合はすべての項目を出力する。受信側で一部の値が失われる可能性がある。 |
| 全キーの除外 | `skipkeys=True, indent=2` で全項目が除外されると、CPython 3.12.16 と 3.13.5 で空白に差がある。 | 元から空の辞書と同じ `{}` に統一する。 |

準拠の保証は、組み込みのエンコード処理が最後まで成功した出力に適用する。`default` が返した値にも同じ規則を適用する。利用者が `encode()` や `iterencode()` 自体を置き換えた場合、その実装の出力は保証の範囲外とする。

## 3. 公開インタフェース

### 3.1 呼び出し形式

`import jsongreipr` で次の関数とクラスを利用できるようにする。ここでは利用者から見える引数を示す。`*` より後のオプションはキーワードで指定する。`skipkeys`、`ensure_ascii`、`check_circular`、`allow_nan`、`sort_keys`、`allow_duplicate_keys` の想定型は `bool` とする。`allow_duplicate_keys` は Jsongreipr 独自のキーワード専用引数である。

```python
def dump(obj, fp, *, skipkeys=False, ensure_ascii=True, check_circular=True,
         allow_nan=False, cls=None, indent=None, separators=None, default=None,
         sort_keys=False, allow_duplicate_keys=False, **kw): ...

def dumps(obj, *, skipkeys=False, ensure_ascii=True, check_circular=True,
          allow_nan=False, cls=None, indent=None, separators=None, default=None,
          sort_keys=False, allow_duplicate_keys=False, **kw): ...

class JSONEncoder:
    def __init__(self, *, skipkeys=False, ensure_ascii=True, check_circular=True,
                 allow_nan=False, sort_keys=False, indent=None, separators=None,
                 default=None, allow_duplicate_keys=False): ...

    def encode(self, o): ...
    def iterencode(self, o): ...
    def default(self, o): ...
```

| ID | 要求 |
| --- | --- |
| API-01 | `dumps(obj)` と `JSONEncoder().encode(obj)` は、同一の設定と入力に対して同じ `str` を返す。 |
| API-02 | `dump(obj, fp)` は `fp.write(str)` に順次書き込み、成功時に `None` を返す。出力先のクローズ、フラッシュ、巻き戻しは呼び出し側が行う。 |
| API-03 | `iterencode(o)` は `str` の断片を順に返すイテレータを提供する。全断片の連結結果と `dump()` の書き込み内容は、同じ入力・設定の `encode()` の結果に一致する。比較には毎回同じ結果を返す変換関数を用いる。 |
| API-04 | `cls=None` なら `JSONEncoder` を用いる。`cls` 指定時は `allow_duplicate_keys` を含む設定値と追加の `**kw` をそのコンストラクタに渡す。独自のコンストラクタではこの引数を直接または `**kw` で受け取る。`dumps()` は `encode()`、`dump()` は `iterencode()` を利用する。 |
| API-05 | `default(o)` は未対応の値を処理する拡張点とする。基底実装は `TypeError` を送出する。サブクラスで上書きできる。 |

断片の境界、書き込み回数、再帰上限に達する正確な深さ、例外メッセージの全文、非公開引数 `_one_shot`、標準ライブラリの内部モジュールとの互換性は保証しない。

### 3.2 変換の拡張

| ID | 要求 |
| --- | --- |
| EXT-01 | 未対応の値に対してのみ `default` を呼ぶ。関数が明示された場合は、標準の初期化を行うサブクラスの `default()` より関数を優先する。辞書キーには適用しない。 |
| EXT-02 | 戻り値を同じ設定で再度シリアライズする。文字列を返した場合も必ず引用・エスケープする。返された文字列を JSON 断片として挿入しない。 |

## 4. JSON の生成規則

### 4.1 値と数値

| ID | Python の入力 | 出力規則 |
| --- | --- | --- |
| VAL-01 | すべての対応値 | 1回の呼び出しで最上位の値を一つだけ出力する。文字列や数値なども単独で出力できる。文書の先頭に BOM を付けず、末尾に改行や区切り文字を追加しない。 |
| VAL-02 | `None`、`True`、`False` | 順に `null`、`true`、`false`。真偽値を整数の `1` や `0` として出力しない。 |
| VAL-03 | `int`、有限の `float` | ASCII の10進表記とする。先頭の `+` と整数部の余分な先頭ゼロを禁止する。小数点を使う場合はその後に1桁以上が必要。指数部は `e` または `E`、任意の符号、1桁以上の数字の順とする。`-0.0` の符号を保持し、指数表記は標準ライブラリに合わせる。 |
| VAL-04 | `float` の NaN、正負の無限大 | 既定または `allow_nan=False` で `ValueError`。明示した `True` では順に `NaN`、`Infinity`、`-Infinity`。入れ子、辞書キー、変換関数の戻り値にも同じ判定を適用する。 |
| VAL-05 | `list`、`tuple` | 順序を保った配列とする。異種の値、入れ子、空配列 `[]` を許す。末尾のカンマは禁止する。 |
| VAL-06 | `dict` | 名前と値を持つオブジェクトとする。空の場合は `{}`。末尾のカンマは禁止する。Python 3.15 を対象に含める場合は組み込みの `frozendict` にも適用する。 |
| VAL-07 | 対応型の派生型 | 基底型の値として扱う。`int` または `float` を継承した列挙型は数値として出力する。数値の派生型が独自に定義した `__repr__` を JSON として挿入しない。 |

`bytes`、`bytearray`、`set`、`Decimal`、日時型、一般のイテレータ、対応型を継承していない独自型は自動変換しない。必要な場合は EXT-01 を利用する。大きな整数を浮動小数点に変換して丸めない。受信側が倍精度浮動小数点を使う場合、絶対値が `2**53 - 1` を超える整数は正確に復元できない場合がある。

### 4.2 文字列と文字コード

| ID | 要求 |
| --- | --- |
| STR-01 | `str` とオブジェクトの名前を二重引用符で囲む。`"` と `\` はそれぞれ `\"` と `\\` に変換する。U+0000〜U+001F は必ずエスケープする。対応する文字には `\b`、`\f`、`\n`、`\r`、`\t` を使い、残りには `\u` と4桁の16進数を使う。16進表記の英字は小文字にそろえる。`/` はそのまま出力する。 |
| STR-02 | `ensure_ascii=True` では U+007F 以上をエスケープする。基本多言語面の外の文字には UTF-16 のサロゲートペアに相当する2個の `\uXXXX` を使う。`False` では STR-01、STR-03 の例外を除き文字をそのまま保ち、正規化しない。 |
| STR-03 | Python の `str` に元から含まれるサロゲート符号位置は設定によらず1個ずつ `\uXXXX` とする。単独のサロゲートを受信側が復元できる保証はない。 |
| STR-04 | 出力は常にテキストとする。閉じた環境の外で交換する際は、呼び出し側が BOM なしの UTF-8 に変換する。`dump()` では出力先の文字コードを変更しない。 |

### 4.3 辞書キーと順序

| ID | 要求 |
| --- | --- |
| KEY-01 | 文字列のキーはそのまま名前とする。`int`、`float`、`bool`、`None` は値の出力表記を文字列化してから引用する。たとえば `None` は `"null"` となる。`allow_nan=True` で非有限数をキーにした場合も `"Infinity"` などの文字列になる。 |
| KEY-02 | その他のキーは `skipkeys=False` で `TypeError`。`True` なら該当するキーと値を一緒に除外し、値の変換も行わない。全項目を除外した場合は `{}` とする。`float` は対応型なので非有限数のエラーをこの設定で無視しない。 |
| KEY-03 | `sort_keys=False` では入力の反復順を保つ。`True` では各階層の元のキーを昇順に並べてから、除外と文字列化を行う。比較不能なキーが混在すれば `skipkeys=True` でも `TypeError` が起こり得る。 |
| KEY-04 | `allow_duplicate_keys=False`（既定）では、同一オブジェクト内で変換後の名前が重複したら `ValueError` を送出する。`True` では KEY-03 の順序で重複した項目を含めてすべて出力する。どちらのモードでも暗黙の上書きや統合は行わない。 |
| KEY-05 | 重複判定は、元のキーの並べ替え、対象外の項目の除外、キーの文字列化を経て得た名前に対して行う。`skipkeys=True` でも重複は除外の対象にならない。`sort_keys=True` で元のキーを比較できない場合は、重複判定より先に `TypeError` が発生する。 |
| KEY-06 | 名前は JSON のエスケープを解釈したときの UTF-16 符号単位列で比較する。大文字と小文字を区別し、Unicode 正規化は行わない。`ensure_ascii` の指定で判定結果は変わらない。 |
| KEY-07 | 判定範囲はオブジェクトごとに独立させる。親子や兄弟のオブジェクトで同じ名前を使える。入れ子や `default` が返した辞書にも同じモードを適用する。 |

**検出できる範囲**　`{1: "a", "1": "b"}` では Python の辞書に二つの項目が残り、JSON への変換時に重複が生じる。一方、`{"x": 1, "x": 2}` や `{1: "a", True: "b"}` は辞書の作成時点で一つの項目になる。シリアライザは入力時点で残っている項目だけを扱う。

### 4.4 書式

| ID | 要求 |
| --- | --- |
| FMT-01 | `indent=None` では自動改行を行わない。指定時は空でない配列・オブジェクトの各要素の前と閉じ括弧の前に LF を挿入する。正整数はその数の半角空白、文字列はその文字列を深さ分繰り返す。`0`、負の整数、空文字列では改行だけを行う。 |
| FMT-02 | `separators=None` で `indent=None` のときは `(", ", ": ")`、それ以外のインデントでは `(",", ": ")` を使う。明示した2要素のタプルは要素間、名前と値の間の順で適用する。指定された区切り文字内の空白は保持する。 |
| FMT-03 | 文字列の `indent` には JSON の空白4種だけを許す。要素間にはカンマ1個、名前と値の間にはコロン1個が必要で、前後には同じ4種の空白だけを許す。書式の型・内容は、入力が単一の数値でも最初の出力前に検証する。 |

## 5. 失敗時の動作

| ID | 条件 | 要求 |
| --- | --- | --- |
| ERR-01 | 未対応の値・キー、余分な位置引数、選択したクラスが受け取れないキーワード | 対応する拡張や除外の指定がなければ `TypeError`。 |
| ERR-02 | 書式指定の誤り | `indent` の型、`separators` 自体や要素の型が不適切なら `TypeError`。タプルの長さ、空白や記号が不正なら `ValueError`。 |
| ERR-03 | `check_circular=True` | 現在の変換経路にある同一のコンテナまたはカスタム変換対象に再び到達した時点で `ValueError`。別の枝で同じ値を再利用する場合には成功する。 |
| ERR-04 | `check_circular=False`、深い入れ子、巨大整数 | `False` では循環検査を省略し、循環入力の処理完了を保証しない。コンテナの走査は Python の再帰上限に依存しない。変換処理からの `RecursionError` や整数の10進変換制限による `ValueError` は伝播させる。上限を変更しない。 |
| ERR-05 | 変換関数や出力先が失敗 | 元の例外を呼び出し側へ伝える。`write` がなければ `AttributeError`、`io.BytesIO` への文字列書き込みは `TypeError`。エラー後に処理を継続しない。 |
| ERR-06 | 逐次出力中の失敗 | `iterencode()` の反復中にも例外が起きる。既に返した断片や `dump()` が書き込んだ部分は取り消さない。次の呼び出しに前回の循環検出や名前の重複判定の状態を残さない。 |
| ERR-07 | `allow_duplicate_keys=False` で名前が重複 | 重複した項目の名前を出力する前に `ValueError` を送出し、その項目の値を変換しない。逐次出力で既に書き込んだ部分には ERR-06 を適用する。 |

`dump()` を同じストリームに繰り返しても、文書を自動で配列化したり、文書間に改行を挿入したりしない。変換エラーによる部分出力を避ける方法として、`dumps()` が成功してから書き込む手順を案内する。書き込み自体が失敗した場合の復旧は呼び出し側が担う。

## 6. 非機能要件と配布条件

| ID | 要求 | 確認方法 |
| --- | --- | --- |
| Q-01 | 型判定、文字列と数値の表現、コンテナの走査、名前の重複判定、書式、循環検査、出力先の制御を個別に検証できるように分ける。公開 API 間で変換規則を共有する。 | 設計レビューで各責務の担当を示す。エスケープや数値変換など、独立した規則を単体で検証する。 |
| Q-02 | 純 Python で実装し、実行時の外部依存を持たない。標準の `json` にシリアライズを委譲しない。 | 依存メタデータと実装を確認し、開発用パッケージがない環境で利用例を実行する。比較テストでは `json` を使用できる。 |
| Q-03 | `dump()` と `iterencode()` は文書全体の完成を待たずに出力を開始できるようにする。 | 配列の後方に置いた未対応値の変換より先に、最初の断片が観測できることを確かめる。単一の長い文字列やキーのソートに必要なメモリは別途計測する。 |
| Q-04 | 入力を変更せず、変換ごとに状態を分離する。 | ソート実行後に元の辞書の順序を比較する。同じエンコーダで反復を交互に進め、片方の中断や例外が他方に影響しないことを確かめる。 |
| Q-05 | 公開 API に型情報を付け、同梱する。独立した文書は日本語、コード内の説明は英語に統一する。 | インストール後に型検査と利用例の実行を行う。README、API リファレンス、コメント、docstring を確認する。 |
| Q-06 | 配布物は wheel とソース配布物（sdist）とする。配布メタデータのライセンス式を `ISC` とし、著作権表示を記入した ISC ライセンス原文を双方に同梱する。 | 両配布物の内容とメタデータを確認する。それぞれを別のクリーンな環境にインストールし、`import jsongreipr` と公開 API の基本動作を検証する。 |
| Q-07 | 対応する各 Python バージョンで仕様準拠、互換性、回帰の各テストを行う。 | 第7節の結果をバージョン別に記録する。性能は同一入力で実行時間とピークメモリを測り、比較条件を残す。 |

## 7. 受入条件

### 7.1 判定方法

1. **仕様準拠**　期待文字列、数値の字句、必須エスケープ、BOM の不在、UTF-8 への変換可否を確認する。さらに `json.loads()` の `parse_constant` に例外を送出する関数を渡し、非標準の数値トークンを見逃さないようにする。名前の重複は `object_pairs_hook=list` で得たペア列を調べて検出する。
2. **互換性**　第2節の差分を除き、同じ Python 上の `json` と設定をそろえて出力文字列および例外の型を比較する。標準側には `allow_duplicate_keys` を渡さない。名前が重複する入力では `allow_duplicate_keys=True` の出力を標準側と比較し、既定時の拒否は独立に検証する。
3. **一貫性**　組み込みの変換処理について、`dumps()`、`dump()`、`encode()`、`iterencode()` の4経路で成功結果または例外の型を確認する。実行環境の上限に依存するケースは経路別に判定する。断片列は最後まで消費する。`allow_nan` と `allow_duplicate_keys` の既定値は引数を省略して検証する。
4. **回帰防止**　代表例に加え、文字列、有限数、入れ子の組み合わせを生成して検証する。往復比較は JSON で型が保たれる値と、一意な文字列キーを持つ辞書に限定する。

### 7.2 代表例

入力欄には `dumps(…)` に渡す引数を Python の記法で示す。出力欄には実際に得られるテキストを示す。`\n` などは出力に含まれるバックスラッシュと後続文字を表す。実際の改行を含む例は表の下に示す。

| 番号 | 入力と指定 | 期待する出力または例外 | 対応要求 |
| --- | --- | --- | --- |
| T01 | `None` | `null` | VAL-01, VAL-02 |
| T02 | `(True, False, None, [], {})` | `[true, false, null, [], {}]` | VAL-02, VAL-05, VAL-06 |
| T03 | `[2**53 + 1, -0.0, 1e-9]` | `[9007199254740993, -0.0, 1e-09]` | VAL-03 |
| T04 | `{"日": "😀"}` | `{"\u65e5": "\ud83d\ude00"}` | STR-01, STR-02 |
| T05 | `{"日": "😀"}, ensure_ascii=False` | `{"日": "😀"}` | STR-02, STR-04 |
| T06 | `'"\n\\\x00\x1f/\x7f'` | `"\"\n\\\u0000\u001f/\u007f"` | STR-01, STR-02 |
| T07 | `"\ud800", ensure_ascii=False` | `"\ud800"` | STR-03, STR-04 |
| T08 | `[float("nan")]` | `ValueError` | VAL-04 |
| T09 | `{float("inf"): 1}, skipkeys=True` | `ValueError` | VAL-04, KEY-02 |
| T10 | `[float("nan"), float("inf"), -float("inf")], allow_nan=True` | `[NaN, Infinity, -Infinity]`（非標準） | VAL-04 |
| T11 | `{None: 1, False: 2, -0.5: 3}` | `{"null": 1, "false": 2, "-0.5": 3}` | KEY-01 |
| T12 | `{(0,): object(), "a": 1}, skipkeys=True` | `{"a": 1}` | KEY-02, EXT-01 |
| T13 | `{(0,): 1}, skipkeys=True, indent=2` | `{}` | KEY-02, FMT-01 |
| T14 | `{10: 1, 2: 4}, sort_keys=True` | `{"2": 4, "10": 1}` | KEY-03 |
| T15 | `{(0,): 1, "a": 2}, skipkeys=True, sort_keys=True` | `TypeError` | KEY-03 |
| T16 | `{1: "a", "1": "b"}` | `ValueError` | KEY-04, ERR-07 |
| T17 | `{"b": [1, 2], "a": 3}, separators=(",", ":")` | `{"b":[1,2],"a":3}` | KEY-03, FMT-02 |
| T18 | `1, indent="--"` | `ValueError` | FMT-03, ERR-02 |
| T19 | `[1, 2], separators=("/", ":")` | `ValueError` | FMT-03, ERR-02 |
| T20 | `object(), default=lambda o: "null"` | `"null"` | EXT-02 |
| T21 | `object(), default=lambda o: float("-inf")` | `ValueError` | EXT-02, VAL-04 |
| T22 | `object(), default=lambda o: o` | `ValueError` | EXT-02, ERR-03 |
| T23 | `{(0,): 1}, default=str` | `TypeError` | EXT-01, ERR-01 |
| T24 | `b"data"` | `TypeError` | API-05, ERR-01 |

T07 の入力文字列は1符号位置である。出力は引用符2文字とエスケープ6文字を合わせた8文字の ASCII テキストとなる。

**T25　入れ子の整形（FMT-01、FMT-02）**

`dumps({"a": [1, 2], "b": {}}, indent=2)` の期待結果を示す。閉じ波括弧の直後で出力は終わる。

```json
{
  "a": [
    1,
    2
  ],
  "b": {}
}
```

### 7.3 複数の操作を伴う検証

| 番号 | 条件と期待結果 | 対応要求 |
| --- | --- | --- |
| T26 | `io.StringIO` を用いて4経路の出力を照合する。`dump()` の戻り値は `None` で、書き込み後も出力先は開いている。 | API-01, API-02, API-03 |
| T27 | `cls` 側で追加キーワードを受け取り、`default()` でその値を返す。さらに `default` 引数に関数を指定したときは関数の戻り値が使われる。 | API-04, API-05, EXT-01 |
| T28 | `x = [1]` として `[x, x]` の出力は `[[1], [1]]`。続いて `x.append(x)` で自己参照を作ると `ValueError`。末尾の参照を取り除いた後、同じエンコーダで再び成功する。 | ERR-03, ERR-06, Q-04 |
| T29 | 先頭の断片を書き込んだ後で `write` が `OSError` を送出したら同じ例外が伝わり、その後の書き込みを行わない。変換関数の独自例外でも同様に停止する。 | ERR-05, ERR-06, Q-03 |
| T30 | `IntEnum` の整数値 `1` を `1` として出力する。Python 3.15 を対象にする場合は `frozendict(a=1)` と `{"a": 1}` の出力も照合する。 | VAL-06, VAL-07 |
| T31 | 再帰上限を超える深さの入れ子を各公開 API で変換し、期待する出力と一致することを確認する。整数の桁数制限が有効なら、超過時に `ValueError` となることも確認する。いずれも上限の設定値が変わらないことを確かめる。 | ERR-04 |
| T32 | 3種類の非有限数について、最上位、配列の中、辞書キー、`default` の戻り値の各位置を4経路で検証する。既定では全48通りで `ValueError` となる。 | API-01, API-02, API-03, VAL-04, EXT-02 |

### 7.4 名前の重複に関する検証

T16 で既定の動作を確認し、同じ入力に `allow_duplicate_keys=False` を明示した場合も同じ例外になることを確認する。以下の入力欄は第7.2節と同じ記法で示す。

| 番号 | 入力と指定 | 期待する出力または例外 | 対応要求 |
| --- | --- | --- | --- |
| T33 | `{1: "a", "1": "b"}, allow_duplicate_keys=True` | `{"1": "a", "1": "b"}` | KEY-04 |
| T34 | `{"x": {None: 1, "null": 2}}, skipkeys=True` | `ValueError` | KEY-01, KEY-05, KEY-07 |
| T35 | `{"x": [{"x": 1}, {"x": 2}]}` | `{"x": [{"x": 1}, {"x": 2}]}` | KEY-07 |
| T36 | `object(), default=lambda o: {True: 1, "true": 2}` | `ValueError` | EXT-02, KEY-07 |
| T37 | `{1: "a", "1": "b"}, sort_keys=True` | `TypeError` | KEY-03, KEY-05 |
| T38 | `{float("inf"): 1, "Infinity": 2}, allow_nan=True` | `ValueError` | VAL-04, KEY-04 |
| T39 | `{"😀": 1, "\ud83d\ude00": 2}, ensure_ascii=False` | `ValueError` | STR-03, KEY-06 |
| T40 | `{"é": 1, "e\u0301": 2}` | `{"\u00e9": 1, "e\u0301": 2}` | KEY-06 |

T33 では `object_pairs_hook=list` で復元した結果が `[("1", "a"), ("1", "b")]` になることも確かめる。T39 は `ensure_ascii=True` でも同じ結果となる。

**T41　逐次出力と再利用（ERR-06、ERR-07、Q-04）**

`{1: "a", "1": object()}` に呼び出し回数を記録する `default` を指定する。既定では `ValueError` となり、`default` の呼び出し回数はゼロで、出力済みの断片に2個目の名前は含まれない。失敗後、同じエンコーダで `{"1": "c"}` を正常に変換できることを確認する。

### 7.5 Phase 1 での比較調査

CPython 3.12.16 と 3.13.5 の標準 `json` で、引数、エスケープ、キー変換、書式、カスタム変換、循環参照、部分書き込みを確認した。T32 相当の48通りは、標準側に `allow_nan=False` を明示すると、両環境ともすべて `ValueError` となった。

T13 相当では 3.12.16 が `'{\n  \n}'`、3.13.5 が `'{}'` を返した。ここでは改行を Python の文字列リテラルで表した。

標準の `json` は両環境で、整数 `0` を深さ1,000の配列に入れると `dumps()` は成功し、`dump()` は `RecursionError` となった。Jsongreipr の T31 では、各公開 API が実行環境の再帰上限を超える入れ子を処理できることを確認する。

両環境で、T16 の入力を標準 `json` に渡すと4経路とも T33 の出力となり、二つの項目が順番に残った。Jsongreipr ではこの出力を得るために `allow_duplicate_keys=True` を指定する。

これらは標準ライブラリでの比較結果である。Jsongreipr 本体の受入試験は実装後に行う。

## 8. 後続工程に引き継ぐ事項

| 決定する時期 | 未確定事項 | 現時点の案 |
| --- | --- | --- |
| Phase 2　基本設計 | 名前の重複判定の実装方法 | 第2節の方針に従い、オブジェクトごとの状態管理と例外時の解放方法を設計する。逐次出力時に必要な追加メモリも評価する。 |
| Phase 2〜3　設計・環境構築 | 対応する Python と実行環境 | Python 3.11 以上を候補とし、初回は CPython 3.11〜3.15 で検証する。サポートを表明する範囲は検証結果と一致させる。 |
| Phase 3　配布設定 | 著作権表示 | ISC の採用は確定。著作権者名と対象年は配布設定時に確認する。ライセンス原文を維持し、説明を日本語で添える。 |
| Phase 6　品質保証 | 計測基準 | テストカバレッジは95%以上を目標候補とする。計測範囲を定義し、性能の合否基準はベンチマーク結果から決める。 |
| Phase 7〜8　公開準備 | 初回バージョンと配布先 | `0.1.0` と PyPI を候補とする。公開前に配布名 `jsongreipr` の利用可否を確認する。 |

## 9. 参照資料

| 資料 | 参照箇所と用途 |
| --- | --- |
| RFC 8259 | [第2〜5節](https://www.rfc-editor.org/rfc/rfc8259.html#section-2) 文法とデータ構造、[第6節](https://www.rfc-editor.org/rfc/rfc8259.html#section-6) 数値、[第7〜8節](https://www.rfc-editor.org/rfc/rfc8259.html#section-7) 文字列と UTF-8、[第10節](https://www.rfc-editor.org/rfc/rfc8259.html#section-10) 生成器の要件 |
| Python 標準ライブラリ `json` | [3.11 の関数仕様](https://docs.python.org/3.11/library/json.html#json.dump)、[3.14 のエンコーダと互換性](https://docs.python.org/ja/3.14/library/json.html#json.JSONEncoder)、[3.15 の型変換表](https://docs.python.org/3.15/library/json.html#json.JSONEncoder) |
| Python の組み込み型 | [整数と文字列の変換に関する桁数制限](https://docs.python.org/3.14/builtins/stdtypes.html#integer-string-conversion-length-limitation) |
| Python の命名・配布規約 | [PEP 8 のパッケージ名](https://peps.python.org/pep-0008/#package-and-module-names)、[PyPA のプロジェクトメタデータ仕様](https://packaging.python.org/en/latest/specifications/pyproject-toml/#license) |
| ISC ライセンス | [SPDX による識別子と原文](https://spdx.org/licenses/ISC.html) |
