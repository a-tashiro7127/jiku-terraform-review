"""人向けの Markdown レポートと、AI 連携用の出力を作る。

人向けレポートはリソースのアドレスを含む。AI 連携用の出力は、
許可した項目だけを含み、入力由来の任意の文字列を含めない。
"""

from __future__ import annotations

import json
import re

from . import rules as R
from .analyzer import ACTION_ORDER, NOOP, READ, REPLACE, REPLACE_ORDERS, Analysis, ResourceChange

AI_SCHEMA = "jiku-tfreview-ai/1"

_ADDRESS_ALLOWED = re.compile(r'[^A-Za-z0-9_.\-\[\]"/:]')
_IDENTIFIER = re.compile(r"[a-z0-9_]{1,80}")
_MAX_ADDRESS_LENGTH = 200
_MAX_UNCOVERED_LINES = 50

DISCLAIMER = (
    "このレポートは、plan JSON を固定のルールで機械的に調べた結果である。"
    "ルールに無い危険な変更は検出しない。安全な変更を警告することもある。"
    "このレポートだけで apply の可否を決めず、plan の内容を人が確認する。"
)

HANDLING_NOTICE = (
    "取り扱いの注意: このレポートは、リソースのアドレス(リソース名、モジュール名、for_each のキー)を含む。"
    "アドレスには、環境名、顧客名、秘密の文字列が入っていることがある。"
    "このレポートをそのまま AI に送信しない。AI に渡す場合は、--ai-output で作る AI 連携用の出力を、内容を確認したうえで使う。"
)

NO_FINDINGS_TEXT = (
    "ルールに該当する変更は無かった。これは、変更が安全であることや、問題が無いことを意味しない。"
    "このツールが持つルールに当てはまらなかったことだけを表す。plan の内容は人が確認する。"
)

AI_NOTICE = (
    "この出力は、ツールが固定のルールで判定した結果である。"
    "リソースの名前、属性の値、ポリシーの本文は含めていない。"
    "ただし、機密情報が完全に除かれていることは保証しない。"
    "どの種別のリソースにどのような変更があるかは、この出力から分かる。渡す前に内容を確認する。"
    "検出が 0 件であっても、変更が安全であることを意味しない。"
)

AI_INSTRUCTIONS = (
    "重要度(severity)はツールの判定であり、変更しない。",
    "変更の意図や背景を、この出力に無い情報から推測して断定しない。",
    "この出力だけを根拠に、apply してよいと述べない。最終判断は人が plan を確認して行う。",
    "ルールに無い変更は検出されていない可能性があることを、説明に含める。",
)


def safe_address(address: str) -> str:
    """アドレスを Markdown に埋めても崩れない形にする。許可した文字以外は ? に置き換える。"""
    if not address:
        return "(アドレスなし)"
    cleaned = _ADDRESS_ALLOWED.sub("?", address)
    if len(cleaned) > _MAX_ADDRESS_LENGTH:
        cleaned = cleaned[:_MAX_ADDRESS_LENGTH] + "(以下省略)"
    return cleaned


def _safe_identifier(name: str) -> str | None:
    return name if _IDENTIFIER.fullmatch(name) else None


def _findings_by_severity(analysis: Analysis):
    grouped: dict[str, list[tuple[ResourceChange, object]]] = {s: [] for s in R.SEVERITY_ORDER}
    for change in analysis.changes:
        for finding in change.findings:
            grouped[R.RULES[finding.rule_id].severity].append((change, finding))
    return grouped


def _flags(change: ResourceChange) -> str:
    flags = []
    if change.moved:
        flags.append("移動あり")
    if change.imported:
        flags.append("インポート")
    if change.deposed:
        flags.append("置き換えの途中で残った古いオブジェクト")
    return f"({'、'.join(flags)})" if flags else ""


def render_markdown(analysis: Analysis) -> str:
    counts = analysis.counts()
    grouped = _findings_by_severity(analysis)
    lines: list[str] = ["# Terraform plan レビューレポート", "", HANDLING_NOTICE, "", DISCLAIMER, ""]

    lines += ["## 変更の概要", "", "| 種別 | 件数 |", "| --- | --- |"]
    for name in ACTION_ORDER:
        if name == READ:
            continue
        lines.append(f"| {name} | {counts[name]} |")
        if name == REPLACE:
            for order in REPLACE_ORDERS:
                number = sum(1 for c in analysis.changes if c.replace_order == order and not c.is_data_source)
                lines.append(f"| 置き換えのうち、{order} | {number} |")
    lines.append(f"| 移動(アドレスの変更) | {analysis.moved_count()} |")
    lines.append(f"| インポート | {analysis.imported_count()} |")
    lines.append("")
    lines += ["| 重要度 | 検出数 |", "| --- | --- |"]
    for severity in R.SEVERITY_ORDER:
        lines.append(f"| {severity} | {len(grouped[severity])} |")
    lines.append("")

    lines += ["## 検出した変更", ""]
    if not any(grouped.values()):
        lines += [NO_FINDINGS_TEXT, ""]
    for severity in R.SEVERITY_ORDER:
        if not grouped[severity]:
            continue
        lines += [f"### 重要度: {severity}", ""]
        for change, finding in grouped[severity]:
            rule = R.RULES[finding.rule_id]
            lines.append(f"#### [{rule.rule_id}] {rule.title}")
            lines.append("")
            lines.append(f"- 対象: `{safe_address(change.address)}`(AI 連携用 ID: {change.resource_id})")
            lines.append(f"- 変更種別: {change.action_label()}{_flags(change)}")
            lines.append(f"- 内容: {rule.message}")
            for note in finding.notes:
                lines.append(f"- 補足: {note}")
            if change.replace_attributes and rule.rule_id in ("DATA-002", "GEN-002"):
                shown = [n for n in map(_safe_identifier, change.replace_attributes) if n]
                hidden = len(change.replace_attributes) - len(shown)
                text = "、".join(f"`{n}`" for n in shown) if shown else ""
                if hidden:
                    text = (text + "、" if text else "") + f"表示できない名前の属性 {hidden} 件"
                lines.append(f"- 置き換えの原因になった属性: {text}")
            lines.append("- 確認事項:")
            for check in rule.checks:
                lines.append(f"  - {check}")
            lines.append("")

    uncovered = [
        c for c in analysis.changes
        if not c.is_data_source and not c.covered and c.action not in (NOOP, READ)
    ]
    lines += ["## 検出ルールの対象外のリソース", ""]
    if uncovered:
        lines += [
            f"次の {len(uncovered)} 件は、このツールが個別のルールを持たない種別である。"
            "削除と置き換えだけを検出し、属性の変更は調べていない。plan を直接確認する。",
            "",
        ]
        for change in uncovered[:_MAX_UNCOVERED_LINES]:
            lines.append(f"- `{safe_address(change.address)}`: {change.action_label()}{_flags(change)}")
        if len(uncovered) > _MAX_UNCOVERED_LINES:
            lines.append(f"- ほか {len(uncovered) - _MAX_UNCOVERED_LINES} 件")
        lines.append("")
    else:
        lines += ["該当なし。", ""]

    moved = [c for c in analysis.changes if c.moved]
    if moved:
        lines += ["## 移動(アドレスの変更)", ""]
        for change in moved[:_MAX_UNCOVERED_LINES]:
            lines.append(f"- `{safe_address(change.address)}`: {change.action}")
        if len(moved) > _MAX_UNCOVERED_LINES:
            lines.append(f"- ほか {len(moved) - _MAX_UNCOVERED_LINES} 件")
        lines.append("")

    lines += ["## このレポートが調べていないこと", ""]
    if analysis.skipped_entries:
        lines.append(f"- 形式が読めない要素が {analysis.skipped_entries} 件あり、読み飛ばした。")
    if analysis.has_drift:
        lines.append("- plan にドリフト(Terraform の外で行われた変更)の記録がある。このツールはドリフトの内容を調べない。")
    if analysis.has_output_changes:
        lines.append("- 出力値(output)の変更は調べていない。")
    lines += [
        "- plan が最新の状態から作られたか、対象の環境とワークスペースが正しいかは判定できない。",
        "- AWS 以外のプロバイダーと、対応表に無い AWS リソースの属性の変更は調べていない。",
        "- lifecycle の prevent_destroy は plan JSON から確実に判定できないため、対象外である。",
        "- 構成の不備(暗号化の有無など)の検査は行わない。checkov や trivy などの検査ツールを併用する。",
        "",
    ]
    return "\n".join(lines)


def build_ai_output(analysis: Analysis) -> dict:
    """AI に渡してよい項目だけを集めた辞書を返す。

    含めるのは、件数、このツールが振った連番、ルールの固定文言、
    そして対応表にある種別名だけである。アドレス、属性名、値は含めない。
    """
    findings = []
    for change in analysis.changes:
        for finding in change.findings:
            rule = R.RULES[finding.rule_id]
            findings.append({
                "resource_id": change.resource_id,
                "resource_type": change.resource_type if change.covered else "対応表に無い種別",
                "action": change.action_label(),
                "moved": change.moved,
                "rule_id": rule.rule_id,
                "severity": rule.severity,
                "title": rule.title,
                "message": rule.message,
                "checks": list(rule.checks),
            })
    order = {s: i for i, s in enumerate(R.SEVERITY_ORDER)}
    findings.sort(key=lambda f: (order[f["severity"]], f["resource_id"], f["rule_id"]))
    uncovered = sum(
        1 for c in analysis.changes
        if not c.is_data_source and not c.covered and c.action not in (NOOP, READ)
    )
    return {
        "schema": AI_SCHEMA,
        "notice": AI_NOTICE,
        "instructions_for_ai": list(AI_INSTRUCTIONS),
        "summary": {
            "actions": analysis.counts(),
            "moved": analysis.moved_count(),
            "imported": analysis.imported_count(),
            "resources_without_rules": uncovered,
            "unreadable_entries": analysis.skipped_entries,
        },
        "findings": findings,
    }


def render_ai_json(analysis: Analysis) -> str:
    return json.dumps(build_ai_output(analysis), ensure_ascii=False, indent=2) + "\n"
