# Jsongreipr

Python 標準ライブラリの `json` に準じた API を備える、純 Python 製の JSON シリアライザです。実行時の外部依存パッケージはありません。

0.1.1 では、文字列のエスケープ、コンテナの走査、全文の連結、重複キー検査の性能を改善しました。公開 API と既定の厳密な変換規則は変更していません。

## インストール

Python 3.11 以上の環境で次のようにインストールできます。

```sh
python -m pip install jsongreipr
python -m pip install --only-binary=:all: jsongreipr
```

純 Python の wheel（`py3-none-any`）とソース配布物（sdist）を提供します。上記の2番目のコマンドは wheel のみを使用します。リリース候補版は通常のインストールでは選択されない場合があるため、必要な場合は対象バージョンを明示してください。

## 使用例

```python
import io
import jsongreipr

data = {"name": "雪", "items": [1, True, None]}
assert jsongreipr.dumps(data, ensure_ascii=False) == (
    '{"name": "雪", "items": [1, true, null]}'
)

output = io.StringIO()
jsongreipr.dump(data, output, indent=2)
assert output.getvalue() == jsongreipr.JSONEncoder(indent=2).encode(data)
```

## 特徴

- `dump`、`dumps`、`JSONEncoder` を提供します。
- `allow_nan=False` により非有限数を既定で拒否します。
- `allow_duplicate_keys=False` により、文字列化後の JSON オブジェクト名の重複を既定で拒否します。
- `dump` と `iterencode` は逐次出力に対応します。変換中に失敗した場合、既に出力した部分は残ります。
- `default` や `cls` により独自型の変換を拡張できます。
- 型情報を同梱します。

CPython 3.11〜3.15 を対象とし、GitHub Actions では Linux の 3.11〜3.15 と Windows・macOS の 3.11、3.15 で検証します。macOS の自動検証には一時的に Intel ランナーを使用し、Apple Silicon での検証は手動実行時に選択できます。標準の `json` と比較して処理速度は遅くなる場合があります。また、設定や書式、サロゲートの扱いには意図的な差があります。デシリアライズ機能は提供していません。

## ライセンス

ISC License
