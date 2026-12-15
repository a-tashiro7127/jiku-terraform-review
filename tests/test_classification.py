import unittest

from jiku_tfreview import analyzer as A
from tests.helpers import change, rule_ids, run


class ClassificationTest(unittest.TestCase):
    def test_each_action_is_classified(self):
        analysis = run(
            change("aws_vpc", ["create"], None, {}, name="a"),
            change("aws_vpc", ["update"], {}, {}, name="b"),
            change("aws_vpc", ["delete"], {}, None, name="c"),
            change("aws_vpc", ["delete", "create"], {}, {}, name="d"),
            change("aws_vpc", ["create", "delete"], {}, {}, name="e"),
            change("aws_vpc", ["no-op"], {}, {}, name="f"),
            change("aws_vpc", ["forget"], {}, None, name="g"),
        )
        counts = analysis.counts()
        self.assertEqual(counts[A.CREATE], 1)
        self.assertEqual(counts[A.UPDATE], 1)
        self.assertEqual(counts[A.DELETE], 1)
        self.assertEqual(counts[A.REPLACE], 2)
        self.assertEqual(counts[A.NOOP], 1)
        self.assertEqual(counts[A.FORGET], 1)
        self.assertEqual(counts[A.UNKNOWN_ACTION], 0)

    def test_moved_is_counted_separately_from_action(self):
        analysis = run(
            change("aws_vpc", ["no-op"], {}, {}, previous_address="aws_vpc.old"),
            change("aws_vpc", ["update"], {}, {}, name="y", previous_address="aws_vpc.old2"),
            change("aws_vpc", ["no-op"], {}, {}, name="z"),
        )
        self.assertEqual(analysis.moved_count(), 2)
        self.assertEqual(analysis.counts()[A.NOOP], 2)
        self.assertEqual(analysis.counts()[A.UPDATE], 1)

    def test_import_is_counted(self):
        entry = change("aws_vpc", ["no-op"], {}, {})
        entry["change"]["importing"] = {"id": "vpc-000"}
        self.assertEqual(run(entry).imported_count(), 1)

    def test_unknown_action_is_reported_as_undetermined(self):
        for actions in (["explode"], [], "create", None, ["create", 1]):
            with self.subTest(actions=actions):
                analysis = run(change("aws_vpc", actions, {}, {}))
                self.assertEqual(analysis.counts()[A.UNKNOWN_ACTION], 1)
                self.assertEqual(rule_ids(analysis), ["GEN-003"])

    def test_data_sources_are_not_counted_or_evaluated(self):
        entry = change("aws_s3_bucket", ["read"], None, {})
        entry["mode"] = "data"
        analysis = run(entry)
        self.assertEqual(sum(analysis.counts().values()), 0)
        self.assertEqual(rule_ids(analysis), [])

    def test_empty_plan(self):
        analysis = run()
        self.assertEqual(sum(analysis.counts().values()), 0)
        self.assertEqual(rule_ids(analysis), [])

    def test_plan_without_resource_changes_key(self):
        from jiku_tfreview.analyzer import analyze
        from jiku_tfreview.loader import parse_plan
        analysis = analyze(parse_plan('{"format_version": "1.2"}'))
        self.assertEqual(analysis.changes, [])

    def test_malformed_entries_are_skipped_and_counted(self):
        analysis = run("text", 1, None, {"address": "a"}, {"change": "x"}, change("aws_vpc", ["create"], None, {}))
        self.assertEqual(analysis.skipped_entries, 5)
        self.assertEqual(analysis.counts()[A.CREATE], 1)

    def test_replace_attributes_are_collected(self):
        entry = change("aws_db_instance", ["delete", "create"], {}, {})
        entry["change"]["replace_paths"] = [["engine_version"], ["tags", "x"], ["engine_version"], [0], "bad"]
        analysis = run(entry)
        self.assertEqual(analysis.changes[0].replace_attributes, ("engine_version", "tags"))


class GeneralRuleTest(unittest.TestCase):
    def test_data_resource_delete_and_replace(self):
        self.assertEqual(rule_ids(run(change("aws_db_instance", ["delete"], {}, None))), ["DATA-001"])
        self.assertEqual(rule_ids(run(change("aws_dynamodb_table", ["delete", "create"], {}, {}))), ["DATA-002"])
        self.assertEqual(rule_ids(run(change("aws_s3_bucket", ["forget"], {}, None))), ["DATA-003"])

    def test_other_resource_delete_and_replace(self):
        self.assertEqual(rule_ids(run(change("aws_route53_record", ["delete"], {}, None))), ["GEN-001"])
        self.assertEqual(rule_ids(run(change("aws_route53_record", ["delete", "create"], {}, {}))), ["GEN-002"])

    def test_create_update_noop_of_data_resource_are_not_flagged(self):
        analysis = run(
            change("aws_db_instance", ["create"], None, {}, name="a"),
            change("aws_db_instance", ["update"], {}, {}, name="b"),
            change("aws_db_instance", ["no-op"], {}, {}, name="c"),
            change("aws_route53_record", ["forget"], {}, None, name="d"),
        )
        self.assertEqual(rule_ids(analysis), [])

    def test_unsupported_resource_is_marked_uncovered(self):
        analysis = run(
            change("aws_lambda_function", ["update"], {}, {}),
            change("google_storage_bucket", ["update"], {}, {}),
            change("aws_db_instance", ["update"], {}, {}),
        )
        self.assertEqual([c.covered for c in analysis.changes], [False, False, True])


if __name__ == "__main__":
    unittest.main()
