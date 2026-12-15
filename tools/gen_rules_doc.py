"""docs/rules.md を、ルールの定義から生成する。

使い方(リポジトリの最上位で): python3 tools/gen_rules_doc.py > docs/rules.md
"""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from jiku_tfreview import rules as R  # noqa: E402


def main() -> None:
    lines = [
        "# 検出ルールと対応リソース",
        "",
        "この文書は `tools/gen_rules_doc.py` で `jiku_tfreview/rules.py` から生成している。手で編集しない。",
        "",
        f"ルールは {len(R.RULES)} 個ある。",
        "",
        "## ルールの一覧",
        "",
        "| ID | 重要度 | 名前 | 内容 |",
        "| --- | --- | --- | --- |",
    ]
    for rule in R.RULES.values():
        lines.append(f"| {rule.rule_id} | {rule.severity} | {rule.title} | {rule.message} |")
    lines += [
        "",
        "重要度の「判定不能」は、値が apply の後に決まる、または内容を解釈できないために判定できなかったことを表す。安全という意味ではない。",
        "",
        "重要度は、このツールが固定で付けた目安である。利用者の環境での実際の危険度を表すものではない。",
        "",
        "## 変更種別の分類",
        "",
        "| plan JSON の actions | 分類 |",
        "| --- | --- |",
        "| create | 作成 |",
        "| update | 変更 |",
        "| delete | 削除 |",
        "| delete, create | 置き換え(削除してから作成) |",
        "| create, delete | 置き換え(作成してから削除)。create_before_destroy を指定した場合 |",
        "| create, forget | 置き換え(作成し、古いリソースは管理対象から外す) |",
        "| forget | 管理対象から外す |",
        "| no-op | 変更なし |",
        "| read | 読み取り(データソース。件数に含めず、ルールも適用しない) |",
        "| 上記以外 | 分類不能(GEN-003) |",
        "",
        "- `previous_address` がある変更は「移動」として別に数える。",
        "- `importing` がある変更は「インポート」として別に数える。",
        "- 「作成してから削除」の置き換えでも、古いリソースは削除される。データを持つリソースでは DATA-002 を出す。",
        "- 「作成し、古いリソースは管理対象から外す」の置き換えでは、古いリソースは削除されない。データを持つリソースでは DATA-003 を出す。",
        "- 変更前または変更後の内容が想定した形式でない場合は、GEN-004(判定不能)を出す。",
        "",
        "## 対応リソース",
        "",
        "### データを持つリソース(DATA-001、DATA-002、DATA-003)",
        "",
    ]
    lines += [f"- `{t}`" for t in sorted(R.DATA_RESOURCE_TYPES)]
    lines += [
        "",
        "上記以外のリソースの削除と置き換えは、GEN-001、GEN-002 として検出する。",
        "",
        "### IAM",
        "",
        "| リソース | 調べる属性 | ルール |",
        "| --- | --- | --- |",
    ]
    lines += [f"| `{t}` | `policy` | IAM-001 から IAM-005、IAM-900、IAM-901 |" for t in sorted(R.IAM_POLICY_DOCUMENT_TYPES)]
    lines += [f"| `{t}` | `policy_arn` | IAM-010、IAM-011、IAM-900 |" for t in sorted(R.IAM_ATTACHMENT_TYPES)]
    lines += [
        "| `aws_iam_role` | `assume_role_policy` | IAM-020、IAM-021、IAM-900、IAM-901 |",
        "",
        "このツールは、変更前と変更後のポリシーの記述を比べる。実際に有効になる権限は評価しない。",
        "",
        "| 記述 | 扱い |",
        "| --- | --- |",
        "| Allow の Action に `*` | IAM-001(変更前に無かった場合) |",
        "| Allow と NotAction の組み合わせ | IAM-001。除外された操作の内容は見ない |",
        "| Allow の Action に `サービス名:*` | IAM-002(変更前に無かった場合) |",
        "| Allow の Action の集合が増える | IAM-003。大文字と小文字は区別しない。対象リソースとの組み合わせは見ない |",
        "| Allow の Resource に `*`、または Allow と NotResource の組み合わせ | IAM-004(変更前に無かった場合) |",
        "| Deny の記述の数が減る | IAM-005。Deny の内容の変更は見ない |",
        "| Allow の Principal に `*`、または Allow と NotPrincipal の組み合わせ | IAM-021、S3-003(変更前に無かった場合) |",
        "| Condition | 評価しない。条件で制限されていても検出する。条件を緩める変更は検出しない |",
        "| Effect が Allow でも Deny でもない、Action が文字列でない、JSON として読めない | IAM-901(判定不能) |",
        "| 値が apply の後に決まる | IAM-900(判定不能) |",
        "",
        "IAM-010 の対象は、AWS 管理ポリシーの " + "、".join(sorted(R.ADMIN_MANAGED_POLICY_NAMES)) + " である。",
        "",
        "### セキュリティグループ",
        "",
        "| リソース | 調べる属性 |",
        "| --- | --- |",
        "| `aws_security_group` | `ingress` の `cidr_blocks`、`ipv6_cidr_blocks` |",
        "| `aws_security_group_rule` | `type` が ingress のときの `cidr_blocks`、`ipv6_cidr_blocks` |",
        "| `aws_vpc_security_group_ingress_rule` | `cidr_ipv4`、`cidr_ipv6` |",
        "",
        "- プレフィックス長が 0 の範囲(IPv4 の `0.0.0.0/0`、IPv6 の `::/0`)を持つ受信ルールが、変更後に新しく現れた場合に検出する。",
        "- 全プロトコル、全ポート、または次のポートを含む場合は SG-001(高)、それ以外は SG-002(中)とする。対象のポート: "
        + "、".join(str(p) for p in sorted(R.SENSITIVE_PORTS)) + "。ポートを読めない場合は SG-001 とする。",
        "- 送信元として読めない値がある場合は SG-900(判定不能)とする。",
        "- `aws_security_group` の `ingress` 全体が未確定の場合は SG-901 とする。インラインのルールを書いていないセキュリティグループを作成するときも、この表示になる。",
        "- 送信(egress)のルールは調べない。",
        "",
        "### S3",
        "",
        "| リソース | 調べる内容 | ルール |",
        "| --- | --- | --- |",
        "| `aws_s3_bucket_public_access_block`、`aws_s3_account_public_access_block` | 4 つの設定の無効化、リソースの削除 | S3-001、S3-002、S3-900 |",
        "| `aws_s3_bucket_policy` | 主体を限定しない許可 | S3-003、S3-900 |",
        "| `aws_s3_bucket_acl` | `acl` が public-read、public-read-write | S3-004、S3-900 |",
        "| `aws_s3_bucket` | `acl` が public-read、public-read-write | S3-004、S3-900、S3-901 |",
        "| `aws_s3_bucket` | `force_destroy` を有効にする変更 | PROT-003 |",
        "",
        "`aws_s3_bucket` の `acl` は、設定していなくても作成時に未確定になる。このときは S3-901 を出す。",
        "",
        "### 削除保護(PROT-001)",
        "",
        "変更(update)で、値が有効から無効に変わる場合に検出する。",
        "",
        "| リソース | 属性 |",
        "| --- | --- |",
    ]
    lines += [f"| `{t}` | `{a}` |" for t, a in sorted(R.DELETION_PROTECTION_ATTRIBUTES.items())]
    lines += [
        "",
        "- `aws_db_instance` と `aws_rds_cluster` は、`skip_final_snapshot` を有効にする変更も検出する(PROT-002)。",
        "- `lifecycle` の `prevent_destroy` は、plan JSON から確実に判定できないため対象外である。",
        "",
    ]
    sys.stdout.write("\n".join(lines))


if __name__ == "__main__":
    main()
