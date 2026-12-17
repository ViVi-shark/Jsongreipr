# Jsongreipr 拡張ガイド

Phase 5｜開発版 0.1.0.dev3

本書は Python の標準ライブラリ `json` のシリアライズ機能を拡張して利用している開発者を対象とする。公開 API の厳密な契約は [公開 API 仕様書](jsongreipr-api.md) に記載する。

## 1. 変換関数を渡す

対応していない型を、JSON で表現できる Python の値へ変換する。

```python
from datetime import date
from decimal import Decimal

import jsongreipr

def adapt(o: object) -> object:
    if isinstance(o, date):
        return o.isoformat()
    if isinstance(o, Decimal):
        return str(o)
    raise TypeError(f"Unsupported type: {type(o).__name__}")

data = {"date": date(2026, 12, 17), "price": Decimal("1.2300")}
assert jsongreipr.dumps(data, default=adapt) == (
    '{"date": "2026-12-17", "price": "1.2300"}'
)
```

この例では Decimal の値を文字列にしている。数値型のまま出力する機能や専用の日時形式を組み込むものではない。変換の方針は呼び出し側で決める。

文字列を返した場合も通常の JSON 文字列として引用される。生の JSON テキストを挿入するための手段ではない。変換関数は、対応していない値だけに呼ばれ、辞書キーには適用されない。

## 2. 独自エンコーダを作る

追加の設定を持ち、既存の設定に応じて変換を切り替えることもできる。

```python
from typing import Any

import jsongreipr

class ComplexEncoder(jsongreipr.JSONEncoder):
    def __init__(self, *, tag: str, **options: Any) -> None:
        super().__init__(**options)
        self.tag = tag

    def default(self, o: object) -> object:
        if isinstance(o, complex):
            label = "complex" if self.ensure_ascii else "複素数"
            return {"tag": self.tag, "type": label, "value": [o.real, o.imag]}
        return super().default(o)

assert jsongreipr.dumps(
    2 + 3j, cls=ComplexEncoder, tag="c", ensure_ascii=False
) == '{"tag": "c", "type": "複素数", "value": [2.0, 3.0]}'
```

`cls` には Jsongreipr の `JSONEncoder` を継承したクラスを渡す。追加のキーワードはコンストラクタに届けられる。独自の引数を取り除いた残りの設定は基底クラスの初期化へ渡す。

| 初期化後に参照できる属性 | 内容 |
| --- | --- |
| `skipkeys` | 未対応キーを除外する設定 |
| `ensure_ascii` | ASCII のみの出力を選ぶ設定 |
| `check_circular` | 循環参照の検査 |
| `allow_nan` | 非有限数の許可 |
| `sort_keys` | キーのソート |
| `allow_duplicate_keys` | JSON の名前の重複の許可 |
| `indent` | 指定された字下げ |
| `item_separator`、`key_separator` | 実効の区切り文字列 |

設定属性の取得方法は標準エンコーダに倣うが、代入は禁止する。例えば、非有限数の許可を切り替える場合は `JSONEncoder(allow_nan=True)` を新たに作る。

## 3. 優先順位と制約

- 明示的な `default` 引数があれば、サブクラスの `default` メソッドより優先される。
- `default` の戻り値についても、同じ書式、循環参照・重複キー・非有限数の検査を適用する。未対応型が返された場合は再び変換関数を呼ぶ。
- 同じカスタムオブジェクトが別の枝に現れることは許される。変換の途中で同じ対象に戻れば、循環参照として拒否される。
- 変換関数が保持する外部状態については、利用者が管理する。各変換の循環・重複判定の状態はライブラリが分離する。

```python
import jsongreipr

encoder = jsongreipr.JSONEncoder(default=str)
assert encoder.default(7) == "7"
assert encoder.encode(7) == "7"
assert encoder.encode(2 + 3j) == '"(2+3j)"'
```

`encoder.default(7)` を明示的に呼ぶ場合は指定した関数が使われる。通常の変換では対応済みの整数に変換関数を呼ばない。

## 4. 出力メソッドを上書きする場合

| 呼び出し | 選ばれるメソッド |
| --- | --- |
| `dumps(obj, cls=...)` | `encode(obj)` |
| `dump(obj, fp, cls=...)` | `iterencode(obj)` |
| 基底クラスの `encode(obj)` | `iterencode(obj)` の連結 |

`iterencode` は文字列のイテレータを返す。ジェネレータに限定しない。`dump` は出力先の `write` の戻り値を使用せず、出力先自身を閉じたりフラッシュしたりしない。書き込みが失敗した場合はそれ以上の断片を取得せず、反復を閉じられるなら閉じて元の例外を伝える。

出力方法そのものを置き換えた場合は、置き換えた実装で出力の妥当性を保証する必要がある。一般的な型変換では `default` の利用を推奨する。

## 5. 標準ライブラリからの移行

1. 継承元と呼び出し先を `jsongreipr` に変更する。
2. 独自の初期化処理で、追加設定 `allow_duplicate_keys` を受け取って基底クラスに渡せることを確認する。
3. 非有限数と重複した JSON の名前が既定で拒否されることを確認する。
4. 既存コードが設定に再代入したり、非公開引数 `_one_shot` などに依存したりしていないことを確認する。
5. 既存の利用例とテストを実行する。

標準の `json.JSONEncoder` を継承したクラスの無変更での利用は保証しない。拡張点の契約を実装せずに渡した場合、特に独自の重複拒否設定を受け取れない場合はエラーになる。検査を黙って無効化することはしない。

書式の妥当性、サロゲート、全項目を除外した辞書の出力にも差がある。詳細は [要求仕様書](jsongreipr-requirements.md) と [公開 API 仕様書](jsongreipr-api.md) に従う。
