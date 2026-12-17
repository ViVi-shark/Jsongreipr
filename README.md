# Jsongreipr

Python 標準の `json` に沿った API を持つ、純 Python 製の JSON シリアライザです。Python 3.11 以上を対象に開発しており、実行時の外部依存はありません。

**初回正式版（0.1.0）**では、単一値と入れ子の変換、エスケープ、書式設定、循環参照と重複キーの検出、逐次出力を利用できます。TestPyPI ではリリース候補版 `0.1.0rc3` を試験公開しています。0.x 系ではインタフェースの詳細が変更される可能性があります。

## インストール

PyPI では純 Python の wheel（`py3-none-any`）とソース配布物（sdist）を提供します。wheel のみを使用する場合は次のように指定します。

```sh
python -m pip install --only-binary=:all: jsongreipr
```

ソースからインストールする場合は、リポジトリを取得し、Python 3.11 以上の仮想環境でインストールしてください。

```sh
git clone https://github.com/ViVi-shark/Jsongreipr.git
cd Jsongreipr
python -m pip install .
```

CPython 3.11〜3.15 を対象とし、GitHub Actions では Linux の 3.11〜3.15 と Windows・macOS の 3.11、3.15 で検証を行います。macOS の自動検証には一時的に Intel ランナーを使用し、Apple Silicon での検証はワークフローの手動実行時に選択できます。

## 基本的な使い方

```python
import io
import jsongreipr

data = {"name": "雪", "items": [1, True, None]}
text = jsongreipr.dumps(data, ensure_ascii=False)
assert text == '{"name": "雪", "items": [1, true, null]}'

stream = io.StringIO()
jsongreipr.dump(data, stream, indent=2)
encoder = jsongreipr.JSONEncoder(indent=2)
assert stream.getvalue() == "".join(encoder.iterencode(data))
```

`dumps` は全文を文字列で返し、`dump` は `write(str)` を持つ出力先へ順に書き込みます。出力途中でエラーが発生すると、書き込んだ部分は残ります。変換の成功を確認してから書き込む場合は `dumps` を使います。

## 独自型の変換

`default` に変換関数を渡すか、`JSONEncoder` のサブクラスを使います。変換関数の戻り値にも、元の変換設定と名前の重複検査が適用されます。

```python
from decimal import Decimal
import jsongreipr

class DecimalEncoder(jsongreipr.JSONEncoder):
    def default(self, o: object) -> object:
        if isinstance(o, Decimal):
            return str(o)
        return super().default(o)

assert jsongreipr.dumps(Decimal("1.2300"), cls=DecimalEncoder) == '"1.2300"'
```

エンコーダの設定はサブクラスから読み取れます。設定を変更する場合は別のエンコーダを作成してください。標準ライブラリからの移行は [拡張ガイド](docs/jsongreipr-extension-guide.md) を参照してください。

## 既定で拒否する入力

- **非有限数**　`allow_nan=False` が既定です。NaN と正負の無限大には `ValueError` を送出します。`True` で非有限数を値として出力すると、標準 JSON の文法から外れます。
- **名前の重複**　`allow_duplicate_keys=False` が既定です。たとえば `{1: "a", "1": "b"}` の二つの名前はどちらも `"1"` になるため、`ValueError` を送出します。`True` で両方を出力できますが、受信側が値を一つだけ残す場合があります。
- **循環参照**　`check_circular=True` が既定です。親に戻る参照は拒否します。同じオブジェクトが別の枝に現れる場合は変換できます。

## 開発を始める

[uv](https://docs.astral.sh/uv/) を用意し、プロジェクトのルートで実行します。

```sh
uv sync --locked
uv run --locked pytest
uv run --locked python -c "import jsongreipr; print(jsongreipr.dumps([1, True, None]))"
```

検査、ビルド、インストール確認の手順は [開発ガイド](CONTRIBUTING.md) にあります。性能測定の方法と回帰検出基準は [性能測定手順](benchmarks/encoding/README.md) にあります。

## 仕様と設計

シリアライザの内部実装は `src/jsongreipr/_encoding/` にまとめています。将来のデシリアライザは別の内部パッケージに実装する予定です。現時点ではデシリアライズ API は提供していません。

- [要求仕様書](docs/jsongreipr-requirements.md)
- [基本設計・詳細設計書](docs/jsongreipr-design.md)
- [公開 API 仕様書](docs/jsongreipr-api.md)
- [拡張ガイド](docs/jsongreipr-extension-guide.md)

## 公開・保守

- [変更履歴](CHANGELOG.md)
- [セキュリティ方針](SECURITY.md)
- [リリース手順](docs/release-guide.md)

## ライセンス

[ISC](LICENSE) を採用します。著作権者は ViVi です。
