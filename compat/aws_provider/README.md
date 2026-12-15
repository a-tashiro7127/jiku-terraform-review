# AWS プロバイダーとの互換性の確認

公式の AWS プロバイダーが出力する plan JSON を、AWS に接続せずに作るための構成である。結果は [docs/verification.md](../../docs/verification.md) にある。

- 構成、名前、ID、ARN はすべて架空である。実在の環境のデータは含まない。
- `terraform apply` と `terraform destroy` は実行しない。
- AWS の認証情報は使わない。

| パス | 内容 |
| --- | --- |
| `run_isolated.sh` | 環境変数と設定を引き継がず、通信を遮断して terraform を実行する |
| `create/main.tf` | 作成だけの plan を作る構成 |
| `create/mock_plan.tftest.hcl` | mock provider を使った plan だけのテスト |
| `change/main.tf` | 変更、削除、置き換えの plan を作る構成 |
| `change/make_state.py` | `change/` 用の架空の state を作る |
| `*/versions.tf`、`*/.terraform.lock.hcl` | プロバイダーの版(6.75.0)とハッシュの固定 |

## 手順

作業は、このリポジトリの外にコピーしたディレクトリで行う。生成される `.terraform/`、`*.tfplan`、`terraform.tfstate`、plan JSON をリポジトリに置かない。

```sh
export COMPAT_HOME="$(mktemp -d)"
cp -R compat/aws_provider "$COMPAT_HOME/work"
cd "$COMPAT_HOME/work/create"

# プロバイダーの取得(このときだけ通信する)
ALLOW_NETWORK=1 ../run_isolated.sh init -input=false

# 以降は通信を遮断して実行する
../run_isolated.sh providers schema -json > ../schema.json
../run_isolated.sh test
../run_isolated.sh plan -input=false -refresh=false -out=create.tfplan
../run_isolated.sh show -json create.tfplan > ../create_plan.json

cd ../change
cp -R ../create/.terraform .
python3 make_state.py ../schema.json > terraform.tfstate
../run_isolated.sh plan -input=false -refresh=false -out=change.tfplan
../run_isolated.sh show -json change.tfplan > ../change_plan.json
```

`tests/fixtures/aws_provider_6_75_*.json` は、こうして作った plan JSON から、`format_version`、`terraform_version`、`resource_changes` だけを残したものである。

作業が終わったら、`$COMPAT_HOME` を削除する。
