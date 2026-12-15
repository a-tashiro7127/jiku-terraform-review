# 検出ルールと対応リソース

この文書は `tools/gen_rules_doc.py` で `jiku_tfreview/rules.py` から生成している。手で編集しない。

ルールは 32 個ある。

## ルールの一覧

| ID | 重要度 | 名前 | 内容 |
| --- | --- | --- | --- |
| DATA-001 | 高 | データを持つリソースの削除 | データを保持するリソースが削除される。削除するとデータを失う可能性がある。 |
| DATA-002 | 高 | データを持つリソースの置き換え | データを保持するリソースが作り直される。既存のデータは新しいリソースに引き継がれない可能性がある。 |
| DATA-003 | 中 | データを持つリソースを管理対象から外す | データを保持するリソースが Terraform の管理対象から外れる。実体は残るが、以後の変更は Terraform で管理されない。 |
| GEN-001 | 中 | リソースの削除 | リソースが削除される。 |
| GEN-002 | 中 | リソースの置き換え | リソースが作り直される。ID やアドレスが変わる。削除してから作成する場合は、作り直しの間は使えない可能性がある。 |
| GEN-003 | 判定不能 | 分類できない変更 | このツールが知らない変更種別のため、分類できない。 |
| GEN-004 | 判定不能 | 変更内容を読めない | 変更前または変更後の内容が想定した形式ではないため、ルールを適用できない。 |
| IAM-001 | 高 | すべての操作を許可する記述の追加 | IAM ポリシーに、すべての操作を許可する記述(Action が * 、または NotAction による許可)が追加される。このツールはポリシーの記述を比べるだけで、実際に有効になる権限は評価しない。有効な権限は、他のポリシー、条件(Condition)、拒否(Deny)、権限の境界、SCP によって変わる。 |
| IAM-002 | 中 | サービス全体を許可する記述の追加 | IAM ポリシーに、あるサービスのすべての操作を許可する記述(サービス名:* の形)が追加される。このツールはポリシーの記述を比べるだけで、実際に有効になる権限は評価しない。有効な権限は、他のポリシー、条件(Condition)、拒否(Deny)、権限の境界、SCP によって変わる。 |
| IAM-003 | 中 | 許可の記述への操作の追加 | IAM ポリシーの許可(Allow)の記述に、変更前には無かった操作が現れる。新しく作るポリシーが許可を含む場合もこの表示になる。このツールはポリシーの記述を比べるだけで、実際に有効になる権限は評価しない。有効な権限は、他のポリシー、条件(Condition)、拒否(Deny)、権限の境界、SCP によって変わる。 |
| IAM-004 | 中 | 対象リソースを限定しない許可の記述 | IAM ポリシーに、対象リソースを * とする許可、または NotResource による許可が新たに現れる。このツールはポリシーの記述を比べるだけで、実際に有効になる権限は評価しない。有効な権限は、他のポリシー、条件(Condition)、拒否(Deny)、権限の境界、SCP によって変わる。 |
| IAM-005 | 中 | 拒否の記述の削減 | IAM ポリシーから拒否(Deny)の記述の数が減る。これまで拒否されていた操作が許可される可能性がある。拒否の記述の内容の変更は調べていない。このツールはポリシーの記述を比べるだけで、実際に有効になる権限は評価しない。有効な権限は、他のポリシー、条件(Condition)、拒否(Deny)、権限の境界、SCP によって変わる。 |
| IAM-010 | 高 | 管理者相当の管理ポリシーの付与 | 管理者相当の AWS 管理ポリシー(AdministratorAccess、PowerUserAccess、IAMFullAccess)が付与される。このツールはポリシーの記述を比べるだけで、実際に有効になる権限は評価しない。有効な権限は、他のポリシー、条件(Condition)、拒否(Deny)、権限の境界、SCP によって変わる。 |
| IAM-011 | 低 | ポリシーの付与 | ユーザー、ロール、グループのいずれかにポリシーが付与される。付与されるポリシーの内容は調べていない。このツールはポリシーの記述を比べるだけで、実際に有効になる権限は評価しない。有効な権限は、他のポリシー、条件(Condition)、拒否(Deny)、権限の境界、SCP によって変わる。 |
| IAM-020 | 中 | ロールの信頼ポリシーの変更 | IAM ロールの信頼ポリシー(誰がそのロールを引き受けられるか)が変更される。変更の内容が拡大か縮小かは判定していない。このツールはポリシーの記述を比べるだけで、実際に有効になる権限は評価しない。有効な権限は、他のポリシー、条件(Condition)、拒否(Deny)、権限の境界、SCP によって変わる。 |
| IAM-021 | 高 | 主体を限定しない信頼ポリシー | IAM ロールの信頼ポリシーに、主体(Principal)を * とする許可、または NotPrincipal による許可が新たに現れる。条件(Condition)の内容は評価していない。このツールはポリシーの記述を比べるだけで、実際に有効になる権限は評価しない。有効な権限は、他のポリシー、条件(Condition)、拒否(Deny)、権限の境界、SCP によって変わる。 |
| IAM-900 | 判定不能 | IAM の変更内容が未確定 | ポリシーの内容または付与するポリシーが apply の後に決まるため、権限の変化を判定できない。 |
| IAM-901 | 判定不能 | IAM ポリシーを解釈できない | ポリシーの内容を解釈できないため、権限の変化を判定できない。 |
| SG-001 | 高 | 管理用ポート、データベースのポート、または全ポートの全公開 | セキュリティグループの受信ルールに、すべての送信元(IPv4 の 0.0.0.0/0 または IPv6 の ::/0)からの許可が追加される。対象に、全ポート、SSH、RDP、主要なデータベースのポートのいずれかが含まれる。 |
| SG-002 | 中 | 受信ルールの全公開 | セキュリティグループの受信ルールに、すべての送信元(IPv4 の 0.0.0.0/0 または IPv6 の ::/0)からの許可が追加される。 |
| SG-900 | 判定不能 | 受信ルールの送信元が未確定 | 受信ルールの送信元またはポートが apply の後に決まるため、公開範囲を判定できない。 |
| SG-901 | 判定不能 | インラインの受信ルール全体が未確定 | セキュリティグループのインラインの受信ルール(ingress)全体が apply の後に決まる。ルールを別のリソースで管理し、インラインのルールを書いていない場合も、この表示になる。 |
| S3-001 | 高 | S3 のパブリックアクセスブロックの解除 | S3 のパブリックアクセスブロックの設定が、無効化または削除される。 |
| S3-002 | 中 | パブリックアクセスブロックが一部無効の状態で作成 | S3 のパブリックアクセスブロックが、4 つの設定の一部または全部を無効にした状態で作成される。 |
| S3-003 | 高 | 主体を限定しない許可を含むバケットポリシー | S3 のバケットポリシーに、主体(Principal)を * とする許可、または NotPrincipal による許可が新たに現れる。条件(Condition)の内容は評価していない。このツールはポリシーの記述を比べるだけで、実際に有効になる権限は評価しない。有効な権限は、他のポリシー、条件(Condition)、拒否(Deny)、権限の境界、SCP によって変わる。 |
| S3-004 | 高 | 公開の ACL の設定 | S3 の ACL に、公開を意味する設定(public-read または public-read-write)が指定される。 |
| S3-900 | 判定不能 | S3 の公開設定が未確定 | S3 の公開に関わる設定が apply の後に決まる、または解釈できないため、判定できない。 |
| S3-901 | 判定不能 | バケットの acl 属性が未確定 | aws_s3_bucket の acl 属性が apply の後に決まる。acl を設定していない場合も、この表示になる。 |
| PROT-001 | 高 | 削除保護の無効化 | リソースの削除保護が有効から無効に変更される。 |
| PROT-002 | 中 | 削除時の最終スナップショットを取らない設定 | データベースを削除するときに最終スナップショットを取らない設定に変更される。 |
| PROT-003 | 中 | 中身ごと削除できる設定への変更 | S3 バケットを、オブジェクトが残っていても削除できる設定(force_destroy)に変更する。 |
| PROT-900 | 判定不能 | 削除保護の値が未確定 | 削除保護に関わる設定が apply の後に決まるため、判定できない。 |

重要度の「判定不能」は、値が apply の後に決まる、または内容を解釈できないために判定できなかったことを表す。安全という意味ではない。

重要度は、このツールが固定で付けた目安である。利用者の環境での実際の危険度を表すものではない。

## 変更種別の分類

| plan JSON の actions | 分類 |
| --- | --- |
| create | 作成 |
| update | 変更 |
| delete | 削除 |
| delete, create | 置き換え(削除してから作成) |
| create, delete | 置き換え(作成してから削除)。create_before_destroy を指定した場合 |
| create, forget | 置き換え(作成し、古いリソースは管理対象から外す) |
| forget | 管理対象から外す |
| no-op | 変更なし |
| read | 読み取り(データソース。件数に含めず、ルールも適用しない) |
| 上記以外 | 分類不能(GEN-003) |

- `previous_address` がある変更は「移動」として別に数える。
- `importing` がある変更は「インポート」として別に数える。
- 「作成してから削除」の置き換えでも、古いリソースは削除される。データを持つリソースでは DATA-002 を出す。
- 「作成し、古いリソースは管理対象から外す」の置き換えでは、古いリソースは削除されない。データを持つリソースでは DATA-003 を出す。
- 変更前または変更後の内容が想定した形式でない場合は、GEN-004(判定不能)を出す。

## 対応リソース

### データを持つリソース(DATA-001、DATA-002、DATA-003)

- `aws_backup_vault`
- `aws_cloudwatch_log_group`
- `aws_db_instance`
- `aws_docdb_cluster`
- `aws_dynamodb_table`
- `aws_ebs_volume`
- `aws_ecr_repository`
- `aws_efs_file_system`
- `aws_elasticache_cluster`
- `aws_elasticache_replication_group`
- `aws_elasticsearch_domain`
- `aws_kinesis_stream`
- `aws_kms_key`
- `aws_neptune_cluster`
- `aws_opensearch_domain`
- `aws_rds_cluster`
- `aws_redshift_cluster`
- `aws_s3_bucket`
- `aws_secretsmanager_secret`
- `aws_sqs_queue`

上記以外のリソースの削除と置き換えは、GEN-001、GEN-002 として検出する。

### IAM

| リソース | 調べる属性 | ルール |
| --- | --- | --- |
| `aws_iam_group_policy` | `policy` | IAM-001 から IAM-005、IAM-900、IAM-901 |
| `aws_iam_policy` | `policy` | IAM-001 から IAM-005、IAM-900、IAM-901 |
| `aws_iam_role_policy` | `policy` | IAM-001 から IAM-005、IAM-900、IAM-901 |
| `aws_iam_user_policy` | `policy` | IAM-001 から IAM-005、IAM-900、IAM-901 |
| `aws_iam_group_policy_attachment` | `policy_arn` | IAM-010、IAM-011、IAM-900 |
| `aws_iam_policy_attachment` | `policy_arn` | IAM-010、IAM-011、IAM-900 |
| `aws_iam_role_policy_attachment` | `policy_arn` | IAM-010、IAM-011、IAM-900 |
| `aws_iam_user_policy_attachment` | `policy_arn` | IAM-010、IAM-011、IAM-900 |
| `aws_iam_role` | `assume_role_policy` | IAM-020、IAM-021、IAM-900、IAM-901 |

このツールは、変更前と変更後のポリシーの記述を比べる。実際に有効になる権限は評価しない。

| 記述 | 扱い |
| --- | --- |
| Allow の Action に `*` | IAM-001(変更前に無かった場合) |
| Allow と NotAction の組み合わせ | IAM-001。除外された操作の内容は見ない |
| Allow の Action に `サービス名:*` | IAM-002(変更前に無かった場合) |
| Allow の Action の集合が増える | IAM-003。大文字と小文字は区別しない。対象リソースとの組み合わせは見ない |
| Allow の Resource に `*`、または Allow と NotResource の組み合わせ | IAM-004(変更前に無かった場合) |
| Deny の記述の数が減る | IAM-005。Deny の内容の変更は見ない |
| Allow の Principal に `*`、または Allow と NotPrincipal の組み合わせ | IAM-021、S3-003(変更前に無かった場合) |
| Condition | 評価しない。条件で制限されていても検出する。条件を緩める変更は検出しない |
| Effect が Allow でも Deny でもない、Action が文字列でない、JSON として読めない | IAM-901(判定不能) |
| 値が apply の後に決まる | IAM-900(判定不能) |

IAM-010 の対象は、AWS 管理ポリシーの AdministratorAccess、IAMFullAccess、PowerUserAccess である。

### セキュリティグループ

| リソース | 調べる属性 |
| --- | --- |
| `aws_security_group` | `ingress` の `cidr_blocks`、`ipv6_cidr_blocks` |
| `aws_security_group_rule` | `type` が ingress のときの `cidr_blocks`、`ipv6_cidr_blocks` |
| `aws_vpc_security_group_ingress_rule` | `cidr_ipv4`、`cidr_ipv6` |

- プレフィックス長が 0 の範囲(IPv4 の `0.0.0.0/0`、IPv6 の `::/0`)を持つ受信ルールが、変更後に新しく現れた場合に検出する。
- 全プロトコル、全ポート、または次のポートを含む場合は SG-001(高)、それ以外は SG-002(中)とする。対象のポート: 22、1433、1521、3306、3389、5432、5439、6379、9200、11211、27017。ポートを読めない場合は SG-001 とする。
- 送信元として読めない値がある場合は SG-900(判定不能)とする。
- `aws_security_group` の `ingress` 全体が未確定の場合は SG-901 とする。インラインのルールを書いていないセキュリティグループを作成するときも、この表示になる。
- 送信(egress)のルールは調べない。

### S3

| リソース | 調べる内容 | ルール |
| --- | --- | --- |
| `aws_s3_bucket_public_access_block`、`aws_s3_account_public_access_block` | 4 つの設定の無効化、リソースの削除 | S3-001、S3-002、S3-900 |
| `aws_s3_bucket_policy` | 主体を限定しない許可 | S3-003、S3-900 |
| `aws_s3_bucket_acl` | `acl` が public-read、public-read-write | S3-004、S3-900 |
| `aws_s3_bucket` | `acl` が public-read、public-read-write | S3-004、S3-900、S3-901 |
| `aws_s3_bucket` | `force_destroy` を有効にする変更 | PROT-003 |

`aws_s3_bucket` の `acl` は、設定していなくても作成時に未確定になる。このときは S3-901 を出す。

### 削除保護(PROT-001)

変更(update)で、値が有効から無効に変わる場合に検出する。

| リソース | 属性 |
| --- | --- |
| `aws_alb` | `enable_deletion_protection` |
| `aws_db_instance` | `deletion_protection` |
| `aws_docdb_cluster` | `deletion_protection` |
| `aws_dynamodb_table` | `deletion_protection_enabled` |
| `aws_instance` | `disable_api_termination` |
| `aws_lb` | `enable_deletion_protection` |
| `aws_neptune_cluster` | `deletion_protection` |
| `aws_rds_cluster` | `deletion_protection` |

- `aws_db_instance` と `aws_rds_cluster` は、`skip_final_snapshot` を有効にする変更も検出する(PROT-002)。
- `lifecycle` の `prevent_destroy` は、plan JSON から確実に判定できないため対象外である。
