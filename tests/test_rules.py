import unittest

from tests.helpers import allow, change, policy, rule_ids, run

OPEN4 = ["0.0.0.0/0"]
OPEN6 = ["::/0"]


def sg_rule(after, before=None, actions=None, unknown=None):
    base = {"type": "ingress", "protocol": "tcp", "from_port": 443, "to_port": 443}
    return change(
        "aws_security_group_rule",
        actions or (["update"] if before is not None else ["create"]),
        ({**base, **before} if before is not None else None),
        {**base, **after},
        unknown,
    )


class SecurityGroupTest(unittest.TestCase):
    def test_ipv4_open_on_ordinary_port(self):
        self.assertEqual(rule_ids(run(sg_rule({"cidr_blocks": OPEN4}))), ["SG-002"])

    def test_ipv6_open_on_ordinary_port(self):
        self.assertEqual(rule_ids(run(sg_rule({"ipv6_cidr_blocks": OPEN6}))), ["SG-002"])

    def test_ipv6_written_in_long_form(self):
        self.assertEqual(rule_ids(run(sg_rule({"ipv6_cidr_blocks": ["0:0:0:0:0:0:0:0/0"]}))), ["SG-002"])

    def test_sensitive_ports(self):
        for port in (22, 3389, 3306, 5432):
            with self.subTest(port=port):
                ids = rule_ids(run(sg_rule({"cidr_blocks": OPEN4, "from_port": port, "to_port": port})))
                self.assertEqual(ids, ["SG-001"])

    def test_range_containing_sensitive_port(self):
        ids = rule_ids(run(sg_rule({"ipv6_cidr_blocks": OPEN6, "from_port": 20, "to_port": 30})))
        self.assertEqual(ids, ["SG-001"])

    def test_all_protocols(self):
        ids = rule_ids(run(sg_rule({"cidr_blocks": OPEN4, "protocol": "-1", "from_port": 0, "to_port": 0})))
        self.assertEqual(ids, ["SG-001"])

    def test_restricted_cidr_is_not_flagged(self):
        analysis = run(sg_rule({"cidr_blocks": ["10.0.0.0/8"], "ipv6_cidr_blocks": ["2001:db8::/32"], "from_port": 22, "to_port": 22}))
        self.assertEqual(rule_ids(analysis), [])

    def test_egress_is_not_flagged(self):
        self.assertEqual(rule_ids(run(sg_rule({"type": "egress", "cidr_blocks": OPEN4}))), [])

    def test_already_open_rule_is_not_flagged_again(self):
        analysis = run(sg_rule({"cidr_blocks": OPEN4, "description": "b"}, before={"cidr_blocks": OPEN4, "description": "a"}))
        self.assertEqual(rule_ids(analysis), [])

    def test_adding_ipv6_to_ipv4_open_rule_is_flagged(self):
        analysis = run(sg_rule({"cidr_blocks": OPEN4, "ipv6_cidr_blocks": OPEN6}, before={"cidr_blocks": OPEN4}))
        self.assertEqual(rule_ids(analysis), ["SG-002"])
        self.assertEqual(analysis.changes[0].findings[0].notes, ("IPv6 の全公開",))

    def test_inline_ingress_of_security_group(self):
        after = {"ingress": [
            {"protocol": "tcp", "from_port": 80, "to_port": 80, "cidr_blocks": ["10.0.0.0/8"], "ipv6_cidr_blocks": []},
            {"protocol": "tcp", "from_port": 22, "to_port": 22, "cidr_blocks": [], "ipv6_cidr_blocks": OPEN6},
        ]}
        self.assertEqual(rule_ids(run(change("aws_security_group", ["create"], None, after))), ["SG-001"])

    def test_vpc_ingress_rule_resource(self):
        after = {"ip_protocol": "tcp", "from_port": 443, "to_port": 443, "cidr_ipv4": "0.0.0.0/0"}
        self.assertEqual(rule_ids(run(change("aws_vpc_security_group_ingress_rule", ["create"], None, after))), ["SG-002"])
        after = {"ip_protocol": "-1", "cidr_ipv6": "::/0"}
        self.assertEqual(rule_ids(run(change("aws_vpc_security_group_ingress_rule", ["create"], None, after))), ["SG-001"])

    def test_unknown_cidr_is_undetermined(self):
        analysis = run(sg_rule({"cidr_blocks": None}, unknown={"cidr_blocks": True}))
        self.assertEqual(rule_ids(analysis), ["SG-900"])
        analysis = run(sg_rule({"ipv6_cidr_blocks": None}, unknown={"ipv6_cidr_blocks": [True]}))
        self.assertEqual(rule_ids(analysis), ["SG-900"])

    def test_unreadable_cidr_is_undetermined_not_safe(self):
        # 最終レビューでの仕様変更: 読めない送信元を「検出なし」にせず、判定不能として表示する。
        for cidrs in (["not-a-cidr"], [5], [None], ["10.0.0.0/8", "bad"]):
            with self.subTest(cidrs=cidrs):
                self.assertEqual(rule_ids(run(sg_rule({"cidr_blocks": cidrs}))), ["SG-900"])


class IamTest(unittest.TestCase):
    def iam(self, before, after, resource_type="aws_iam_policy", unknown=None):
        actions = ["create"] if before is None else ["update"]
        return run(change(
            resource_type, actions,
            None if before is None else {"policy": before},
            {"policy": after}, unknown,
        ))

    def test_admin_action_added(self):
        analysis = self.iam(policy(allow("s3:GetObject")), policy(allow("*", "*")))
        self.assertEqual(rule_ids(analysis), ["IAM-001", "IAM-004"])

    def test_not_action_allow_is_treated_as_admin(self):
        after = policy({"Effect": "Allow", "NotAction": "iam:*", "Resource": "arn:aws:s3:::x"})
        self.assertEqual(rule_ids(self.iam(None, after)), ["IAM-001"])

    def test_service_wildcard_added(self):
        analysis = self.iam(policy(allow("s3:GetObject")), policy(allow(["s3:GetObject", "iam:*"])))
        self.assertEqual(rule_ids(analysis), ["IAM-002"])

    def test_action_added(self):
        analysis = self.iam(policy(allow("s3:GetObject")), policy(allow(["s3:GetObject", "s3:PutObject"])))
        self.assertEqual(rule_ids(analysis), ["IAM-003"])

    def test_new_policy_with_allow_is_flagged(self):
        self.assertEqual(rule_ids(self.iam(None, policy(allow("s3:GetObject")))), ["IAM-003"])

    def test_resource_widened(self):
        analysis = self.iam(policy(allow("s3:GetObject")), policy(allow("s3:GetObject", "*")))
        self.assertEqual(rule_ids(analysis), ["IAM-004"])

    def test_deny_removed(self):
        deny = {"Effect": "Deny", "Action": "s3:DeleteObject", "Resource": "*"}
        analysis = self.iam(policy(allow("s3:GetObject"), deny), policy(allow("s3:GetObject")))
        self.assertEqual(rule_ids(analysis), ["IAM-005"])

    def test_narrowing_and_unchanged_are_not_flagged(self):
        wide = policy(allow(["s3:GetObject", "s3:PutObject"], "*"))
        narrow = policy(allow("s3:GetObject"))
        self.assertEqual(rule_ids(self.iam(wide, narrow)), [])
        self.assertEqual(rule_ids(self.iam(wide, wide)), [])

    def test_action_case_difference_is_not_an_addition(self):
        self.assertEqual(rule_ids(self.iam(policy(allow("s3:getobject")), policy(allow("S3:GetObject")))), [])

    def test_deny_only_policy_is_not_flagged(self):
        after = policy({"Effect": "Deny", "Action": "*", "Resource": "*"})
        self.assertEqual(rule_ids(self.iam(None, after)), [])

    def test_inline_policy_resource_types(self):
        for resource_type in ("aws_iam_role_policy", "aws_iam_user_policy", "aws_iam_group_policy"):
            with self.subTest(resource_type=resource_type):
                self.assertEqual(rule_ids(self.iam(None, policy(allow("*", "arn:aws:s3:::x")), resource_type)), ["IAM-001"])

    def test_unknown_policy_is_undetermined(self):
        self.assertEqual(rule_ids(self.iam(policy(allow("s3:GetObject")), None, unknown={"policy": True})), ["IAM-900"])

    def test_unreadable_policy_is_undetermined(self):
        for broken in ("{not json", "[1, 2]", '{"Statement": ["text"]}', 42):
            with self.subTest(broken=broken):
                self.assertEqual(rule_ids(self.iam(None, broken)), ["IAM-901"])

    def test_admin_managed_policy_attachment(self):
        for name in ("AdministratorAccess", "PowerUserAccess", "IAMFullAccess"):
            with self.subTest(name=name):
                after = {"role": "r", "policy_arn": f"arn:aws:iam::aws:policy/{name}"}
                analysis = run(change("aws_iam_role_policy_attachment", ["create"], None, after))
                self.assertEqual(rule_ids(analysis), ["IAM-010"])

    def test_other_attachment_is_low(self):
        after = {"user": "u", "policy_arn": "arn:aws:iam::aws:policy/ReadOnlyAccess"}
        self.assertEqual(rule_ids(run(change("aws_iam_user_policy_attachment", ["create"], None, after))), ["IAM-011"])

    def test_customer_policy_named_like_admin_is_not_treated_as_aws_managed(self):
        after = {"role": "r", "policy_arn": "arn:aws:iam::000000000000:policy/AdministratorAccess"}
        self.assertEqual(rule_ids(run(change("aws_iam_role_policy_attachment", ["create"], None, after))), ["IAM-011"])

    def test_unchanged_attachment_is_not_flagged(self):
        values = {"role": "r", "policy_arn": "arn:aws:iam::aws:policy/AdministratorAccess"}
        self.assertEqual(rule_ids(run(change("aws_iam_role_policy_attachment", ["update"], values, values))), [])

    def test_unknown_attachment_is_undetermined(self):
        analysis = run(change("aws_iam_role_policy_attachment", ["create"], None, {"role": "r"}, {"policy_arn": True}))
        self.assertEqual(rule_ids(analysis), ["IAM-900"])

    def test_trust_policy_change(self):
        old = policy({"Effect": "Allow", "Action": "sts:AssumeRole", "Principal": {"Service": "ec2.amazonaws.com"}})
        new = policy({"Effect": "Allow", "Action": "sts:AssumeRole", "Principal": {"Service": "lambda.amazonaws.com"}})
        analysis = run(change("aws_iam_role", ["update"], {"assume_role_policy": old}, {"assume_role_policy": new}))
        self.assertEqual(rule_ids(analysis), ["IAM-020"])
        analysis = run(change("aws_iam_role", ["update"], {"assume_role_policy": old}, {"assume_role_policy": old}))
        self.assertEqual(rule_ids(analysis), [])
        analysis = run(change("aws_iam_role", ["create"], None, {"assume_role_policy": new}))
        self.assertEqual(rule_ids(analysis), [])

    def test_trust_policy_with_star_principal(self):
        for principal in ("*", {"AWS": "*"}, {"AWS": ["arn:aws:iam::000000000000:root", "*"]}):
            with self.subTest(principal=principal):
                new = policy({"Effect": "Allow", "Action": "sts:AssumeRole", "Principal": principal})
                analysis = run(change("aws_iam_role", ["create"], None, {"assume_role_policy": new}))
                self.assertEqual(rule_ids(analysis), ["IAM-021"])


class S3Test(unittest.TestCase):
    ALL_ON = {"block_public_acls": True, "block_public_policy": True, "ignore_public_acls": True, "restrict_public_buckets": True}

    def test_block_disabled_on_update(self):
        after = {**self.ALL_ON, "block_public_policy": False}
        analysis = run(change("aws_s3_bucket_public_access_block", ["update"], self.ALL_ON, after))
        self.assertEqual(rule_ids(analysis), ["S3-001"])

    def test_block_deleted(self):
        analysis = run(change("aws_s3_bucket_public_access_block", ["delete"], self.ALL_ON, None))
        self.assertEqual(rule_ids(analysis), ["GEN-001", "S3-001"])

    def test_block_created_partially_off(self):
        after = {**self.ALL_ON, "ignore_public_acls": False}
        self.assertEqual(rule_ids(run(change("aws_s3_bucket_public_access_block", ["create"], None, after))), ["S3-002"])

    def test_block_created_fully_on_or_enabled_is_not_flagged(self):
        self.assertEqual(rule_ids(run(change("aws_s3_bucket_public_access_block", ["create"], None, self.ALL_ON))), [])
        before = {**self.ALL_ON, "block_public_acls": False}
        self.assertEqual(rule_ids(run(change("aws_s3_bucket_public_access_block", ["update"], before, self.ALL_ON))), [])

    def test_block_unknown_is_undetermined(self):
        analysis = run(change("aws_s3_bucket_public_access_block", ["update"], self.ALL_ON, {}, {"block_public_acls": True}))
        self.assertEqual(rule_ids(analysis), ["S3-900"])

    def test_bucket_policy_with_star_principal(self):
        public = policy({"Effect": "Allow", "Action": "s3:GetObject", "Resource": "*", "Principal": "*"})
        private = policy({"Effect": "Allow", "Action": "s3:GetObject", "Resource": "*", "Principal": {"AWS": "arn:aws:iam::000000000000:root"}})
        self.assertEqual(rule_ids(run(change("aws_s3_bucket_policy", ["create"], None, {"policy": public}))), ["S3-003"])
        self.assertEqual(rule_ids(run(change("aws_s3_bucket_policy", ["create"], None, {"policy": private}))), [])
        self.assertEqual(rule_ids(run(change("aws_s3_bucket_policy", ["update"], {"policy": public}, {"policy": public}))), [])
        self.assertEqual(rule_ids(run(change("aws_s3_bucket_policy", ["update"], {}, {}, {"policy": True}))), ["S3-900"])

    def test_public_acl(self):
        self.assertEqual(rule_ids(run(change("aws_s3_bucket_acl", ["create"], None, {"acl": "public-read"}))), ["S3-004"])
        self.assertEqual(rule_ids(run(change("aws_s3_bucket_acl", ["create"], None, {"acl": "private"}))), [])
        self.assertEqual(rule_ids(run(change("aws_s3_bucket_acl", ["update"], {"acl": "private"}, {}, {"acl": True}))), ["S3-900"])


class ProtectionTest(unittest.TestCase):
    def test_deletion_protection_disabled(self):
        cases = {
            "aws_db_instance": "deletion_protection",
            "aws_rds_cluster": "deletion_protection",
            "aws_dynamodb_table": "deletion_protection_enabled",
            "aws_lb": "enable_deletion_protection",
            "aws_instance": "disable_api_termination",
        }
        for resource_type, attribute in cases.items():
            with self.subTest(resource_type=resource_type):
                analysis = run(change(resource_type, ["update"], {attribute: True}, {attribute: False}))
                self.assertEqual(rule_ids(analysis), ["PROT-001"])

    def test_enabling_or_keeping_protection_is_not_flagged(self):
        self.assertEqual(rule_ids(run(change("aws_db_instance", ["update"], {"deletion_protection": False}, {"deletion_protection": True}))), [])
        self.assertEqual(rule_ids(run(change("aws_db_instance", ["update"], {"deletion_protection": True}, {"deletion_protection": True}))), [])
        self.assertEqual(rule_ids(run(change("aws_db_instance", ["update"], {"deletion_protection": False}, {"deletion_protection": False}))), [])

    def test_unknown_protection_is_undetermined(self):
        analysis = run(change("aws_db_instance", ["update"], {"deletion_protection": True}, {}, {"deletion_protection": True}))
        self.assertEqual(rule_ids(analysis), ["PROT-900"])

    def test_skip_final_snapshot(self):
        analysis = run(change("aws_db_instance", ["update"], {"skip_final_snapshot": False}, {"skip_final_snapshot": True}))
        self.assertEqual(rule_ids(analysis), ["PROT-002"])
        analysis = run(change("aws_db_instance", ["update"], {"skip_final_snapshot": True}, {"skip_final_snapshot": True}))
        self.assertEqual(rule_ids(analysis), [])

    def test_force_destroy(self):
        analysis = run(change("aws_s3_bucket", ["update"], {"force_destroy": False}, {"force_destroy": True}))
        self.assertEqual(rule_ids(analysis), ["PROT-003"])
        analysis = run(change("aws_s3_bucket", ["update"], {"force_destroy": True}, {"force_destroy": False}))
        self.assertEqual(rule_ids(analysis), [])


if __name__ == "__main__":
    unittest.main()
