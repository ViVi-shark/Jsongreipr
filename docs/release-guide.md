# リリース手順

初回正式版 `0.1.0` は GitHub と PyPI に公開し、公開元からのインストール検証を完了した。候補版 `0.1.0rc3` は GitHub と TestPyPI に公開済みである。以下の手順で新しいバージョンの検証と公開を行う。コマンド例の `0.1.1` は対象のバージョンに置き換える。

## 1. 公開先を確定する

GitHub の公開先は [ViVi-shark/Jsongreipr](https://github.com/ViVi-shark/Jsongreipr)、既定ブランチは `main` である。

- リポジトリへの公開権限と、著作権表示の確認を行う。Phase 7 で `LICENSE` の名義は ViVi と確定した。
- GitHub で公開するリポジトリを準備し、既定ブランチを決定する（`main` を推奨）。
- Secrets、従来の作業用ディレクトリ、仮想環境、キャッシュ、過去の配布物などをコミットしない。配布物は GitHub Release の添付ファイル、または PyPI から提供する。
- PyPI と TestPyPI で配布名 `jsongreipr` を再確認し、それぞれのアカウントが新規プロジェクトを作成できること、または所有権を持つことを確認する。

2026年12月17日の確認結果は次のとおりだった。公式 JSON API に直接アクセスし、対照として既存の `sampleproject` が HTTP 200 を返すことも確認した。

| 配布先 | 確認 URL | 結果 |
| --- | --- | --- |
| PyPI | [JSON API](https://pypi.org/pypi/jsongreipr/json) | HTTP 404 |
| TestPyPI | [JSON API](https://test.pypi.org/pypi/jsongreipr/json) | HTTP 404 |

この結果は既存プロジェクトをこの時点で確認できなかったことを示す。配布名の予約、登録可能性、将来の空き状況の保証ではない。Pending Publisher を作成しても名前が予約されるわけではないため、公開直前に確認する。

## 2. 公開メタデータ

`pyproject.toml` に次の公開メタデータを設定する。

```toml
[project.urls]
Repository = "https://github.com/ViVi-shark/Jsongreipr"
Issues = "https://github.com/ViVi-shark/Jsongreipr/issues"
Changelog = "https://github.com/ViVi-shark/Jsongreipr/releases"
```

公開先の URL は確定済みである。著作権者名は作者・連絡先などのメタデータと同一とは限らないため、作者のメールアドレスなども仮の値を登録しない。

GitHub 用の README はリポジトリの相対リンクを使用する。PyPI の長い説明は相対リンクに依存しない `docs/pypi-readme.md` を使う。公開対象は `py.typed` を含む wheel と sdist で、実行時の外部依存はない。wheel と sdist の Core Metadata は 2.4 に固定する。生成ツールの既定値で生成された 2.5 は、今回使用した Twine 6.2.0 が受理しなかったためである。2.4 は ISC のライセンス式を保持でき、配布物の検査を通過する。対応する Python は CPython 3.11〜3.15 を対象とし、候補版 `0.1.0rc3` では GitHub Actions で Linux・Windows・macOS の検証を完了した。正式版も全環境で改めて検証する。

## 3. GitHub の設定

通常の CI では Linux の CPython 3.11〜3.15、Windows・macOS の CPython 3.11 と 3.15 を対象とする。静的解析とビルドは Ubuntu に集約し、通常 CI とリリース用 CI は共通の `verify.yml` を参照する。macOS は1台のランナーで2つの Python バージョンを別々の仮想環境で検証する。タグ作成だけでは通常 CI は起動しない。

ARM64 ランナーの割り当て不足への一時的な対策として、macOS の既定ランナーは `macos-15-intel` とする。通常 CI・リリース用 CI とも手動実行時に `macos_arm64` を有効にすれば `macos-latest`（Apple Silicon）で検証できる。いずれの場合も macOS の2つの Python バージョンを含む全検証の合格を必須とする。Intel での合格を Apple Silicon での合格とはみなさず、供給状況が改善した時点で既定値を見直す。

以下を管理画面で設定する。

1. 既定ブランチの保護ルールまたはルールセットを設け、必要な CI の通過、レビュー、強制プッシュの禁止を設定する。
2. 公開タグ `v*` の作成・更新・削除権限を管理者・リリース担当者に限定する。
3. デフォルトのワークフロー権限を読み取り中心にし、別のワークフローからの権限拡大を避ける。
4. GitHub Environments に `testpypi` と `pypi` を作成する。公開タグだけを許可し、可能な場合はリリース担当者による承認を必須にする。複数人で管理する場合は自己承認を禁止し、管理者バイパスも制限する。単独管理の場合にも公開前の手動確認を行う。
5. GitHub の非公開脆弱性報告機能を有効にする。`SECURITY.md` の経路が利用可能であることを確認する。

環境を作成・保護する前に Trusted Publisher を登録しない。ワークフローは環境を参照するが、その環境の承認ルールは GitHub 側で管理しなければならない。

## 4. Trusted Publishing の登録

GitHub Actions と PyPI の OIDC による Trusted Publishing を採用する。長期間有効な PyPI API トークンを GitHub Secrets に保存する必要はない。

新規プロジェクトの場合、それぞれの配布先でアカウントの Publishing 設定から Pending Publisher を作成する。既存プロジェクトを利用する場合は、所有権を確認した上でそのプロジェクトの設定から登録する。PyPI と TestPyPI の登録は別々に行う。

| 設定項目 | TestPyPI | PyPI |
| --- | --- | --- |
| プロジェクト名 | `jsongreipr` | `jsongreipr` |
| GitHub 所有者 | `ViVi-shark` | `ViVi-shark` |
| リポジトリ | `Jsongreipr` | `Jsongreipr` |
| ワークフロー名 | `release.yml` | `release.yml` |
| Environment 名 | `testpypi` | `pypi` |

PyPI・TestPyPI の公開用ジョブだけが `id-token: write` を持つ。ビルド・テスト用ジョブに公開権限を与えず、PyPI・TestPyPI の公開用ジョブではリポジトリのコードを実行せず、同一ワークフローで検証済みの成果物だけを取得してアップロードする。GitHub Release への添付用ジョブだけに `contents: write` を与え、GitHub Actions が発行する一時トークンを用いる。

## 5. リリース前のローカル検査

```sh
uv sync --locked --group release
uv run --locked --group release ruff check .
uv run --locked --group release ruff format --check .
uv run --locked --group release mypy
uv run --locked --group release coverage run -m pytest
uv run --locked --group release coverage report
uv run --locked --group release python scripts/check_release.py --target pypi --tag v0.1.1 --repository ViVi-shark/Jsongreipr
uv build --no-sources --no-create-gitignore
uv run --locked --group release twine check --strict dist/jsongreipr-0.1.1*
uv run --locked --group release python scripts/check_dist.py
```

`scripts/check_release.py` の verify は公開設定の未確定項目を表示するが、配布物の検証を妨げない。公開対象を指定した場合は、正式な著作権表示、実際のリポジトリと URL、正しいタグに不足があれば処理を停止する。本番 PyPI には最終版のバージョンのみを許す。

`scripts/release_artifacts.py` は、対象ディレクトリに現在のバージョンの wheel と sdist の2ファイルがあり、他の配布物がないことを検査し、SHA-256 のマニフェストを書き出す。`verify` で同じファイルのハッシュを検証できる。uv が自動生成する内容が `*` の通常ファイル `.gitignore` だけは管理用ファイルとして除外する。CI では `--no-create-gitignore` を指定し、wheel と sdist のみを公開対象として取得する。古い配布物は別ディレクトリに退避し、公開対象に混在させない。

```sh
uv run --locked python scripts/release_artifacts.py write
uv run --locked python scripts/release_artifacts.py verify
```

## 6. タグから手動で実行する

`.github/workflows/release.yml` は push・pull request・タグ作成だけでは公開しない。`workflow_dispatch` によって明示的に開始し、対象リリースタグと次の選択肢を指定する。ワークフローを既定ブランチに配置してから実行する。

| target | 動作 |
| --- | --- |
| `verify`（既定） | リリースタグの検査、ビルド、メタデータ検査、チェックサム、全環境の検証。アップロードなし。 |
| `github` | 同じ検証の後、既存の GitHub Release に wheel、sdist、`SHA256SUMS` を添付する。PyPI・TestPyPI には送信しない。 |
| `testpypi` | GitHub Release に添付した同一の成果物を、保護した testpypi 環境を経由して TestPyPI に送信する。 |
| `pypi` | GitHub Release に添付した同一の成果物を、保護した pypi 環境を経由して最終版を PyPI に送信する。 |

タグは `v` + 配布バージョンとし、既定ブランチの履歴に含まれるコミットを指す。タグ作成前に CI を確認する。例として正式版を検証する場合は、GitHub CLI を認証済みの環境で以下のように実行できる。

```sh
git tag v0.1.1
git push origin v0.1.1
gh workflow run release.yml --ref v0.1.1 -f target=verify
```

検証では一度作成した配布物を同じワークフロー内の全環境でインストール・検証する。GitHub が提供する成果物のダウンロードとハッシュの照合を行い、公開用ジョブは検証用ジョブがすべて成功した場合に限って実行される。ワークフローに使用する外部アクションは完全なコミット SHA に固定している。

### GitHub Release への添付

公開先を指定する場合は、実行前に対象タグの GitHub Release を作成し、公開状態にしておく（候補版は Pre-release とする）。ワークフローはリリースを新規作成したり、既存のリリースノートやタグを変更したりしない。

`publish-github` ジョブは全環境の検証成功後に成果物を取得し、チェックサムを再検査する。`scripts/publish_github_assets.py` が GitHub CLI で3ファイルを自動添付し、添付後に取得してハッシュを照合する。既存の同名ファイルは、内容が一致するときだけ再利用する。異なるファイルがあれば上書きせず停止する。部分的に添付された場合は、内容が一致していれば不足分だけを追加できる。PyPI・TestPyPI への公開は GitHub への添付成功後に限る。

`RELEASE_TAG` に自動添付に対応した公開タグを設定する。

```sh
gh workflow run release.yml --ref "$RELEASE_TAG" -f target=github
```

`verify` は公開済みのリリースを必要とせず、添付も行わない。タグが指すコミットに含まれるワークフローが使われるため、自動添付の追加前に作成したタグには遡及適用されない。既存タグを書き換えず、新しいリリースタグから利用する。別実行の成果物が一致しない場合は、既存のリリースアセットを上書きせず、新たなバージョンで公開を行う。

### TestPyPI での試行

候補版を検証し、公開情報・Pending Publisher・環境を確定した後、`target=testpypi` を選ぶ。公開後は `verify-published` ジョブが、公開先だけを使用して新しい仮想環境に wheel をインストールする。`--require-hashes` によりビルド時の SHA-256 と一致するファイルのみを許可し、動作を検証する。必要に応じて別の空の仮想環境でも確認する。

```sh
python -m pip install --index-url https://test.pypi.org/simple/ --only-binary=:all: --no-deps jsongreipr==0.1.0rc3
python -c "import jsongreipr; print(jsongreipr.dumps([1, True, None]))"
```

TestPyPI の動作確認に本番インデックスを追加しない。本ライブラリには実行時依存がないため `--no-deps` で試験できる。

### 本番公開

リリースする変更の検証を終えてから、最終版として次の変更を行う。

- `pyproject.toml` のバージョンを対象の最終版（例: `0.1.1`）にし、`uv lock` でロックを更新する。
- README、PyPI 用説明、変更履歴の公開予定・候補版の表示を最終版向けに更新する。
- ローカル検査・通常 CI を改めて実行し、実際の公開先と Pending Publisher が一致することを確認する。
- 既定ブランチの通常 CI が全環境で成功したコミットに対象のタグ（例: `v0.1.1`）を付ける。公開を伴わない追加検査が必要な場合は `target=verify` を使用する。
- 同じタグの GitHub Release を公開状態で作成し、最終版の変更履歴を掲載する。
- 必要に応じて最終版も TestPyPI で試行する。各手動実行は再ビルドするため、別実行の成果物についてバイト単位の一致を前提にしない。GitHub の既存アセットと一致しない場合には本番公開が停止する。
- 本番用に同じタグを指定して `target=pypi` を手動で開始する。この実行で検証された同一の成果物だけを公開する。環境に承認ルールを設定した場合は、再検証結果、成果物、対象タグを確認してから承認する。

初回の公開後、`verify-published` ジョブの成功、PyPI のプロジェクト URL、説明・ライセンス・リリースファイルを確認する。必要に応じて空の仮想環境で以下を実行する。

```sh
python -m pip install --only-binary=:all: --no-deps jsongreipr==0.1.1
python -c "import jsongreipr; print(jsongreipr.dumps([1, True, None]))"
```

配布物はワークフローが自動添付する。公開完了後、GitHub と PyPI の配布物およびチェックサムを確認する。GitHub Release の作成自体で PyPI の再公開は発生しない。

## 7. 失敗時の対応

公開または検査に失敗した場合は原因を確認する。PyPI の公開済みファイル名やバージョンの再利用を前提にしない。修正が必要な場合は新しいバージョンを作り、必要なら問題のあるリリースを PyPI で yank する。公開タグを書き換えたり、既存ファイルを黙ってスキップして不完全な公開を成功扱いしたりしない。

## 8. 参照資料

- [Python Packaging User Guide: GitHub Actions を用いる配布公開](https://packaging.python.org/en/latest/guides/publishing-package-distribution-releases-using-github-actions-ci-cd-workflows/)
- [PyPI: Trusted Publisher による新規プロジェクトの作成](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/)
- [PyPI: Trusted Publisher による公開](https://docs.pypi.org/trusted-publishers/using-a-publisher/)
- [GitHub: Environments の保護ルール](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments)
- [GitHub: Actions の安全な利用](https://docs.github.com/en/actions/reference/security/secure-use)
- [GitHub: ホスト型ランナーの種類](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
- [PyPA: PyPI Publish Action v1.14.3](https://github.com/pypa/gh-action-pypi-publish/releases/tag/v1.14.3)
