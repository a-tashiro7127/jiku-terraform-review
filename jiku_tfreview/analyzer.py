"""plan JSON の変更を分類し、ルールに当てはめる。

ここでの判定はすべて決定論的で、同じ入力からは同じ結果が出る。
結果に入力由来の値(属性の値、ポリシーの本文など)は持たせない。
持たせるのは、リソースのアドレス、種別、置き換えの原因になった属性名だけで、
これらは人向けレポートでのみ、無害化してから使う。
"""

from __future__ import annotations

import ipaddress
import json
from dataclasses import dataclass, field
from typing import Any

from . import rules as R

# 変更種別。表示名は固定。
CREATE = "作成"
UPDATE = "変更"
DELETE = "削除"
REPLACE = "置き換え"
NOOP = "変更なし"
READ = "読み取り"
FORGET = "管理対象から外す"
UNKNOWN_ACTION = "分類不能"

ACTION_ORDER = (CREATE, UPDATE, REPLACE, DELETE, FORGET, READ, NOOP, UNKNOWN_ACTION)

_ACTION_TABLE = {
    ("create",): CREATE,
    ("update",): UPDATE,
    ("delete",): DELETE,
    ("delete", "create"): REPLACE,
    ("create", "delete"): REPLACE,
    ("no-op",): NOOP,
    ("read",): READ,
    ("forget",): FORGET,
    ("create", "forget"): REPLACE,
}

# 置き換えの順序。表示名は固定。
DESTROY_THEN_CREATE = "削除してから作成"
CREATE_THEN_DESTROY = "作成してから削除"
CREATE_THEN_FORGET = "作成し、古いリソースは管理対象から外す"
REPLACE_ORDERS = (DESTROY_THEN_CREATE, CREATE_THEN_DESTROY, CREATE_THEN_FORGET)
_REPLACE_ORDER_TABLE = {
    ("delete", "create"): DESTROY_THEN_CREATE,
    ("create", "delete"): CREATE_THEN_DESTROY,
    ("create", "forget"): CREATE_THEN_FORGET,
}


@dataclass
class Finding:
    rule_id: str
    # 人向けレポートだけで使う補足。固定の語か、検証済みの整数だけを入れる。
    notes: tuple[str, ...] = ()


@dataclass
class ResourceChange:
    resource_id: str          # このツールが振る連番(R001 など)。入力に由来しない。
    address: str              # 入力由来。人向けレポートでのみ無害化して使う。
    resource_type: str        # 入力由来。既知の種別のときだけ AI 連携用出力に出す。
    action: str
    moved: bool = False
    imported: bool = False
    is_data_source: bool = False
    covered: bool = False     # ルールを持つ種別かどうか
    replace_order: str = ""   # 置き換えのときの順序。固定の語だけが入る。
    deposed: bool = False     # 置き換えの途中で残った古いオブジェクトの削除
    replace_attributes: tuple[str, ...] = ()
    findings: list[Finding] = field(default_factory=list)

    def action_label(self) -> str:
        """変更種別の表示名。置き換えのときは順序を添える。"""
        return f"{self.action}({self.replace_order})" if self.replace_order else self.action


@dataclass
class Analysis:
    changes: list[ResourceChange]
    skipped_entries: int = 0   # 形が不正で読み飛ばした要素の数
    has_drift: bool = False
    has_output_changes: bool = False

    def counts(self) -> dict[str, int]:
        result = {name: 0 for name in ACTION_ORDER}
        for change in self.changes:
            if not change.is_data_source:
                result[change.action] += 1
        return result

    def moved_count(self) -> int:
        return sum(1 for c in self.changes if c.moved)

    def imported_count(self) -> int:
        return sum(1 for c in self.changes if c.imported)


# ---------------------------------------------------------------------------
# 値の取り出し
# ---------------------------------------------------------------------------

def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _contains_unknown(marker: Any) -> bool:
    """after_unknown の該当部分に、未確定(True)が含まれるかを返す。"""
    if marker is True:
        return True
    if isinstance(marker, dict):
        return any(_contains_unknown(v) for v in marker.values())
    if isinstance(marker, list):
        return any(_contains_unknown(v) for v in marker)
    return False


def _classify_action(actions: Any) -> str:
    if not isinstance(actions, list) or not all(isinstance(a, str) for a in actions):
        return UNKNOWN_ACTION
    return _ACTION_TABLE.get(tuple(actions), UNKNOWN_ACTION)


def _replace_attributes(change: dict[str, Any]) -> tuple[str, ...]:
    """置き換えの原因になった属性の、最上位の名前を返す。"""
    names: list[str] = []
    paths = change.get("replace_paths")
    if isinstance(paths, list):
        for path in paths:
            if isinstance(path, list) and path and isinstance(path[0], str):
                if path[0] not in names:
                    names.append(path[0])
    return tuple(names)


# ---------------------------------------------------------------------------
# IAM ポリシー文書
# ---------------------------------------------------------------------------

class _PolicyUnreadable(Exception):
    pass


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _parse_policy(value: Any) -> list[dict[str, Any]]:
    """ポリシー文書から Statement の一覧を取り出す。値が無ければ空を返す。"""
    if value is None or value == "":
        return []
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (ValueError, RecursionError):
            raise _PolicyUnreadable from None
    if not isinstance(value, dict):
        raise _PolicyUnreadable
    statements = _as_list(value.get("Statement"))
    for statement in statements:
        if not isinstance(statement, dict) or statement.get("Effect") not in ("Allow", "Deny"):
            raise _PolicyUnreadable
        for key in ("Action", "NotAction"):
            if not all(isinstance(a, str) for a in _as_list(statement.get(key))):
                raise _PolicyUnreadable
    return statements


@dataclass(frozen=True)
class _PolicyFacts:
    allow_all: bool                  # Action が * 、または NotAction による許可
    service_wildcards: frozenset[str]
    allowed_actions: frozenset[str]
    allow_resource_star: bool
    deny_count: int
    allow_principal_star: bool


def _is_star_principal(principal: Any) -> bool:
    if principal == "*":
        return True
    if isinstance(principal, dict):
        return any("*" in _as_list(v) for v in principal.values())
    return False


def _policy_facts(statements: list[dict[str, Any]]) -> _PolicyFacts:
    allow_all = False
    actions: set[str] = set()
    resource_star = False
    deny_count = 0
    principal_star = False
    for statement in statements:
        effect = statement.get("Effect")
        if effect == "Deny":
            deny_count += 1
            continue
        if effect != "Allow":
            continue
        if "NotAction" in statement:
            allow_all = True
        for action in _as_list(statement.get("Action")):
            if isinstance(action, str):
                actions.add(action.lower())
        if "*" in _as_list(statement.get("Resource")) or "NotResource" in statement:
            resource_star = True
        if _is_star_principal(statement.get("Principal")) or "NotPrincipal" in statement:
            principal_star = True
    if "*" in actions:
        allow_all = True
    wildcards = frozenset(a for a in actions if a.endswith(":*"))
    return _PolicyFacts(
        allow_all=allow_all,
        service_wildcards=wildcards,
        allowed_actions=frozenset(actions),
        allow_resource_star=resource_star,
        deny_count=deny_count,
        allow_principal_star=principal_star,
    )


def _policy_pair(before: dict, after: dict, unknown: dict, attribute: str):
    """(変更前の事実, 変更後の事実) を返す。未確定なら 'unknown'、読めなければ 'unreadable'。"""
    if _contains_unknown(unknown.get(attribute)):
        return "unknown"
    try:
        return (
            _policy_facts(_parse_policy(before.get(attribute))),
            _policy_facts(_parse_policy(after.get(attribute))),
        )
    except _PolicyUnreadable:
        return "unreadable"


def _check_iam_policy_document(before: dict, after: dict, unknown: dict) -> list[Finding]:
    pair = _policy_pair(before, after, unknown, "policy")
    if pair == "unknown":
        return [Finding("IAM-900")]
    if pair == "unreadable":
        return [Finding("IAM-901")]
    old, new = pair
    findings: list[Finding] = []
    added_actions = new.allowed_actions - old.allowed_actions
    if new.allow_all and not old.allow_all:
        findings.append(Finding("IAM-001"))
    elif new.service_wildcards - old.service_wildcards:
        findings.append(Finding("IAM-002"))
    elif added_actions:
        findings.append(Finding("IAM-003"))
    if new.allow_resource_star and not old.allow_resource_star:
        findings.append(Finding("IAM-004"))
    if new.deny_count < old.deny_count:
        findings.append(Finding("IAM-005"))
    return findings


def _check_iam_attachment(before: dict, after: dict, unknown: dict) -> list[Finding]:
    if _contains_unknown(unknown.get("policy_arn")):
        return [Finding("IAM-900")]
    arn = after.get("policy_arn")
    if not isinstance(arn, str):
        return [Finding("IAM-900")]
    if arn == before.get("policy_arn"):
        return []
    name = arn.rsplit("/", 1)[-1]
    if arn.startswith("arn:aws") and ":iam::aws:policy/" in arn and name in R.ADMIN_MANAGED_POLICY_NAMES:
        return [Finding("IAM-010")]
    return [Finding("IAM-011")]


def _check_iam_role(action: str, before: dict, after: dict, unknown: dict) -> list[Finding]:
    pair = _policy_pair(before, after, unknown, "assume_role_policy")
    if pair == "unknown":
        return [Finding("IAM-900")]
    if pair == "unreadable":
        return [Finding("IAM-901")]
    old, new = pair
    if new.allow_principal_star and not old.allow_principal_star:
        return [Finding("IAM-021")]
    if action in (UPDATE, REPLACE) and before and before.get("assume_role_policy") != after.get("assume_role_policy"):
        return [Finding("IAM-020")]
    return []


# ---------------------------------------------------------------------------
# セキュリティグループ
# ---------------------------------------------------------------------------

def _port(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return None
    return None


def _port_is_sensitive(protocol: Any, from_port: Any, to_port: Any) -> bool:
    """全プロトコル、全ポート、または管理用とデータベースのポートを含む範囲かどうか。"""
    if protocol in ("-1", "all", -1):
        return True
    low, high = _port(from_port), _port(to_port)
    if low is None or high is None:
        return True  # ポートが読めないときは厳しい側に倒す
    if low > high:
        low, high = high, low
    if low == 0 and high >= 65535:
        return True
    return any(low <= p <= high for p in R.SENSITIVE_PORTS)


class _IngressUnreadable(Exception):
    pass


def _open_ingress(resource_type: str, values: dict) -> set[tuple]:
    """全公開の受信ルールを (アドレス系統, 管理用ポート等を含むか, ルールの識別) の集合で返す。

    送信元として読めない値があれば _IngressUnreadable を送出する。
    """
    found: set[tuple] = set()

    def add(cidrs: Any, family: str, protocol: Any, from_port: Any, to_port: Any) -> None:
        for cidr in _as_list(cidrs):
            if not isinstance(cidr, str):
                raise _IngressUnreadable
            try:
                network = ipaddress.ip_network(cidr.strip(), strict=False)
            except ValueError:
                raise _IngressUnreadable from None
            if network.prefixlen == 0:
                identity = (repr(protocol), repr(from_port), repr(to_port))
                found.add((family, _port_is_sensitive(protocol, from_port, to_port), identity))

    if resource_type == "aws_security_group":
        for rule in _as_list(values.get("ingress")):
            if not isinstance(rule, dict):
                raise _IngressUnreadable
            add(rule.get("cidr_blocks"), "IPv4", rule.get("protocol"), rule.get("from_port"), rule.get("to_port"))
            add(rule.get("ipv6_cidr_blocks"), "IPv6", rule.get("protocol"), rule.get("from_port"), rule.get("to_port"))
    elif resource_type == "aws_security_group_rule":
        if values.get("type") == "ingress":
            add(values.get("cidr_blocks"), "IPv4", values.get("protocol"), values.get("from_port"), values.get("to_port"))
            add(values.get("ipv6_cidr_blocks"), "IPv6", values.get("protocol"), values.get("from_port"), values.get("to_port"))
    elif resource_type == "aws_vpc_security_group_ingress_rule":
        add(values.get("cidr_ipv4"), "IPv4", values.get("ip_protocol"), values.get("from_port"), values.get("to_port"))
        add(values.get("cidr_ipv6"), "IPv6", values.get("ip_protocol"), values.get("from_port"), values.get("to_port"))
    return found


_SG_UNKNOWN_KEYS = {
    "aws_security_group": ("ingress",),
    "aws_security_group_rule": ("type", "cidr_blocks", "ipv6_cidr_blocks", "protocol", "from_port", "to_port"),
    "aws_vpc_security_group_ingress_rule": ("cidr_ipv4", "cidr_ipv6", "ip_protocol", "from_port", "to_port"),
}


def _check_security_group(resource_type: str, before: dict, after: dict, unknown: dict) -> list[Finding]:
    findings: list[Finding] = []
    if resource_type == "aws_security_group" and unknown.get("ingress") is True:
        findings.append(Finding("SG-901"))
    elif any(_contains_unknown(unknown.get(k)) for k in _SG_UNKNOWN_KEYS[resource_type]):
        findings.append(Finding("SG-900"))
    try:
        after_open = _open_ingress(resource_type, after)
    except _IngressUnreadable:
        if not findings:
            findings.append(Finding("SG-900"))
        return findings
    try:
        before_open = _open_ingress(resource_type, before)
    except _IngressUnreadable:
        before_open = set()  # 変更前が読めないときは、変更後の全公開をすべて新規として扱う
    added = after_open - before_open
    if not added:
        return findings
    families = tuple(sorted({item[0] for item in added}))
    rule_id = "SG-001" if any(item[1] for item in added) else "SG-002"
    findings.append(Finding(rule_id, notes=tuple(f"{f} の全公開" for f in families)))
    return findings


# ---------------------------------------------------------------------------
# S3 と削除保護
# ---------------------------------------------------------------------------

def _check_public_access_block(action: str, before: dict, after: dict, unknown: dict) -> list[Finding]:
    if action == DELETE:
        return [Finding("S3-001")]
    if any(_contains_unknown(unknown.get(flag)) for flag in R.S3_PUBLIC_ACCESS_BLOCK_FLAGS):
        return [Finding("S3-900")]
    if action == CREATE:
        if any(after.get(flag) is not True for flag in R.S3_PUBLIC_ACCESS_BLOCK_FLAGS):
            return [Finding("S3-002")]
        return []
    if any(before.get(flag) is True and after.get(flag) is not True for flag in R.S3_PUBLIC_ACCESS_BLOCK_FLAGS):
        return [Finding("S3-001")]
    return []


def _check_bucket_policy(before: dict, after: dict, unknown: dict) -> list[Finding]:
    pair = _policy_pair(before, after, unknown, "policy")
    if pair in ("unknown", "unreadable"):
        return [Finding("S3-900")]
    old, new = pair
    if new.allow_principal_star and not old.allow_principal_star:
        return [Finding("S3-003")]
    return []


def _check_acl(resource_type: str, before: dict, after: dict, unknown: dict) -> list[Finding]:
    if _contains_unknown(unknown.get("acl")):
        # aws_s3_bucket の acl は、設定していなくても作成時に未確定になる。別のルールで表示する。
        return [Finding("S3-901" if resource_type == "aws_s3_bucket" else "S3-900")]
    acl = after.get("acl")
    if acl is None:
        return []
    if not isinstance(acl, str):
        return [Finding("S3-900")]
    if acl in R.PUBLIC_ACLS and acl != before.get("acl"):
        return [Finding("S3-004")]
    return []


def _check_protection(resource_type: str, before: dict, after: dict, unknown: dict) -> list[Finding]:
    findings: list[Finding] = []
    attribute = R.DELETION_PROTECTION_ATTRIBUTES.get(resource_type)
    undetermined = False
    if attribute:
        if before.get(attribute) is True and _contains_unknown(unknown.get(attribute)):
            undetermined = True
        elif before.get(attribute) is True and after.get(attribute) is not True:
            findings.append(Finding("PROT-001"))
    if resource_type in R.SKIP_FINAL_SNAPSHOT_TYPES:
        if _contains_unknown(unknown.get("skip_final_snapshot")):
            undetermined = True
        elif before.get("skip_final_snapshot") is False and after.get("skip_final_snapshot") is True:
            findings.append(Finding("PROT-002"))
    if resource_type == "aws_s3_bucket":
        if _contains_unknown(unknown.get("force_destroy")):
            undetermined = True
        elif before.get("force_destroy") is not True and after.get("force_destroy") is True:
            findings.append(Finding("PROT-003"))
    if undetermined:
        findings.append(Finding("PROT-900"))
    return findings


# ---------------------------------------------------------------------------
# 本体
# ---------------------------------------------------------------------------

def _has_expected_shape(action: str, change: dict[str, Any]) -> bool:
    """変更前と変更後の内容が、変更種別から想定される形かどうか。"""
    before, after = change.get("before"), change.get("after")
    needs_before = action in (UPDATE, DELETE, REPLACE, FORGET)
    needs_after = action in (CREATE, UPDATE, REPLACE)
    if needs_before and not isinstance(before, dict):
        return False
    if needs_after and not isinstance(after, dict):
        return False
    unknown = change.get("after_unknown")
    return unknown is None or isinstance(unknown, dict)


def _evaluate(resource_type: str, action: str, replace_order: str, change: dict[str, Any]) -> list[Finding]:
    before = _as_dict(change.get("before"))
    after = _as_dict(change.get("after"))
    unknown = _as_dict(change.get("after_unknown"))
    is_data = resource_type in R.DATA_RESOURCE_TYPES
    findings: list[Finding] = []

    if action == UNKNOWN_ACTION:
        return [Finding("GEN-003")]
    if action == DELETE:
        findings.append(Finding("DATA-001" if is_data else "GEN-001"))
    elif action == REPLACE and replace_order == CREATE_THEN_FORGET:
        # 古いリソースは削除されず、管理対象から外れるだけである。
        if is_data:
            findings.append(Finding("DATA-003"))
    elif action == REPLACE:
        findings.append(Finding("DATA-002" if is_data else "GEN-002"))
    elif action == FORGET and is_data:
        findings.append(Finding("DATA-003"))

    if action not in (NOOP, READ) and not _has_expected_shape(action, change):
        findings.append(Finding("GEN-004"))
        return findings

    if resource_type in R.S3_PUBLIC_ACCESS_BLOCK_TYPES and action in (CREATE, UPDATE, REPLACE, DELETE):
        findings.extend(_check_public_access_block(action, before, after, unknown))

    # 以降は、変更後の状態が存在する変更だけを見る。
    if action not in (CREATE, UPDATE, REPLACE):
        return findings

    if resource_type in R.IAM_POLICY_DOCUMENT_TYPES:
        findings.extend(_check_iam_policy_document(before, after, unknown))
    elif resource_type in R.IAM_ATTACHMENT_TYPES:
        findings.extend(_check_iam_attachment(before, after, unknown))
    elif resource_type == "aws_iam_role":
        findings.extend(_check_iam_role(action, before, after, unknown))
    elif resource_type in R.SECURITY_GROUP_TYPES:
        findings.extend(_check_security_group(resource_type, before, after, unknown))
    elif resource_type == "aws_s3_bucket_policy":
        findings.extend(_check_bucket_policy(before, after, unknown))

    if resource_type in R.S3_ACL_TYPES:
        findings.extend(_check_acl(resource_type, before, after, unknown))
    if action == UPDATE:
        findings.extend(_check_protection(resource_type, before, after, unknown))
    return findings


def analyze(plan: dict[str, Any]) -> Analysis:
    changes: list[ResourceChange] = []
    skipped = 0
    for entry in plan.get("resource_changes", []):
        if not isinstance(entry, dict) or not isinstance(entry.get("change"), dict):
            skipped += 1
            continue
        change = entry["change"]
        resource_type = entry.get("type") if isinstance(entry.get("type"), str) else ""
        address = entry.get("address") if isinstance(entry.get("address"), str) else ""
        action = _classify_action(change.get("actions"))
        replace_order = ""
        if action == REPLACE:
            replace_order = _REPLACE_ORDER_TABLE[tuple(change["actions"])]
        is_data_source = entry.get("mode") == "data"
        item = ResourceChange(
            resource_id=f"R{len(changes) + 1:03d}",
            address=address,
            resource_type=resource_type,
            action=action,
            moved=isinstance(entry.get("previous_address"), str),
            imported="importing" in change,
            is_data_source=is_data_source,
            covered=resource_type in R.KNOWN_RESOURCE_TYPES,
            replace_order=replace_order,
            deposed=isinstance(entry.get("deposed"), str),
            replace_attributes=_replace_attributes(change) if action == REPLACE else (),
        )
        if not is_data_source:
            item.findings = _evaluate(resource_type, action, replace_order, change)
        changes.append(item)
    return Analysis(
        changes=changes,
        skipped_entries=skipped,
        has_drift=bool(plan.get("resource_drift")),
        has_output_changes=bool(plan.get("output_changes")),
    )
