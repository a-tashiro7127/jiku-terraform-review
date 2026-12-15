"""テスト用の架空の plan JSON を組み立てる。実在の環境のデータは使わない。"""

from __future__ import annotations

import json

from jiku_tfreview.analyzer import analyze
from jiku_tfreview.loader import parse_plan


def change(resource_type, actions, before=None, after=None, unknown=None, name="x", **extra):
    entry = {
        "address": f"{resource_type}.{name}",
        "mode": "managed",
        "type": resource_type,
        "name": name,
        "change": {
            "actions": actions,
            "before": before,
            "after": after,
            "after_unknown": unknown or {},
        },
    }
    entry.update(extra)
    return entry


def plan(*changes, **top):
    data = {"format_version": "1.2", "resource_changes": list(changes)}
    data.update(top)
    return data


def run(*changes, **top):
    return analyze(parse_plan(json.dumps(plan(*changes, **top))))


def rule_ids(analysis):
    return sorted(f.rule_id for c in analysis.changes for f in c.findings)


def policy(*statements):
    return json.dumps({"Version": "2012-10-17", "Statement": list(statements)})


def allow(action, resource="arn:aws:s3:::example/*", **extra):
    statement = {"Effect": "Allow", "Action": action, "Resource": resource}
    statement.update(extra)
    return statement
