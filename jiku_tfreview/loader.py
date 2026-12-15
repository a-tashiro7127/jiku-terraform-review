"""plan JSON の読み込みと形式の確認。

例外メッセージには入力の内容を含めない。JSON の構文エラーの位置や
前後の文字列も出さない。
"""

from __future__ import annotations

import json
from typing import Any

SUPPORTED_MAJOR_VERSION = "1"
MAX_INPUT_BYTES = 200 * 1024 * 1024


class PlanError(Exception):
    """入力を処理できないときの例外。メッセージは固定の文言だけを持つ。"""


def load_plan(path: str) -> dict[str, Any]:
    try:
        with open(path, "rb") as handle:
            raw = handle.read(MAX_INPUT_BYTES + 1)
    except OSError:
        raise PlanError("入力ファイルを開けない。パスと読み取り権限を確認する。") from None
    if len(raw) > MAX_INPUT_BYTES:
        raise PlanError("入力ファイルが大きすぎる(上限 200 MB)。")
    return parse_plan(raw)


def parse_plan(raw: bytes | str) -> dict[str, Any]:
    try:
        plan = json.loads(raw)
    except (ValueError, RecursionError):
        # ValueError は JSONDecodeError と UnicodeDecodeError を含む。
        raise PlanError(
            "入力が JSON として読めない。terraform show -json の出力を指定する。"
        ) from None
    if not isinstance(plan, dict):
        raise PlanError("入力が plan JSON の形式ではない(最上位がオブジェクトではない)。")
    version = plan.get("format_version")
    if not isinstance(version, str) or version.split(".")[0] != SUPPORTED_MAJOR_VERSION:
        raise PlanError(
            "未対応の形式バージョン。format_version が 1.x の plan JSON だけに対応している。"
        )
    changes = plan.get("resource_changes", [])
    if not isinstance(changes, list):
        raise PlanError("入力が plan JSON の形式ではない(resource_changes が配列ではない)。")
    return plan
