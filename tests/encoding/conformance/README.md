# JSON 仕様準拠テスト

[要求仕様書](../../../docs/jsongreipr-requirements.md) 第7節の受入例と、テストの対応は次のとおりです。

| 受入例 | テスト | 確認対象 |
| --- | --- | --- |
| T01〜T25、T33〜T40 | `test_values.py` の `test_documented_values` | 4経路の出力または例外。重複検査の明示指定とサロゲート対の比較も確認 |
| T32 | `test_values.py` の `test_t32_nonfinite_numbers` | 非有限数3種類、入力位置4種類、出力経路4種類の計48通り |
| T26〜T31、T41 | `../integration/test_sessions.py` | ストリーム、独自型、循環参照、上限、エラー時の状態 |

`../unit/test_rules.py` では文字の境界値、書式の検証、重複した名前の扱いを検査します。`../compatibility/test_generated.py` は、標準の `json` と共通の仕様を持つ入力を Hypothesis で生成し、文字列の完全一致と往復変換を確認します。

テストの比較にだけ標準の `json` を使います。非有限数の拒否と名前の重複は、標準の `json.loads` では見逃す可能性があるため、個別に判定します。
