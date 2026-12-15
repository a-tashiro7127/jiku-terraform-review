# AI との連携

AI との連携は任意の機能である。ツールは AI が無くても動き、人向けレポートを出力する。

## 役割の分担

| 担当 | 内容 |
| --- | --- |
| ツール(決定論) | 変更の分類、ルールによる検出、重要度の判定、確認事項の提示 |
| AI | ツールの結果を読みやすくまとめる |
| 人 | plan の内容の確認、apply の可否の判断 |

AI は重要度を変更しない。変更の意図を、根拠なく推測して断定しない。AI の出力だけで apply を承認しない。

## 標準の手順

1. AI の外で、ツールをローカルで実行する。

   ```sh
   python3 -m jiku_tfreview plan.json -o report.md --ai-output ai_summary.json
   ```

2. `ai_summary.json` を開き、渡してよい内容かを確認する。
3. 必要な場合だけ、`ai_summary.json` を AI に渡す。

`plan.json`、`plan.tfplan`、state、`report.md` は AI に渡さない。`report.md` はリソースのアドレスを含む。

`ai_summary.json` についても、機密情報が完全に除かれていることは保証しない。どの種別のリソースにどのような変更があるかは、この出力から分かる。

## Claude Code で動作する Skill の例

以下は、Claude Code の公式ドキュメントで確認した内容に基づく。Claude Code の仕様は変わることがあるため、利用する時点の公式ドキュメントを確認する。

- Skills: https://code.claude.com/docs/en/skills
- Permissions: https://code.claude.com/docs/en/permissions
- Sandboxing: https://code.claude.com/docs/en/sandboxing
- Agent Skills の仕様: https://agentskills.io/specification

### 配置

`skills/terraform-plan-review/` を、ディレクトリごと次のどちらかにコピーする。

| 場所 | 範囲 |
| --- | --- |
| `~/.claude/skills/terraform-plan-review/SKILL.md` | 自分のすべてのプロジェクト |
| `<プロジェクト>/.claude/skills/terraform-plan-review/SKILL.md` | そのプロジェクトだけ |

### 形式

`SKILL.md` は、ファイルの先頭に置く YAML の frontmatter と、指示の本文からなる。

| フィールド | 値 | 意味 |
| --- | --- | --- |
| `name` | `terraform-plan-review` | 呼び出すときの名前。Agent Skills の仕様では、英小文字、数字、ハイフンだけで 64 文字以内、ディレクトリ名と同じにする |
| `description` | 説明文 | 一覧に表示される説明。Agent Skills の仕様では 1,024 文字以内 |
| `argument-hint` | 引数の説明 | 入力時の補助の表示 |
| `disable-model-invocation` | `true` | AI が自動で起動しない。利用者が明示して呼び出したときだけ動く |

`argument-hint` と `disable-model-invocation` は Claude Code の拡張である。公式ドキュメントによると、claude.ai へのアップロードや Skills API では、この 2 つを含む Skill は受け付けられない。この Skill は Claude Code での利用だけを想定している。

### 使い方

AI の外でツールを実行し、`ai_summary.json` の内容を確認したあと、Claude Code で次のように入力する。

```
/terraform-plan-review ai_summary.json
```

### 必要な権限

この Skill が使うのは、ファイルを読むツールだけである。Skill は追加の権限を要求しない(frontmatter に `allowed-tools` を書いていない)。ファイルの読み取りの確認は、利用者の通常の権限設定に従う。

公式ドキュメントによると、`allowed-tools` は列挙したツールを確認なしで使えるようにする指定で、ほかのツールを禁止する指定ではない。

### Skill は読み取りを制限しない

Skill の文章は AI への指示である。AI が plan JSON や state を読むことを、技術的に防ぐものではない。公式ドキュメントも、毎回必ず守らせたい決まりは Skill ではなく hook に置くよう案内している。

以下の対策は、読み取りの機会を減らすためのものである。どれも、単独でも組み合わせても、技術的な遮断を保証しない。

#### 1. plan のファイルを作業ディレクトリに置かない

`plan.json`、`plan.tfplan`、state を、Claude Code が作業するディレクトリの外に置く。ツールの実行も、別のディレクトリか別の端末で行う。`ai_summary.json` だけを作業ディレクトリに置く。

これだけでは、アクセスを遮断できない。公式ドキュメントによると、作業ディレクトリの外のファイルは、利用者が承認すれば読める。ディレクトリを追加した場合や、`Read` を広く許可する設定がある場合は、確認なしで読める。Bash のコマンドは、作業ディレクトリの外のファイルも読める。

#### 2. 読み取りを拒否する設定を入れる

プロジェクトの `.claude/settings.json` の `permissions.deny` に、`Read(...)` のルールを書く。

```json
{
  "permissions": {
    "deny": [
      "Read(plan.json)",
      "Read(*.tfplan)",
      "Read(*.tfstate)",
      "Read(*.tfstate.*)",
      "Read(*.tfvars)",
      "Read(report.md)"
    ]
  }
}
```

- パターンは gitignore の形式である。公式ドキュメントによると、ディレクトリを含まないファイル名のパターンは、任意の階層のファイルに一致する。一致する範囲は、Claude Code を起動したディレクトリ以下と、追加したディレクトリである。それより上の階層や、別のプロジェクトには効かない。
- 作業ディレクトリの外の読み取りを、ファイルツールに拒否させる設定(`permissions.blockReadsOutsideWorkingDirectories`)もある。
- このリポジトリでは、上の設定を実際に入れた状態での動作は確認していない。

#### 3. 拒否の設定の限界を理解する

公式ドキュメントは、`Read` の拒否のルールが完全な遮断ではないと明記している。

- ルールは、組み込みのファイルツールに適用される。Bash では、Claude Code が解析できるコマンド(`cat`、`head` など)に適用されることがある。
- ファイル名を指定しない読み取り(`grep -r` でディレクトリ全体を検索する場合など)や、スクリプトが自分でファイルを開く場合には効かない。

#### 4. OS の水準の制限を検討する

Bash のコマンドによる読み取りを OS の水準で制限するには、サンドボックスの機能(`sandbox.enabled`、`sandbox.filesystem.denyRead` など)を使う。ただし、公式ドキュメントは、サンドボックスをセキュリティの境界とは位置づけていない。Claude Code 自体が届く範囲を制限するには、コンテナか仮想マシンの中で動かすよう案内している。

読ませたくないファイルを、Claude Code が動く環境から届かない場所(別のマシン、別のユーザー、コンテナの外)に置くことが、確実さの高い方法である。

## AI に渡す前の確認項目

- 渡すファイルは `ai_summary.json` か。`report.md` や `plan.json` ではないか。
- 内容に、渡したくない情報が無いか。
- 所属組織の規程で、外部の AI サービスへの送信が認められているか。
- plan の出所は信頼できるか。
