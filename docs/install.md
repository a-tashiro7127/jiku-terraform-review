# 導入手順

## 必要なもの

- Python 3.12 以降(追加のパッケージは不要)
- 確認した OS: macOS、Linux。Windows は未確認である

Terraform は、plan JSON を作るために利用者の環境で必要になる。このツール自体は Terraform を呼び出さない。

## 手順

1. このリポジトリを任意の場所に置く。以下では `/path/to/jiku-terraform-review` と書く。
2. リポジトリのディレクトリで、サンプルを使って動作を確認する。

   ```sh
   cd /path/to/jiku-terraform-review
   python3 -m jiku_tfreview examples/sample_plan.json
   ```

   レポートが標準出力に表示されれば動作している。

3. Terraform の作業ディレクトリで、自分の plan JSON を作る。

   ```sh
   umask 077   # このシェルで作るファイルを、所有者だけが読める権限にする
   terraform plan -out=plan.tfplan
   terraform show -json plan.tfplan > plan.json
   ```

   `plan.tfplan` と `plan.json` は、機密情報を平文で含むことがある。共有のディレクトリや、同期されるフォルダーには置かない。

4. レポートを作る。

   ```sh
   PYTHONPATH=/path/to/jiku-terraform-review python3 -m jiku_tfreview plan.json -o report.md
   ```

   `report.md` が既にある場合は、`--force` を付けると上書きする。

5. 使い終えたら、`plan.tfplan`、`plan.json`、`report.md` を削除する。`plan.tfplan` と `plan.json` は機密情報を含むことがある。`report.md` はリソースのアドレスを含む。

## AI 連携用の出力を作る場合

```sh
PYTHONPATH=/path/to/jiku-terraform-review python3 -m jiku_tfreview plan.json -o report.md --ai-output ai_summary.json
```

`ai_summary.json` の内容を自分で確認してから、必要な場合だけ AI に渡す。手順は [ai_integration.md](ai_integration.md) にある。

## 注意

- plan は作成した時点の状態を表す。時間がたった plan や、別のワークスペースで作った plan のレポートは、実際の apply の結果と一致しない。
- `plan.json`、`plan.tfplan`、`report.md` をリポジトリにコミットしない。Terraform のリポジトリの `.gitignore` に加えておく。
- 検出が 0 件でも、変更が安全であることを意味しない。
