"""検出ルールの定義。

文言はすべてこのファイルに固定で持つ。レポートと AI 連携用出力に出る
警告文と確認事項は、入力の plan JSON からは作らない。
"""

from __future__ import annotations

from dataclasses import dataclass

HIGH = "高"
MEDIUM = "中"
LOW = "低"
UNDETERMINED = "判定不能"

SEVERITY_ORDER = (HIGH, MEDIUM, LOW, UNDETERMINED)

# ポリシーに関するルールの警告文に必ず付ける注意。
POLICY_CAVEAT = (
    "このツールはポリシーの記述を比べるだけで、実際に有効になる権限は評価しない。"
    "有効な権限は、他のポリシー、条件(Condition)、拒否(Deny)、権限の境界、SCP によって変わる。"
)


@dataclass(frozen=True)
class Rule:
    rule_id: str
    severity: str
    title: str
    message: str
    checks: tuple[str, ...]


_RULES = (
    Rule(
        "DATA-001", HIGH, "データを持つリソースの削除",
        "データを保持するリソースが削除される。削除するとデータを失う可能性がある。",
        (
            "削除が意図した変更かを確認する。",
            "バックアップまたはスナップショットがあり、復元できるかを確認する。",
            "このリソースを参照しているシステムが残っていないかを確認する。",
        ),
    ),
    Rule(
        "DATA-002", HIGH, "データを持つリソースの置き換え",
        "データを保持するリソースが作り直される。既存のデータは新しいリソースに引き継がれない可能性がある。",
        (
            "作成と削除の順序(変更種別の欄)を確認する。作成してから削除する場合も、古いリソースとそのデータは削除される。",
            "置き換えの原因になった属性を確認し、置き換えを避ける方法がないかを調べる。",
            "バックアップまたはスナップショットがあり、復元できるかを確認する。",
            "作り直しの間の停止時間と、実施する時間帯を確認する。",
        ),
    ),
    Rule(
        "DATA-003", MEDIUM, "データを持つリソースを管理対象から外す",
        "データを保持するリソースが Terraform の管理対象から外れる。実体は残るが、以後の変更は Terraform で管理されない。",
        (
            "管理対象から外すことが意図した変更かを確認する。",
            "残ったリソースを今後どこで管理するかを確認する。",
        ),
    ),
    Rule(
        "GEN-001", MEDIUM, "リソースの削除",
        "リソースが削除される。",
        (
            "削除が意図した変更かを確認する。",
            "このリソースに依存するリソースやシステムがないかを確認する。",
        ),
    ),
    Rule(
        "GEN-002", MEDIUM, "リソースの置き換え",
        "リソースが作り直される。ID やアドレスが変わる。削除してから作成する場合は、作り直しの間は使えない可能性がある。",
        (
            "作成と削除の順序(変更種別の欄)を確認する。",
            "置き換えの原因になった属性を確認する。",
            "作り直しの間の影響と、ID の変更が他のリソースに及ぼす影響を確認する。",
        ),
    ),
    Rule(
        "GEN-003", UNDETERMINED, "分類できない変更",
        "このツールが知らない変更種別のため、分類できない。",
        ("terraform show の表示で変更内容を直接確認する。",),
    ),
    Rule(
        "GEN-004", UNDETERMINED, "変更内容を読めない",
        "変更前または変更後の内容が想定した形式ではないため、ルールを適用できない。",
        ("terraform show の表示で変更内容を直接確認する。",),
    ),
    Rule(
        "IAM-001", HIGH, "すべての操作を許可する記述の追加",
        "IAM ポリシーに、すべての操作を許可する記述(Action が * 、または NotAction による許可)が追加される。" + POLICY_CAVEAT,
        (
            "管理者相当の権限が必要な理由を確認する。",
            "必要な操作だけに絞れないかを確認する。",
            "このポリシーが付与される先(ユーザー、ロール、グループ)を確認する。",
        ),
    ),
    Rule(
        "IAM-002", MEDIUM, "サービス全体を許可する記述の追加",
        "IAM ポリシーに、あるサービスのすべての操作を許可する記述(サービス名:* の形)が追加される。" + POLICY_CAVEAT,
        (
            "サービス全体の権限が必要な理由を確認する。",
            "必要な操作だけに絞れないかを確認する。",
        ),
    ),
    Rule(
        "IAM-003", MEDIUM, "許可の記述への操作の追加",
        "IAM ポリシーの許可(Allow)の記述に、変更前には無かった操作が現れる。新しく作るポリシーが許可を含む場合もこの表示になる。" + POLICY_CAVEAT,
        (
            "追加された操作が意図したものかを確認する。",
            "対象のリソースと条件が必要な範囲に絞られているかを確認する。",
        ),
    ),
    Rule(
        "IAM-004", MEDIUM, "対象リソースを限定しない許可の記述",
        "IAM ポリシーに、対象リソースを * とする許可、または NotResource による許可が新たに現れる。" + POLICY_CAVEAT,
        ("対象リソースを特定の ARN に絞れないかを確認する。",),
    ),
    Rule(
        "IAM-005", MEDIUM, "拒否の記述の削減",
        "IAM ポリシーから拒否(Deny)の記述の数が減る。これまで拒否されていた操作が許可される可能性がある。拒否の記述の内容の変更は調べていない。" + POLICY_CAVEAT,
        ("拒否の記述を減らすことが意図した変更かを確認する。",),
    ),
    Rule(
        "IAM-010", HIGH, "管理者相当の管理ポリシーの付与",
        "管理者相当の AWS 管理ポリシー(AdministratorAccess、PowerUserAccess、IAMFullAccess)が付与される。" + POLICY_CAVEAT,
        (
            "管理者相当の権限が必要な理由を確認する。",
            "付与される先(ユーザー、ロール、グループ)と、それを使える人やシステムを確認する。",
        ),
    ),
    Rule(
        "IAM-011", LOW, "ポリシーの付与",
        "ユーザー、ロール、グループのいずれかにポリシーが付与される。付与されるポリシーの内容は調べていない。" + POLICY_CAVEAT,
        ("付与されるポリシーの内容と付与先を確認する。",),
    ),
    Rule(
        "IAM-020", MEDIUM, "ロールの信頼ポリシーの変更",
        "IAM ロールの信頼ポリシー(誰がそのロールを引き受けられるか)が変更される。変更の内容が拡大か縮小かは判定していない。" + POLICY_CAVEAT,
        ("ロールを引き受けられる主体が意図したものかを確認する。",),
    ),
    Rule(
        "IAM-021", HIGH, "主体を限定しない信頼ポリシー",
        "IAM ロールの信頼ポリシーに、主体(Principal)を * とする許可、または NotPrincipal による許可が新たに現れる。条件(Condition)の内容は評価していない。" + POLICY_CAVEAT,
        (
            "すべての主体を信頼する必要があるかを確認する。",
            "条件(Condition)による制限が十分かを確認する。",
        ),
    ),
    Rule(
        "IAM-900", UNDETERMINED, "IAM の変更内容が未確定",
        "ポリシーの内容または付与するポリシーが apply の後に決まるため、権限の変化を判定できない。",
        ("Terraform のコードで、ポリシーの内容を直接確認する。",),
    ),
    Rule(
        "IAM-901", UNDETERMINED, "IAM ポリシーを解釈できない",
        "ポリシーの内容を解釈できないため、権限の変化を判定できない。",
        ("terraform show の表示で、ポリシーの差分を直接確認する。",),
    ),
    Rule(
        "SG-001", HIGH, "管理用ポート、データベースのポート、または全ポートの全公開",
        "セキュリティグループの受信ルールに、すべての送信元(IPv4 の 0.0.0.0/0 または IPv6 の ::/0)からの許可が追加される。対象に、全ポート、SSH、RDP、主要なデータベースのポートのいずれかが含まれる。",
        (
            "送信元を特定のアドレス範囲に絞れないかを確認する。",
            "Session Manager や踏み台など、ポートを公開しない方法で代替できないかを確認する。",
            "このセキュリティグループが付いているリソースを確認する。",
        ),
    ),
    Rule(
        "SG-002", MEDIUM, "受信ルールの全公開",
        "セキュリティグループの受信ルールに、すべての送信元(IPv4 の 0.0.0.0/0 または IPv6 の ::/0)からの許可が追加される。",
        (
            "インターネットへの公開が意図したものかを確認する。",
            "このセキュリティグループが付いているリソースを確認する。",
        ),
    ),
    Rule(
        "SG-900", UNDETERMINED, "受信ルールの送信元が未確定",
        "受信ルールの送信元またはポートが apply の後に決まるため、公開範囲を判定できない。",
        ("Terraform のコードで、送信元とポートを直接確認する。",),
    ),
    Rule(
        "SG-901", UNDETERMINED, "インラインの受信ルール全体が未確定",
        "セキュリティグループのインラインの受信ルール(ingress)全体が apply の後に決まる。ルールを別のリソースで管理し、インラインのルールを書いていない場合も、この表示になる。",
        ("インラインの受信ルールを書いている場合は、Terraform のコードで送信元とポートを直接確認する。",),
    ),
    Rule(
        "S3-001", HIGH, "S3 のパブリックアクセスブロックの解除",
        "S3 のパブリックアクセスブロックの設定が、無効化または削除される。",
        (
            "バケットを公開する必要があるかを確認する。",
            "バケットポリシーと ACL で公開される範囲を確認する。",
        ),
    ),
    Rule(
        "S3-002", MEDIUM, "パブリックアクセスブロックが一部無効の状態で作成",
        "S3 のパブリックアクセスブロックが、4 つの設定の一部または全部を無効にした状態で作成される。",
        ("無効にした設定が意図したものかを確認する。",),
    ),
    Rule(
        "S3-003", HIGH, "主体を限定しない許可を含むバケットポリシー",
        "S3 のバケットポリシーに、主体(Principal)を * とする許可、または NotPrincipal による許可が新たに現れる。条件(Condition)の内容は評価していない。" + POLICY_CAVEAT,
        (
            "公開が意図したものかを確認する。",
            "条件(Condition)による制限が十分かを確認する。このルールは条件の内容を評価しない。",
        ),
    ),
    Rule(
        "S3-004", HIGH, "公開の ACL の設定",
        "S3 の ACL に、公開を意味する設定(public-read または public-read-write)が指定される。",
        ("バケットまたはオブジェクトの公開が意図したものかを確認する。",),
    ),
    Rule(
        "S3-900", UNDETERMINED, "S3 の公開設定が未確定",
        "S3 の公開に関わる設定が apply の後に決まる、または解釈できないため、判定できない。",
        ("Terraform のコードで、設定の値を直接確認する。",),
    ),
    Rule(
        "S3-901", UNDETERMINED, "バケットの acl 属性が未確定",
        "aws_s3_bucket の acl 属性が apply の後に決まる。acl を設定していない場合も、この表示になる。",
        ("バケットに acl を設定している場合は、Terraform のコードで値を直接確認する。",),
    ),
    Rule(
        "PROT-001", HIGH, "削除保護の無効化",
        "リソースの削除保護が有効から無効に変更される。",
        (
            "削除保護を外す理由を確認する。",
            "この後にリソースの削除や置き換えを予定しているかを確認する。",
        ),
    ),
    Rule(
        "PROT-002", MEDIUM, "削除時の最終スナップショットを取らない設定",
        "データベースを削除するときに最終スナップショットを取らない設定に変更される。",
        ("削除の前にバックアップを別の方法で取るかを確認する。",),
    ),
    Rule(
        "PROT-003", MEDIUM, "中身ごと削除できる設定への変更",
        "S3 バケットを、オブジェクトが残っていても削除できる設定(force_destroy)に変更する。",
        ("この後にバケットの削除を予定しているかを確認する。",),
    ),
    Rule(
        "PROT-900", UNDETERMINED, "削除保護の値が未確定",
        "削除保護に関わる設定が apply の後に決まるため、判定できない。",
        ("Terraform のコードで、設定の値を直接確認する。",),
    ),
)

RULES: dict[str, Rule] = {rule.rule_id: rule for rule in _RULES}

# データを保持するリソース。削除と置き換えを DATA-001、DATA-002 で警告する。
DATA_RESOURCE_TYPES = frozenset({
    "aws_db_instance",
    "aws_rds_cluster",
    "aws_dynamodb_table",
    "aws_s3_bucket",
    "aws_ebs_volume",
    "aws_efs_file_system",
    "aws_elasticache_cluster",
    "aws_elasticache_replication_group",
    "aws_redshift_cluster",
    "aws_opensearch_domain",
    "aws_elasticsearch_domain",
    "aws_docdb_cluster",
    "aws_neptune_cluster",
    "aws_kms_key",
    "aws_secretsmanager_secret",
    "aws_ecr_repository",
    "aws_cloudwatch_log_group",
    "aws_kinesis_stream",
    "aws_sqs_queue",
    "aws_backup_vault",
})

# ポリシー文書を属性に持つ IAM リソース。
IAM_POLICY_DOCUMENT_TYPES = frozenset({
    "aws_iam_policy",
    "aws_iam_role_policy",
    "aws_iam_user_policy",
    "aws_iam_group_policy",
})

IAM_ATTACHMENT_TYPES = frozenset({
    "aws_iam_role_policy_attachment",
    "aws_iam_user_policy_attachment",
    "aws_iam_group_policy_attachment",
    "aws_iam_policy_attachment",
})

ADMIN_MANAGED_POLICY_NAMES = frozenset({
    "AdministratorAccess",
    "PowerUserAccess",
    "IAMFullAccess",
})

SECURITY_GROUP_TYPES = frozenset({
    "aws_security_group",
    "aws_security_group_rule",
    "aws_vpc_security_group_ingress_rule",
})

# SG-001 の対象にするポート。SSH、RDP、主要なデータベース。
SENSITIVE_PORTS = frozenset({22, 3389, 1433, 1521, 3306, 5432, 5439, 6379, 9200, 11211, 27017})

S3_PUBLIC_ACCESS_BLOCK_TYPES = frozenset({
    "aws_s3_bucket_public_access_block",
    "aws_s3_account_public_access_block",
})
S3_PUBLIC_ACCESS_BLOCK_FLAGS = (
    "block_public_acls",
    "block_public_policy",
    "ignore_public_acls",
    "restrict_public_buckets",
)
S3_ACL_TYPES = frozenset({"aws_s3_bucket_acl", "aws_s3_bucket"})
PUBLIC_ACLS = frozenset({"public-read", "public-read-write"})

# 削除保護の属性。値が True のとき保護が有効。
DELETION_PROTECTION_ATTRIBUTES = {
    "aws_db_instance": "deletion_protection",
    "aws_rds_cluster": "deletion_protection",
    "aws_docdb_cluster": "deletion_protection",
    "aws_neptune_cluster": "deletion_protection",
    "aws_dynamodb_table": "deletion_protection_enabled",
    "aws_lb": "enable_deletion_protection",
    "aws_alb": "enable_deletion_protection",
    "aws_instance": "disable_api_termination",
}
SKIP_FINAL_SNAPSHOT_TYPES = frozenset({"aws_db_instance", "aws_rds_cluster"})

# ルールを持つリソース種別。AI 連携用出力に種別名を出してよいのはこの集合だけ。
KNOWN_RESOURCE_TYPES = frozenset(
    DATA_RESOURCE_TYPES
    | IAM_POLICY_DOCUMENT_TYPES
    | IAM_ATTACHMENT_TYPES
    | SECURITY_GROUP_TYPES
    | S3_PUBLIC_ACCESS_BLOCK_TYPES
    | S3_ACL_TYPES
    | set(DELETION_PROTECTION_ATTRIBUTES)
    | {"aws_iam_role", "aws_s3_bucket_policy"}
)
