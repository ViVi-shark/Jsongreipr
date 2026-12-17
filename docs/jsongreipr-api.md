# Jsongreipr 公開 API 仕様書

**第2版（Phase 5　拡張 API 改訂）**　｜　2026年12月17日　｜　基準文書『Jsongreipr 要求仕様書』第2版

公開名は `jsongreipr.dump`、`jsongreipr.dumps`、`jsongreipr.JSONEncoder` の三つとする。本書は実装時に守る契約を定める。掲載例の出力は受入時の期待値である。

## 1. 使い分け

| 目的 | 呼び出し | 成功時の結果 |
| --- | --- | --- |
| 文字列を得る | `jsongreipr.dumps(obj)` | JSON テキストを表す `str` |
| ファイルなどに書き込む | `jsongreipr.dump(obj, fp)` | `fp.write()` に文字列を順次渡し、`None` を返す |
| 設定を再利用する | `encoder = jsongreipr.JSONEncoder(...)` | 設定を保持するインスタンス |
| 同じ設定で文字列を得る | `encoder.encode(o)` | `str` |
| 断片ごとに処理する | `encoder.iterencode(o)` | `str` のイテレータ |
| 独自型を変換する | `encoder.default(o)` をオーバーライド | 再び変換対象になる Python の値。基底実装は `TypeError` |

```python
import io
import jsongreipr

data = {"name": "雪", "active": True}
encoder = jsongreipr.JSONEncoder(ensure_ascii=False)
expected = '{"name": "雪", "active": true}'

assert encoder.encode(data) == expected
assert "".join(encoder.iterencode(data)) == expected
assert jsongreipr.dumps(data, ensure_ascii=False) == expected

stream = io.StringIO()
assert jsongreipr.dump(data, stream, ensure_ascii=False) is None
assert stream.getvalue() == expected
assert not stream.closed
```

### 既定の動作で特に注意する点

- **非有限数**　`allow_nan=False`。NaN、正の無限大、負の無限大に対して `ValueError` を送出する。
- **名前の重複**　`allow_duplicate_keys=False`。辞書キーを JSON の名前に変換してから、同じオブジェクト内での重複に対して `ValueError` を送出する。
- **逐次出力**　途中でエラーになった場合、すでに渡した文字列は残る。変換を完了してから保存したい場合は `dumps()` を先に呼ぶ。保存処理自体の失敗には呼び出し側で対処する。

## 2. 型とシグネチャ

以下は型注釈付きの宣言である。`_TextWriter` と `_Default` は説明と型検査に用いる内部名で、公開名に含めない。`obj`、`fp`、`o` は位置引数とキーワード引数のどちらでも指定できる。オプションはすべてキーワード専用とする。

```python
from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Protocol

class _TextWriter(Protocol):
    def write(self, text: str, /) -> object: ...

_Default = Callable[[object], object]

def dump(
    obj: object, fp: _TextWriter, *,
    skipkeys: bool = False,
    ensure_ascii: bool = True,
    check_circular: bool = True,
    allow_nan: bool = False,
    cls: type[JSONEncoder] | None = None,
    indent: int | str | None = None,
    separators: tuple[str, str] | None = None,
    default: _Default | None = None,
    sort_keys: bool = False,
    allow_duplicate_keys: bool = False,
    **kw: object,
) -> None: ...

def dumps(
    obj: object, *,
    skipkeys: bool = False,
    ensure_ascii: bool = True,
    check_circular: bool = True,
    allow_nan: bool = False,
    cls: type[JSONEncoder] | None = None,
    indent: int | str | None = None,
    separators: tuple[str, str] | None = None,
    default: _Default | None = None,
    sort_keys: bool = False,
    allow_duplicate_keys: bool = False,
    **kw: object,
) -> str: ...

class JSONEncoder:
    def __init__(
        self, *,
        skipkeys: bool = False,
        ensure_ascii: bool = True,
        check_circular: bool = True,
        allow_nan: bool = False,
        sort_keys: bool = False,
        indent: int | str | None = None,
        separators: tuple[str, str] | None = None,
        default: _Default | None = None,
        allow_duplicate_keys: bool = False,
    ) -> None: ...

    def encode(self, o: object) -> str: ...
    def iterencode(self, o: object) -> Iterator[str]: ...
    def default(self, o: object) -> object: ...

    @property
    def skipkeys(self) -> bool: ...
    @property
    def ensure_ascii(self) -> bool: ...
    @property
    def check_circular(self) -> bool: ...
    @property
    def allow_nan(self) -> bool: ...
    @property
    def sort_keys(self) -> bool: ...
    @property
    def allow_duplicate_keys(self) -> bool: ...
    @property
    def indent(self) -> int | str | None: ...
    @property
    def item_separator(self) -> str: ...
    @property
    def key_separator(self) -> str: ...
```

`_TextWriter` は `write(text)` を位置引数で呼べる出力先を表す。戻り値を利用しない。出力先は、渡された文字列全体を受け取るか、書き込み失敗時に例外を送出するものとする。ファイルを開く処理、文字コード、`flush()`、`close()` は呼び出し側が管理する。

## 3. 引数の契約

| 引数 | 既定値 | 動作 |
| --- | --- | --- |
| `skipkeys` | `False` | 未対応の型のキーに対し `TypeError`。`True` ならその項目全体を飛ばす。重複や非有限数の検査には影響しない。 |
| `ensure_ascii` | `True` | U+007F 以上をエスケープする。`False` でも引用符、逆斜線、制御文字、サロゲート符号位置をエスケープする。 |
| `check_circular` | `True` | 現在の変換経路で再び同じ対象を処理しようとしたら `ValueError`。`False` で検査を省略すると、循環入力の走査が停止せず、メモリを消費し続けることがある。 |
| `allow_nan` | `False` | `True` なら `NaN`、`Infinity`、`-Infinity` を許す。これらを数値として含む出力は標準 JSON の範囲外となる。 |
| `allow_duplicate_keys` | `False` | `True` なら同名の項目を順にすべて残す。Jsongreipr 独自の引数。 |
| `sort_keys` | `False` | 既定では入力順。`True` なら各辞書の元のキーを昇順に並べてから、未対応キーの除外と文字列化を行う。 |
| `indent` | `None` | 既定では自動改行なし。正の整数は階層ごとの空白数、文字列は繰り返す字下げ。`0`、負数、空文字列では改行だけを挿入する。 |
| `separators` | `None` | 要素間、名前と値の間の順に区切り文字列を指定する。既定は `indent=None` で `(", ", ": ")`、それ以外は `(",", ": ")`。 |
| `default` | `None` | 未対応の値を変換する1引数の関数。明示した場合はサブクラスの `default()` より優先する。 |
| `cls` | `None` | 関数のみ。`None` なら `JSONEncoder`、指定時はそのサブクラスを使う。 |
| `**kw` | 追加指定なし | 関数のみ。追加のキーワードを選択したクラスに渡す。クラスが受け取れない場合は `TypeError`。 |

### エンコーダの設定の参照

`JSONEncoder` では `skipkeys`、`ensure_ascii`、`check_circular`、`allow_nan`、`sort_keys`、`allow_duplicate_keys`、`indent`、`item_separator`、`key_separator` を読み取り専用属性として参照できる。サブクラスもこれらの属性を利用できる。

- `indent` は初期化時に指定した値を返す。
- `item_separator` と `key_separator` は既定値を解決した実効値を返す。
- 設定を変更する場合は別のエンコーダを生成する。標準ライブラリのように属性へ再代入する操作はサポートしない。書式検証を迂回させず、進行中の反復に影響を与えないための方針である。

### 書式と文字コード

`indent` の文字列に使えるのは半角空白、タブ、LF、CR だけである。`separators` は文字列2個のタプルとし、1個目はカンマ、2個目はコロンをそれぞれ一つだけ含み、その前後に同じ4種類の空白を許す。単一値の変換でも最初の出力前に検証する。

```python
import jsongreipr

data = {"b": [True, None], "a": 1}
assert jsongreipr.dumps(data, sort_keys=True, separators=(",", ":")) == (
    '{"a":1,"b":[true,null]}'
)
assert jsongreipr.dumps([1, 2], indent=2) == "[\n  1,\n  2\n]"
assert jsongreipr.dumps("😀") == r'"\ud83d\ude00"'
```

1回の変換で出力するのは一つの値である。文書先頭の BOM、末尾の改行、次の文書との区切りは付けない。外部と交換するときは BOM なしの UTF-8 を使う。`ensure_ascii=False` でも、単独のサロゲートを含む入力の相互運用性には注意が必要である。

## 4. 型変換と名前の重複

| 入力の型・値 | JSON での表現 |
| --- | --- |
| `None`、`True`、`False` | `null`、`true`、`false` |
| `str` | 文字列。必須のエスケープは名前と値に共通 |
| `int`、`float`、それらを継承する列挙型 | 数値。負のゼロを維持し、整数を浮動小数点数に変換しない |
| `list`、`tuple` | 要素の順序を保った配列 |
| `dict`、対象環境に存在する組み込みの `frozendict` | オブジェクト。すべての項目を除外した場合も `{}` |
| その他 | `default` による変換を試みる。変換手段がなければ `TypeError` |

最上位の値にも同じ規則が適用される。対応型の派生型は基底型として処理する。`bytes`、`set`、`Decimal`、日時型、任意のイテレータの暗黙の変換は行わない。

### どのキーが重複するか

`str` はその内容を名前とする。数値、真偽値、`None` は値として出力するときの綴りを名前とする。`default` はキーに適用しない。名前は大文字と小文字を区別し、Unicode 正規化を行わずに UTF-16 符号単位列で比較する。

| 入力と指定 | 判定結果 |
| --- | --- |
| `{1: "a", "1": "b"}` | 同じ名前 `"1"` なので `ValueError` |
| `{None: 1, "null": 2}` | 同じ名前 `"null"` なので `ValueError` |
| `{1: "a", "1": "b"}` に `sort_keys=True` | 元のキー同士を比較できず、重複判定より先に `TypeError` |
| `{"x": {"x": 1}}` | 名前の範囲が異なるため成功 |
| `{"😀": 1, "\ud83d\ude00": 2}` | 同じ符号単位列なので `ensure_ascii` にかかわらず `ValueError` |
| `{"é": 1, "e\u0301": 2}` | 異なる符号単位列なので成功 |

Python の辞書を作る段階で同じキーにまとめられた項目は検出できない。たとえば `{1: "a", True: "b"}` はシリアライザに届いた時点で1項目である。

```python
import jsongreipr

data = {1: "a", "1": "b"}
try:
    jsongreipr.dumps(data)
except ValueError:
    pass
else:
    raise AssertionError("Expected a duplicate name error")

assert jsongreipr.dumps(data, allow_duplicate_keys=True) == '{"1": "a", "1": "b"}'
```

`allow_duplicate_keys=True` では受信側が同名の値を一つだけ残すことがある。非有限数の扱いは別に指定する。たとえば `{float("inf"): 1, "Infinity": 2}` は、`allow_nan=True` だけを指定しても名前が重複するため失敗する。

## 5. 拡張の契約

`default` は変換可能な Python の値を返す。返した文字列にも引用符を付ける。入れ子、循環参照、重複する名前、非有限数の扱いは元の設定を引き継ぐ。処理できない値は `TypeError` を送出するか、基底実装に委ねる。

```python
import jsongreipr

class ComplexEncoder(jsongreipr.JSONEncoder):
    def default(self, o: object) -> object:
        if isinstance(o, complex):
            return [o.real, o.imag]
        return super().default(o)

assert jsongreipr.dumps(2 + 3j, cls=ComplexEncoder) == "[2.0, 3.0]"
assert jsongreipr.dumps(2 + 3j, cls=ComplexEncoder, default=str) == '"(2+3j)"'
assert jsongreipr.dumps(object(), default=lambda o: "null") == '"null"'
```

`default` 引数が `None` 以外の場合、標準のエンコーダと同様にその関数をインスタンスの `default` に設定する。直接 `encoder.default(o)` を呼ぶ場合も指定した関数が使われる。呼び出し可能オブジェクトの真偽値は判定しない。引数を省略した場合はクラスの `default` メソッドを使う。通常のエンコード処理は各 `iterencode()` の開始時に変換関数を取得し、反復ごとに保持する。

`cls` のコンストラクタには `allow_duplicate_keys` を含む全設定と追加のキーワードを渡す。サブクラスが独自の引数を受け取る場合は、残りを `super().__init__(**kw)` に渡す。`dumps()` は `encode()`、`dump()` は `iterencode()` を呼ぶ。一方だけを上書きすると両者の結果が異なる場合がある。出力処理自体を置き換える場合は、置き換えた側で妥当性を保証する。

## 6. 例外と出力の扱い

| 条件 | 結果 |
| --- | --- |
| 未対応の型、比較不能なキー、シグネチャに合わない引数、書式引数の型違い | `TypeError` |
| 非有限数の拒否、名前の重複、検出した循環参照、書式の長さや文字の違反 | `ValueError` |
| 利用者の変換処理などが再帰上限に到達、または整数の10進変換制限に到達 | それぞれ `RecursionError` または `ValueError` |
| 出力先に `write` がない、または `io.BytesIO` に書こうとした | それぞれ `AttributeError` または `TypeError` |
| 利用者の変換関数、比較、書き込みが例外を送出 | 処理を停止して元の例外を伝える。反復終了のための `StopIteration` については下記参照 |

`iterencode()` では反復の途中でエラーが起きることがある。重複した項目の名前は出力せず、その値にも `default` を呼ばない。エラー後に同じエンコーダで新しい変換を開始できる。

配列とオブジェクトの走査に明示的なスタックを使うため、入れ子の深さは Python の再帰上限に制約されない。走査に必要なメモリは同時に開いているコンテナの数に応じて増える。

変換関数が未対応を表すときは `TypeError` を使用する。ジェネレータの内部に `StopIteration` が漏れた場合は、[Python の例外規則](https://docs.python.org/3.11/library/exceptions.html#StopIteration) により元の例外を原因に持つ `RuntimeError` となる。

### 標準ライブラリから移行する際の確認事項

標準の [`json`](https://docs.python.org/ja/3.14/library/json.html) と比べると、非有限数の既定値、重複チェック、書式の検証、サロゲートの扱い、全項目を除外した辞書の表記に差がある。`allow_duplicate_keys` は標準側に渡せない。標準の `json.JSONEncoder` を継承している場合は、継承元を `jsongreipr.JSONEncoder` に変更し、独自の初期化処理が追加の引数を受け取れるか確認する。断片の境界、書き込み回数、例外メッセージの全文、再帰上限に達する深さ、非公開引数 `_one_shot`、エンコーダの設定属性の変更は互換性の対象外とする。標準の `json.JSONEncoder` の派生クラスをそのまま `cls` に渡すことは保証しない。詳細な移行例は [拡張ガイド](jsongreipr-extension-guide.md) を参照する。
