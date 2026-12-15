"""公開前の最終レビューで見つけた問題の回帰テスト。"""

import contextlib
import io
import json
import os
import pathlib
import stat
import tempfile
import unittest
from unittest import mock

from jiku_tfreview import analyzer as A
from jiku_tfreview import cli, loader, report
from jiku_tfreview import rules as R
from jiku_tfreview.loader import parse_plan
from tests.helpers import allow, change, plan, policy, rule_ids, run

ROOT = pathlib.Path(__file__).resolve().parent.parent


def run_cli(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main(list(args))
    return code, out.getvalue(), err.getvalue()


class ReplaceOrderTest(unittest.TestCase):
    def test_orders_are_distinguished(self):
        analysis = run(
            change("aws_db_instance", ["delete", "create"], {}, {}, name="a"),
            change("aws_db_instance", ["create", "delete"], {}, {}, name="b"),
            change("aws_db_instance", ["create", "forget"], {}, {}, name="c"),
        )
        self.assertEqual(
            [c.replace_order for c in analysis.changes],
            [A.DESTROY_THEN_CREATE, A.CREATE_THEN_DESTROY, A.CREATE_THEN_FORGET],
        )
        self.assertEqual(analysis.counts()[A.REPLACE], 3)
        text = report.render_markdown(analysis)
        self.assertIn("- 変更種別: 置き換え(削除してから作成)", text)
        self.assertIn("- 変更種別: 置き換え(作成してから削除)", text)
        self.assertIn("| 置き換えのうち、作成してから削除 | 1 |", text)
        actions = [f["action"] for f in report.build_ai_output(analysis)["findings"]]
        self.assertIn("置き換え(作成してから削除)", actions)

    def test_create_then_forget_is_not_reported_as_deletion(self):
        self.assertEqual(rule_ids(run(change("aws_db_instance", ["create", "forget"], {}, {}))), ["DATA-003"])
        self.assertEqual(rule_ids(run(change("aws_route53_record", ["create", "forget"], {}, {}))), [])

    def test_non_replace_has_no_order(self):
        analysis = run(change("aws_db_instance", ["update"], {}, {}))
        self.assertEqual(analysis.changes[0].replace_order, "")
        self.assertEqual(analysis.changes[0].action_label(), A.UPDATE)

    def test_deposed_object_is_labelled(self):
        entry = change("aws_ebs_volume", ["delete"], {}, None)
        entry["deposed"] = "00000000"
        analysis = run(entry)
        self.assertTrue(analysis.changes[0].deposed)
        self.assertIn("置き換えの途中で残った古いオブジェクト", report.render_markdown(analysis))


class UnreadableContentTest(unittest.TestCase):
    def test_unexpected_shapes_are_undetermined(self):
        cases = [
            (["create"], None, "text"),
            (["create"], None, None),
            (["update"], None, {}),
            (["update"], {}, [1]),
            (["delete", "create"], "x", {}),
            (["delete"], None, None),
        ]
        for actions, before, after in cases:
            with self.subTest(actions=actions, before=before, after=after):
                self.assertIn("GEN-004", rule_ids(run(change("aws_iam_policy", actions, before, after))))

    def test_unknown_marker_of_wrong_type_is_undetermined(self):
        entry = change("aws_security_group_rule", ["create"], None, {"type": "ingress"})
        entry["change"]["after_unknown"] = "text"
        self.assertEqual(rule_ids(run(entry)), ["GEN-004"])

    def test_normal_shapes_are_not_flagged(self):
        analysis = run(
            change("aws_vpc", ["create"], None, {}, name="a"),
            change("aws_vpc", ["update"], {}, {}, name="b"),
            change("aws_vpc", ["no-op"], None, None, name="c"),
        )
        self.assertEqual(rule_ids(analysis), [])

    def test_every_undetermined_rule_has_the_undetermined_severity(self):
        for rule_id in ("GEN-003", "GEN-004", "IAM-900", "IAM-901", "SG-900", "SG-901", "S3-900", "S3-901", "PROT-900"):
            self.assertEqual(R.RULES[rule_id].severity, R.UNDETERMINED)


class SecurityGroupFixTest(unittest.TestCase):
    def ingress(self, port, v4=(), v6=()):
        return {"protocol": "tcp", "from_port": port, "to_port": port, "cidr_blocks": list(v4), "ipv6_cidr_blocks": list(v6)}

    def test_second_open_port_on_already_open_group_is_detected(self):
        before = {"ingress": [self.ingress(22, v4=["0.0.0.0/0"])]}
        after = {"ingress": [self.ingress(22, v4=["0.0.0.0/0"]), self.ingress(3389, v4=["0.0.0.0/0"])]}
        self.assertEqual(rule_ids(run(change("aws_security_group", ["update"], before, after))), ["SG-001"])

    def test_unchanged_open_rules_are_not_reported_again(self):
        values = {"ingress": [self.ingress(22, v4=["0.0.0.0/0"]), self.ingress(443, v6=["::/0"])]}
        self.assertEqual(rule_ids(run(change("aws_security_group", ["update"], values, values))), [])

    def test_whole_ingress_unknown_has_its_own_rule(self):
        analysis = run(change("aws_security_group", ["create"], None, {"name": "x"}, {"ingress": True}))
        self.assertEqual(rule_ids(analysis), ["SG-901"])

    def test_partially_unknown_ingress(self):
        after = {"ingress": [self.ingress(22)]}
        unknown = {"ingress": [{"cidr_blocks": [True]}]}
        self.assertEqual(rule_ids(run(change("aws_security_group", ["create"], None, after, unknown))), ["SG-900"])

    def test_non_object_ingress_entry_is_undetermined(self):
        self.assertEqual(rule_ids(run(change("aws_security_group", ["create"], None, {"ingress": ["x"]}))), ["SG-900"])

    def test_known_open_rule_is_still_reported_next_to_unknown(self):
        after = {"ingress": [self.ingress(22, v6=["::/0"])]}
        unknown = {"ingress": [{"cidr_blocks": [True]}]}
        self.assertEqual(rule_ids(run(change("aws_security_group", ["create"], None, after, unknown))), ["SG-001", "SG-900"])


class S3FixTest(unittest.TestCase):
    def test_bucket_acl_unknown_has_its_own_rule(self):
        self.assertEqual(rule_ids(run(change("aws_s3_bucket", ["create"], None, {}, {"acl": True}))), ["S3-901"])
        self.assertEqual(rule_ids(run(change("aws_s3_bucket_acl", ["create"], None, {}, {"acl": True}))), ["S3-900"])

    def test_acl_of_wrong_type_is_undetermined(self):
        self.assertEqual(rule_ids(run(change("aws_s3_bucket_acl", ["create"], None, {"acl": ["public-read"]}))), ["S3-900"])

    def test_bucket_without_acl_is_not_flagged(self):
        self.assertEqual(rule_ids(run(change("aws_s3_bucket", ["update"], {"acl": None}, {"acl": None}))), [])


class IamFixTest(unittest.TestCase):
    def test_not_resource_allow(self):
        after = policy({"Effect": "Allow", "Action": "s3:GetObject", "NotResource": "arn:aws:s3:::x/*"})
        self.assertEqual(rule_ids(run(change("aws_iam_policy", ["create"], None, {"policy": after}))), ["IAM-003", "IAM-004"])

    def test_not_principal_allow(self):
        trust = policy({"Effect": "Allow", "Action": "sts:AssumeRole", "NotPrincipal": {"AWS": "arn:aws:iam::000000000000:root"}})
        self.assertEqual(rule_ids(run(change("aws_iam_role", ["create"], None, {"assume_role_policy": trust}))), ["IAM-021"])
        bucket = policy({"Effect": "Allow", "Action": "s3:GetObject", "NotPrincipal": {"AWS": "arn:aws:iam::000000000000:root"}, "Resource": "*"})
        self.assertEqual(rule_ids(run(change("aws_s3_bucket_policy", ["create"], None, {"policy": bucket}))), ["S3-003"])

    def test_condition_does_not_suppress_detection(self):
        after = policy(allow("*", "*", Condition={"StringEquals": {"aws:PrincipalOrgID": "o-example"}}))
        self.assertEqual(rule_ids(run(change("aws_iam_policy", ["create"], None, {"policy": after}))), ["IAM-001", "IAM-004"])

    def test_deny_with_not_action_is_not_an_allow(self):
        after = policy({"Effect": "Deny", "NotAction": "iam:*", "Resource": "*"})
        self.assertEqual(rule_ids(run(change("aws_iam_policy", ["create"], None, {"policy": after}))), [])

    def test_invalid_effect_or_action_is_undetermined(self):
        for statement in ({"Effect": "allow", "Action": "*"}, {"Action": "*"}, {"Effect": "Allow", "Action": [1]}, {"Effect": "Allow", "Action": {"a": 1}}):
            with self.subTest(statement=statement):
                after = json.dumps({"Statement": [statement]})
                self.assertEqual(rule_ids(run(change("aws_iam_policy", ["create"], None, {"policy": after}))), ["IAM-901"])

    def test_trust_policy_change_on_replace(self):
        old = policy({"Effect": "Allow", "Action": "sts:AssumeRole", "Principal": {"Service": "ec2.amazonaws.com"}})
        new = policy({"Effect": "Allow", "Action": "sts:AssumeRole", "Principal": {"Service": "lambda.amazonaws.com"}})
        analysis = run(change("aws_iam_role", ["delete", "create"], {"assume_role_policy": old}, {"assume_role_policy": new}))
        self.assertEqual(rule_ids(analysis), ["GEN-002", "IAM-020"])

    def test_policy_rules_state_that_effective_permissions_are_not_evaluated(self):
        policy_rules = ["IAM-001", "IAM-002", "IAM-003", "IAM-004", "IAM-005", "IAM-010", "IAM-011", "IAM-020", "IAM-021", "S3-003"]
        for rule_id in policy_rules:
            self.assertIn(R.POLICY_CAVEAT, R.RULES[rule_id].message, msg=rule_id)
        for rule in R.RULES.values():
            for text in (rule.title, rule.message, *rule.checks):
                self.assertNotIn("権限の追加", text)
                self.assertNotIn("問題ない", text)


class WordingTest(unittest.TestCase):
    def test_zero_findings_is_not_called_safe(self):
        analysis = run(change("aws_vpc", ["create"], None, {}))
        text = report.render_markdown(analysis)
        self.assertIn(report.NO_FINDINGS_TEXT, text)
        self.assertIn("安全であることや、問題が無いことを意味しない", text)
        self.assertIn("安全であることを意味しない", report.build_ai_output(analysis)["notice"])

    def test_handling_notice_is_at_the_top(self):
        text = report.render_markdown(run())
        self.assertLess(text.index(report.HANDLING_NOTICE), text.index("## "))
        self.assertIn("そのまま AI に送信しない", report.HANDLING_NOTICE)

    def test_ai_notice_does_not_promise_complete_removal(self):
        self.assertIn("保証しない", report.AI_NOTICE)


class OutputFileTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.plan = os.path.join(self.directory.name, "plan.json")
        self.content = json.dumps(plan(change("aws_db_instance", ["delete"], {}, None)))
        pathlib.Path(self.plan).write_text(self.content, encoding="utf-8")

    def path(self, name):
        return os.path.join(self.directory.name, name)

    def test_refuses_to_overwrite_the_input(self):
        for args in (("-o", self.plan), ("--ai-output", self.plan), ("-o", self.plan, "--force")):
            with self.subTest(args=args):
                code, out, err = run_cli(self.plan, *args)
                self.assertEqual(code, cli.EXIT_OUTPUT_ERROR)
                self.assertEqual(pathlib.Path(self.plan).read_text(encoding="utf-8"), self.content)

    def test_refuses_to_overwrite_the_input_through_a_symlink(self):
        link = self.path("link.md")
        os.symlink(self.plan, link)
        code, out, err = run_cli(self.plan, "-o", link, "--force")
        self.assertEqual(code, cli.EXIT_OUTPUT_ERROR)
        self.assertEqual(pathlib.Path(self.plan).read_text(encoding="utf-8"), self.content)

    def test_does_not_write_through_a_symlink(self):
        target = self.path("target.txt")
        pathlib.Path(target).write_text("keep", encoding="utf-8")
        link = self.path("link.md")
        os.symlink(target, link)
        code, out, err = run_cli(self.plan, "-o", link, "--force")
        self.assertEqual(code, cli.EXIT_OUTPUT_ERROR)
        self.assertEqual(pathlib.Path(target).read_text(encoding="utf-8"), "keep")

    def test_existing_file_needs_force(self):
        existing = self.path("report.md")
        pathlib.Path(existing).write_text("keep", encoding="utf-8")
        code, out, err = run_cli(self.plan, "-o", existing)
        self.assertEqual(code, cli.EXIT_OUTPUT_ERROR)
        self.assertEqual(pathlib.Path(existing).read_text(encoding="utf-8"), "keep")
        code, out, err = run_cli(self.plan, "-o", existing, "--force")
        self.assertEqual(code, 0)
        self.assertIn("DATA-001", pathlib.Path(existing).read_text(encoding="utf-8"))

    def test_same_path_for_both_outputs_is_refused(self):
        code, out, err = run_cli(self.plan, "-o", self.path("a"), "--ai-output", self.path("a"))
        self.assertEqual(code, cli.EXIT_OUTPUT_ERROR)
        self.assertFalse(os.path.exists(self.path("a")))

    def test_new_files_are_owner_only(self):
        report_path, ai_path = self.path("report.md"), self.path("ai.json")
        previous = os.umask(0)
        try:
            code, out, err = run_cli(self.plan, "-o", report_path, "--ai-output", ai_path)
        finally:
            os.umask(previous)
        self.assertEqual(code, 0)
        for path in (report_path, ai_path):
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)

    def test_forced_overwrite_tightens_permissions(self):
        existing = self.path("report.md")
        pathlib.Path(existing).write_text("old", encoding="utf-8")
        os.chmod(existing, 0o644)
        run_cli(self.plan, "-o", existing, "--force")
        self.assertEqual(stat.S_IMODE(os.stat(existing).st_mode), 0o600)

    def test_missing_output_directory(self):
        code, out, err = run_cli(self.plan, "-o", self.path("no-such-dir/report.md"))
        self.assertEqual(code, cli.EXIT_OUTPUT_ERROR)
        self.assertNotIn("Traceback", err)

    def test_input_cannot_choose_output_paths(self):
        hostile = plan(change("aws_db_instance", ["delete"], {"output": self.path("evil.md")}, None, name="../../evil"))
        hostile["output"] = self.path("evil.md")
        hostile["ai_output"] = self.path("evil.json")
        pathlib.Path(self.plan).write_text(json.dumps(hostile), encoding="utf-8")
        before = sorted(os.listdir(self.directory.name))
        code, out, err = run_cli(self.plan)
        self.assertEqual(code, 0)
        self.assertEqual(sorted(os.listdir(self.directory.name)), before)

    def test_oversized_input_is_refused_without_reading_it_all(self):
        with mock.patch.object(loader, "MAX_INPUT_BYTES", 10):
            code, out, err = run_cli(self.plan)
        self.assertEqual(code, cli.EXIT_INPUT_ERROR)
        self.assertIn("大きすぎる", err)

    def test_directory_as_input(self):
        code, out, err = run_cli(self.directory.name)
        self.assertEqual(code, cli.EXIT_INPUT_ERROR)

    def test_many_changes_are_handled(self):
        entries = [change("aws_lambda_function", ["update"], {}, {}, name=f"f{i}") for i in range(20000)]
        analysis = A.analyze(parse_plan(json.dumps(plan(*entries))))
        text = report.render_markdown(analysis)
        self.assertIn("ほか 19950 件", text)
        self.assertLess(len(text), 20000)


class DocumentationConsistencyTest(unittest.TestCase):
    def test_rules_document_lists_every_rule_and_type(self):
        text = (ROOT / "docs" / "rules.md").read_text(encoding="utf-8")
        for rule in R.RULES.values():
            self.assertIn(f"| {rule.rule_id} | {rule.severity} | {rule.title} |", text)
        for resource_type in R.KNOWN_RESOURCE_TYPES:
            self.assertIn(f"`{resource_type}`", text)
        self.assertIn(f"ルールは {len(R.RULES)} 個", text)

    def test_version_is_consistent(self):
        from jiku_tfreview import __version__
        self.assertEqual(__version__, "0.1.0")
        self.assertIn(f"## [{__version__}]", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"))

    def test_readme_exit_codes_match(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        for code in (cli.EXIT_OK, cli.EXIT_INPUT_ERROR, cli.EXIT_OUTPUT_ERROR, cli.EXIT_INTERNAL_ERROR):
            self.assertIn(f"| {code} |", text)


if __name__ == "__main__":
    unittest.main()
