"""Terraform 1.15.7 が実際に出力した plan JSON を読めることを確認する。

fixtures/terraform_1_15_builtin_plan.json は、組み込みの terraform_data だけを使う
自作の構成から生成した。AWS のプロバイダーと認証情報は使っていない。
AWS のリソースを含む実際の plan での確認は行っていない。
"""

import pathlib
import unittest

from jiku_tfreview import analyzer as A
from jiku_tfreview.loader import load_plan
from jiku_tfreview.report import render_ai_json, render_markdown

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "terraform_1_15_builtin_plan.json"


class RealPlanTest(unittest.TestCase):
    def setUp(self):
        self.analysis = A.analyze(load_plan(str(FIXTURE)))
        self.by_address = {c.address: c for c in self.analysis.changes}

    def test_actions(self):
        expected = {
            "terraform_data.created": A.CREATE,
            "terraform_data.updated": A.UPDATE,
            "terraform_data.deleted": A.DELETE,
            "terraform_data.replaced": A.REPLACE,
            "terraform_data.unchanged": A.NOOP,
            "terraform_data.after_move": A.NOOP,
        }
        self.assertEqual({a: c.action for a, c in self.by_address.items()}, expected)
        self.assertEqual(self.analysis.skipped_entries, 0)

    def test_moved_and_replace_cause(self):
        self.assertTrue(self.by_address["terraform_data.after_move"].moved)
        self.assertEqual(self.analysis.moved_count(), 1)
        self.assertEqual(self.by_address["terraform_data.replaced"].replace_attributes, ("triggers_replace",))

    def test_findings_and_rendering(self):
        ids = {a: [f.rule_id for f in c.findings] for a, c in self.by_address.items() if c.findings}
        self.assertEqual(ids, {"terraform_data.deleted": ["GEN-001"], "terraform_data.replaced": ["GEN-002"]})
        text = render_markdown(self.analysis)
        self.assertIn("`triggers_replace`", text)
        self.assertNotIn("terraform_data", render_ai_json(self.analysis))


if __name__ == "__main__":
    unittest.main()
