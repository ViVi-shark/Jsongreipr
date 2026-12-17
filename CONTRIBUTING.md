# 開発ガイド

## 1. 環境を作る

[uv](https://docs.astral.sh/uv/) を用意し、`pyproject.toml` があるディレクトリで作業します。CI で使用する uv は 0.13.15 です。Python の構文と型検査の下限は 3.11 です。

```sh
uv sync --locked
uv run --locked python -c "import jsongreipr; print(jsongreipr.__all__)"
```

`uv sync --locked` は `uv.lock` と設定の一致を確認し、プロジェクトを編集可能な状態で `.venv` にインストールします。仮想環境を手動で有効化する必要はありません。Python のバージョンを選ぶ場合は `uv sync --locked --python 3.11` のように指定します。

実行時に外部パッケージは必要ありません。開発用パッケージは `[dependency-groups].dev` で管理します。変更時は `uv add --dev` または `uv remove --dev` を使用し、`pyproject.toml` と `uv.lock` の差分を一緒に確認します。ビルド環境では `[build-system]` の Hatchling を使用します。

## 2. 変更を検査する

```sh
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked coverage run -m pytest
uv run --locked coverage report
```

- ソースコードの整形には `uv run --locked ruff format .` を使います。仕様書のコード例は自動整形の対象外です。
- 型検査は `src`、`tests`、`scripts`、`benchmarks` を対象とし、利用者側の呼び出しを `tests/encoding/typing/public_api.py` でも確認します。
- カバレッジは本体の行と分岐を対象に測定します。各バージョンで行と分岐を合算した coverage.py のカバレッジ 95% 以上を必須とします。
- 手早くテストだけを実行するには `uv run --locked pytest -q` を使います。

### 機能別の構成

- `src/jsongreipr/__init__.py` は公開 API の入口、`src/jsongreipr/_encoding/` はシリアライザの非公開実装です。
- シリアライザの試験は `tests/encoding/`、性能測定は `benchmarks/encoding/` に配置します。
- 将来のデシリアライザでは `src/jsongreipr/_decoding/`、`tests/decoding/`、`benchmarks/decoding/` を追加します。双方から利用できる共通実装が必要になった時点でのみ `_common/` を追加します。
- 個別機能から公開 API の入口や別の個別機能への依存は避けます。将来の共通実装も個別機能に依存させません。

詳しくは [設計書の第2節](docs/jsongreipr-design.md#2-構成と依存関係) を参照してください。

### テストの配置

| ディレクトリ | 目的 |
| --- | --- |
| `tests/encoding/unit` | 関数・クラスの単体検証 |
| `tests/encoding/integration` | インストールされたパッケージと機能間の連携 |
| `tests/encoding/compatibility` | 標準ライブラリとの比較、公開シグネチャと独自設定の確認 |
| `tests/encoding/conformance` | RFC 8259 とプロジェクトの要件に基づく受入例 |
| `tests/encoding/typing` | 利用者から見た公開 API の静的型検査 |
| `tests/project` | パッケージ全体の公開名、メタデータ、モジュールの依存方向 |

拡張 API の検査は `tests/encoding/integration/test_extensions.py` と `tests/encoding/compatibility/test_custom_encoders.py` に配置します。変換関数や独自クラスに対する試験は、4経路の結果と同じ設定の継承を検証します。

新機能は [要求仕様書](docs/jsongreipr-requirements.md) の T 番号と [設計書](docs/jsongreipr-design.md) の V 番号から関連する条件を選び、テストを先に追加します。入力を生成して検証する場合は Hypothesis を使えます。標準の `json` はテストの比較対象にのみ使います。

### 性能測定

通常の CI は静的検査、全テスト、カバレッジ、配布物検査を必須とします。性能回帰は測定条件に依存するため、同一環境で [性能測定手順](benchmarks/encoding/README.md) に従って計測・比較します。

## 3. 配布物を作り、別環境で確認する

```sh
uv build --no-sources --no-create-gitignore
uv run --locked python scripts/check_dist.py
```

最初のコマンドは `dist/` にソース配布物を作り、そこから wheel をビルドします。2番目のコマンドは次の手順を実行します。

1. 各アーカイブのパッケージ内のソースと `py.typed` が現在の実装と一致し、ISC の原文が収録されていることを確認します。
2. wheel とソース配布物をそれぞれ別の一時仮想環境に、実行時の依存パッケージを追加せずインストールします。
3. プロジェクト外から隔離モードでインポートし、配布メタデータ、公開名、型情報を確認します。
4. 利用者側のサンプルをインストール先の型情報に対して mypy で検査します。

仮想環境の作成と配布物のビルドには、初回はパッケージを取得できるネットワークが必要です。ビルドしただけでは公開されません。

## 4. CI と変更時の注意

プロジェクトの `.github/workflows/ci.yml` では GitHub Actions を設定しています。ブランチへのプッシュ、プルリクエスト、手動実行で Linux の CPython 3.11〜3.15 と Windows・macOS の CPython 3.11・3.15 を検証対象とします。通常の CI の実行権限はリポジトリの読み取りに限定し、公開処理を含めません。

静的解析・配布物のビルドは Ubuntu で一度だけ実行し、共通ワークフロー `verify.yml` で同じ wheel・sdist の検証とテスト・カバレッジ計測を各環境で行います。macOS は1台のランナーで Python 3.11・3.15 を別々の仮想環境で順に検証します。タグの作成だけでは通常 CI を開始せず、リリース用ワークフローで改めて検証します。

macOS ARM64 ランナーの割り当て不足が続いている間は、通常 CI とリリース用 CI の既定のランナーを `macos-15-intel` とします。GitHub Actions の手動実行で `macos_arm64` を有効にすると、代わりに `macos-latest`（Apple Silicon）を使用して同じ検証を行います。通常の実行は Intel での検証であり、Apple Silicon での合格を意味しません。ランナーの供給状況が改善した時点で既定値を見直します。macOS のテストを省略したり、失敗を成功扱いしたりしません。

- 文書は日本語、ソースのコメントと docstring は英語にします。
- 公開名は `dump`、`dumps`、`JSONEncoder` です。公開 API を変更する場合は [公開 API 仕様書](docs/jsongreipr-api.md) とテストも更新します。
- `allow_nan` と `allow_duplicate_keys` の既定値はともに `False` です。
- `LICENSE` の著作権者名は ViVi です。公開前に著作権表示、バージョン、配布名の利用可否、対象 Python の検証結果を確認します。公開は通常 CI と分離した [リリース手順](docs/release-guide.md) に従います。
