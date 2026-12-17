# Jiku Terraform Review

`terraform show -json` の出力(plan JSON)をローカルで読み、重要な変更を日本語のレポートにまとめるコマンドラインツール。

- 変更を、作成、変更、置き換え、削除、移動、変更なしなどに分類する。置き換えは、削除してから作成するものと、作成してから削除するものを区別する。
- データを持つリソースの削除と置き換え、IAM ポリシーの記述の拡大、セキュリティグループの全公開(IPv4 と IPv6)、S3 の公開設定、削除保護の解除を検出する。
- 検出した変更ごとに、レビューで確認する項目を示す。
- 値が未確定の変更と、解釈できない変更を「判定不能」として示す。
- AI に渡すための出力を別に作る。この出力には、リソースのアドレス、属性名、属性の値、ポリシーの本文を含めない。

このツールは Terraform を実行しない。AWS に接続しない。ネットワーク通信を行わない。Python 3.12 以降の標準ライブラリだけで動く。

## サンプルで試す

Git と Python 3.12 以降があれば、架空の plan で試せる。Terraform、AWS の認証情報、追加パッケージは不要。

```sh
git clone --depth 1 --branch v0.1.0 https://github.com/a-tashiro7127/jiku-terraform-review.git
cd jiku-terraform-review
python3 -m jiku_tfreview examples/sample_plan.json
```

[出力例](examples/sample_report.md)の `DATA-002` では、DB を削除してから作成することと、置き換えの原因になった属性 `engine_version` を確認できる。自分の plan を使う前に[導入手順](docs/install.md)を参照する。

## 重要な注意

- このツールはレビューの補助であり、安全を保証しない。ルールに無い危険な変更は検出しない。安全な変更を警告することもある。
- 検出が 0 件でも、変更が安全であることを意味しない。
- レポートだけで apply の可否を決めない。plan の内容は人が確認する。
- IAM については、ポリシーの記述を比べるだけで、実際に有効になる権限は評価しない。
- plan JSON には機密情報が平文で含まれることがある。人向けレポートはリソースのアドレスを含む。取り扱いは [SECURITY.md](SECURITY.md) を読む。

## 使い方

```sh
# 1. plan JSON を用意する(利用者の環境で実行する。このツールは Terraform を実行しない)
umask 077   # plan のファイルを、所有者だけが読める権限で作る
terraform plan -out=plan.tfplan
terraform show -json plan.tfplan > plan.json

# 2. レポートを作る(このリポジトリのディレクトリで実行する場合)
python3 -m jiku_tfreview plan.json -o report.md

# 3. AI に渡す出力も作る場合
python3 -m jiku_tfreview plan.json -o report.md --ai-output ai_summary.json
```

別のディレクトリから実行する方法は [docs/install.md](docs/install.md) にある。

`plan.tfplan` と `plan.json` は、機密情報を平文で含むことがある。所有者だけが読める権限で作り、使い終えたら削除する。

### オプション

| オプション | 内容 |
| --- | --- |
| `-o`、`--output` | 人向けレポート(Markdown)の出力先。省略すると標準出力に出す |
| `--ai-output` | AI 連携用の出力(JSON)の出力先。指定したときだけ作る |
| `--force` | 出力先のファイルが既にあるときに上書きする |
| `--version` | 版を表示する |

出力ファイルは、所有者だけが読み書きできる権限(0600)で作る。入力ファイルと同じ場所、シンボリックリンクには書き込まない。

### 終了コード

| コード | 意味 |
| --- | --- |
| 0 | レポートを作成した(検出の有無には関係しない) |
| 2 | 入力を読めない(ファイルが無い、JSON ではない、未対応の形式バージョン、200 MB を超える) |
| 3 | 出力先に書けない(既にファイルがある、入力と同じ場所、権限が無い) |
| 4 | 想定外の問題 |

終了コードは検出の有無を表さない。CI の合否の判定には使えない。

## 出力の例

- 入力: [examples/sample_plan.json](examples/sample_plan.json)(架空のデータ)
- 人向けレポート: [examples/sample_report.md](examples/sample_report.md)
- AI 連携用の出力: [examples/sample_ai_output.json](examples/sample_ai_output.json)

## 2 種類の出力

| 出力 | 用途 | 含むもの | 含まないもの |
| --- | --- | --- | --- |
| 人向けレポート(Markdown) | レビュー担当者が読む | リソースのアドレス、変更種別、ルールの警告文と確認事項、置き換えの原因になった属性名 | 属性の値、ポリシーの本文、変数、state |
| AI 連携用の出力(JSON) | 内容を確認したうえで AI に渡す | 件数、ツールが振った連番、ルール ID、重要度、固定の警告文と確認事項、対応表にあるリソース種別名 | リソースのアドレス、属性名、属性の値、ポリシーの本文、変数、state |

人向けレポートは、そのまま AI に送信しない。どちらの出力についても、機密情報が完全に除かれていることは保証しない。

## AI との連携

AI との連携は任意の機能である。標準の手順は次のとおり。

1. AI の外で、このツールをローカルで実行する。
2. 出力の内容を利用者が確認する。
3. 必要な場合だけ、確認した AI 連携用の出力を AI に渡す。

Claude Code で動作する Skill の例を [skills/terraform-plan-review/SKILL.md](skills/terraform-plan-review/SKILL.md) に置いている。Skill の文章は AI への指示であり、ファイルへのアクセスを技術的に制限するものではない。plan のファイルを作業ディレクトリの外に置くことや、読み取りを拒否する設定も、技術的な遮断を保証しない。設定方法と限界は [docs/ai_integration.md](docs/ai_integration.md) にある。

## 対応範囲

- 対応する形式: `format_version` が 1.x の plan JSON
- 検出ルール(32 個)と対応リソース: [docs/rules.md](docs/rules.md)
- 誤検知、見落とし、未対応の範囲: [docs/limitations.md](docs/limitations.md)
- 確認した環境と確認の方法: [docs/verification.md](docs/verification.md)

### 確認した環境

確認した環境は 2 種類あり、確認した内容が違う。

AWS プロバイダーを使った plan の生成(手元の 1 つの環境だけで行った):

| 項目 | 確認した版 | 確認していないもの |
| --- | --- | --- |
| OS | macOS | Linux、Windows |
| Terraform | 1.15.7 | ほかの版、OpenTofu |
| AWS プロバイダー | hashicorp/aws 6.75.0 | ほかの版 |

Python の自動テスト(GitHub Actions。Terraform は実行せず、上の環境で作った plan JSON と、手で組み立てた plan JSON を読ませる):

| 項目 | 確認した版 | 確認していないもの |
| --- | --- | --- |
| OS | Linux(ubuntu-latest)、macOS(macos-latest) | Windows |
| Python | 3.12、3.13 | 3.11 以前(対応しない) |

Linux で確認したのは、plan JSON を読んで判定する部分である。Linux で Terraform が出力する plan JSON を使った確認はしていない。

プロバイダーの版によって属性名が違う場合、その属性のルールは働かない。

## テスト

```sh
python3 -m unittest discover -s tests -t .
```

テストのデータはすべて架空である。実在の環境の plan、state、認証情報は含まない。

## ライセンス

MIT License。[LICENSE](LICENSE) を参照。

著作権表示の「Jiku」は、個人が運営する屋号である。法人ではない。

Terraform は HashiCorp の商標である。Claude と Claude Code は Anthropic の商標である。このツールは、どちらの会社とも関係が無い。
