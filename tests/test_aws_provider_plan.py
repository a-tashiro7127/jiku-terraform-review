"""公式の AWS プロバイダーが出力した plan での確認。

fixtures の aws_provider_6_75_*.json は、hashicorp/aws 6.75.0 と Terraform 1.15.7 で、
compat/aws_provider/ の架空の構成から生成した plan JSON のうち、format_version、
terraform_version、resource_changes だけを残したものである。
AWS には接続していない。apply は実行していない。実在の環境のデータは含まない。

- create: state の無い状態からの、作成だけの plan。
- change: 手書きの架空の state を基にした、変更、削除、置き換えの plan。
  state を手で書いているため、一部の置き換え(aws_sqs_queue など)は、
  実際の運用では起きない理由で発生している。
"""

import pathlib
import unittest

from jiku_tfreview import analyzer as A
from jiku_tfreview.loader import load_plan
from jiku_tfreview.report import render_ai_json, render_markdown

FIXTURES = pathlib.Path(__file__).parent / "fixtures"


def findings(name):
    analysis = A.analyze(load_plan(str(FIXTURES / name)))
    return analysis, {c.address: sorted(f.rule_id for f in c.findings) for c in analysis.changes}


class CreatePlanTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.analysis, cls.found = findings("aws_provider_6_75_create.json")

    def test_all_entries_are_read_as_create(self):
        self.assertEqual(self.analysis.skipped_entries, 0)
        self.assertEqual(self.analysis.counts()[A.CREATE], 26)
        self.assertEqual(sum(self.analysis.counts().values()), 26)

    def test_security_group_exposure(self):
        self.assertEqual(self.found["aws_security_group_rule.ssh_v4"], ["SG-001"])
        self.assertEqual(self.found["aws_security_group_rule.https_v6"], ["SG-002"])
        self.assertEqual(self.found["aws_vpc_security_group_ingress_rule.all_v4"], ["SG-001"])
        self.assertEqual(self.found["aws_vpc_security_group_ingress_rule.https_v6"], ["SG-002"])
        self.assertEqual(self.found["aws_security_group.inline"], ["SG-001"])

    def test_security_group_non_detection(self):
        self.assertEqual(self.found["aws_security_group_rule.internal"], [])
        self.assertEqual(self.found["aws_security_group_rule.egress_all"], [])

    def test_iam(self):
        self.assertEqual(self.found["aws_iam_policy.admin"], ["IAM-001", "IAM-004"])
        self.assertEqual(self.found["aws_iam_policy.read"], ["IAM-003"])
        self.assertEqual(self.found["aws_iam_role_policy.inline_wildcard"], ["IAM-002"])
        self.assertEqual(self.found["aws_iam_role_policy_attachment.admin"], ["IAM-010"])
        self.assertEqual(self.found["aws_iam_role_policy_attachment.readonly"], ["IAM-011"])
        self.assertEqual(self.found["aws_iam_role.open_trust"], ["IAM-021"])
        self.assertEqual(self.found["aws_iam_role.service"], [])

    def test_s3(self):
        self.assertEqual(self.found["aws_s3_bucket_public_access_block.partial"], ["S3-002"])
        self.assertEqual(self.found["aws_s3_bucket_public_access_block.full"], [])
        self.assertEqual(self.found["aws_s3_bucket_policy.public"], ["S3-003"])
        self.assertEqual(self.found["aws_s3_bucket_acl.public"], ["S3-004"])

    def test_unknown_values(self):
        self.assertEqual(self.found["aws_security_group_rule.unknown_source"], ["SG-900"])
        self.assertEqual(self.found["aws_iam_policy.unknown"], ["IAM-900"])
        self.assertEqual(self.found["aws_iam_role_policy_attachment.unknown"], ["IAM-900"])
        # 設定していない属性が、作成時に未確定になる例
        self.assertEqual(self.found["aws_security_group.plain"], ["SG-901"])
        self.assertEqual(self.found["aws_s3_bucket.data"], ["S3-901"])

    def test_outputs_do_not_contain_the_fictional_password(self):
        self.assertNotIn("EXAMPLE-ONLY", render_markdown(self.analysis))
        text = render_ai_json(self.analysis)
        self.assertNotIn("EXAMPLE-ONLY", text)
        self.assertNotIn("example-", text)


class ChangePlanTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.analysis, cls.found = findings("aws_provider_6_75_change.json")
        cls.by_address = {c.address: c for c in cls.analysis.changes}

    def test_delete_and_replace_of_data_resources(self):
        self.assertEqual(self.found["aws_dynamodb_table.removed"], ["DATA-001"])
        self.assertEqual(self.found["aws_db_instance.replaced"], ["DATA-002"])
        self.assertEqual(self.by_address["aws_db_instance.replaced"].replace_order, A.DESTROY_THEN_CREATE)
        self.assertIn("username", self.by_address["aws_db_instance.replaced"].replace_attributes)

    def test_create_before_destroy_is_distinguished(self):
        change = self.by_address["aws_ebs_volume.cbd"]
        self.assertEqual(change.replace_order, A.CREATE_THEN_DESTROY)
        self.assertEqual(self.found["aws_ebs_volume.cbd"], ["DATA-002"])

    def test_deletion_protection(self):
        self.assertEqual(self.found["aws_db_instance.unprotect"], ["PROT-001", "PROT-002"])
        self.assertEqual(self.found["aws_lb.unprotect"], ["PROT-001"])
        self.assertEqual(self.found["aws_s3_bucket.force"], ["PROT-003"])

    def test_iam(self):
        self.assertEqual(self.found["aws_iam_policy.widen"], ["IAM-001", "IAM-004"])
        self.assertEqual(self.found["aws_iam_role.trust"], ["IAM-020"])
        self.assertEqual(self.found["aws_iam_role_policy_attachment.swap"], ["GEN-002", "IAM-010"])

    def test_s3_public_access_block(self):
        self.assertEqual(self.found["aws_s3_bucket_public_access_block.open"], ["S3-001"])
        self.assertEqual(self.found["aws_s3_bucket_public_access_block.removed"], ["GEN-001", "S3-001"])

    def test_security_group(self):
        self.assertEqual(self.found["aws_security_group_rule.widen"], ["GEN-002", "SG-001"])
        self.assertEqual(self.found["aws_security_group.inline"], ["SG-001"])

    def test_moved(self):
        self.assertTrue(self.by_address["aws_sqs_queue.renamed"].moved)


if __name__ == "__main__":
    unittest.main()
