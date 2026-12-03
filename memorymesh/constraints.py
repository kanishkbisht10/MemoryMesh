"""Phase 3: Cross-entity compatibility constraints and automated alert evaluation."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import yaml
from packaging.version import InvalidVersion, Version

from memorymesh.schema import DecisionRecord, MemoryNode, MemoryStore, ReviewItem, new_id

SUPPORTED_COMPARATORS = {"version", "number", "equals", "in_set"}
SUPPORTED_OPS = {">=", "<=", "==", "!=", ">", "<", "in"}


@dataclass
class ConstraintRule:
    id: str
    left_subject: str
    left_attribute: str
    op: str
    right_subject: str
    right_attribute: str
    comparator: str
    severity: str = "medium"
    message: str = ""
    context: Optional[str] = None
    enabled: bool = True
    created_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "left": {"subject": self.left_subject, "attribute": self.left_attribute},
            "op": self.op,
            "right": {"subject": self.right_subject, "attribute": self.right_attribute},
            "comparator": self.comparator,
            "severity": self.severity,
            "message": self.message,
            "context": self.context,
            "enabled": self.enabled,
            "created_at": self.created_at,
        }


@dataclass
class ConstraintAlert:
    id: str
    constraint_id: str
    status: str  # open | resolved
    left_node_id: Optional[str]
    right_node_id: Optional[str]
    left_value: Optional[str]
    right_value: Optional[str]
    message: str
    created_at: str
    resolved_at: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _extract_version(raw: str) -> Version:
    m = re.search(r"(\d+(?:\.\d+)+)", raw.strip())
    if not m:
        raise InvalidVersion(f"No version token found in '{raw}'")
    return Version(m.group(1))


def _extract_number(raw: str) -> float:
    m = re.search(r"(-?\d+(?:\.\d+)?)", raw.strip())
    if not m:
        raise ValueError(f"No numeric token found in '{raw}'")
    return float(m.group(1))


def _apply_op(left_val: Any, op: str, right_val: Any) -> bool:
    if op == ">=":
        return left_val >= right_val
    if op == "<=":
        return left_val <= right_val
    if op == "==":
        return left_val == right_val
    if op == "!=":
        return left_val != right_val
    if op == ">":
        return left_val > right_val
    if op == "<":
        return left_val < right_val
    if op == "in":
        return left_val in right_val
    raise ValueError(f"Unsupported operator: {op}")


def evaluate_values(
    left_raw: str,
    op: str,
    right_raw: str,
    comparator: str,
) -> tuple[str, str]:
    """Return ('pass' | 'violated' | 'unknown', explanation)."""
    if comparator not in SUPPORTED_COMPARATORS:
        return "unknown", f"Unsupported comparator '{comparator}'"
    if op not in SUPPORTED_OPS:
        return "unknown", f"Unsupported operator '{op}'"

    try:
        if comparator == "version":
            lv = _extract_version(left_raw)
            rv = _extract_version(right_raw)
            ok = _apply_op(lv, op, rv)
            return ("pass" if ok else "violated"), f"version({lv}) {op} version({rv})"
        if comparator == "number":
            lv = _extract_number(left_raw)
            rv = _extract_number(right_raw)
            ok = _apply_op(lv, op, rv)
            return ("pass" if ok else "violated"), f"{lv} {op} {rv}"
        if comparator == "equals":
            lv = left_raw.strip().lower()
            rv = right_raw.strip().lower()
            ok = _apply_op(lv, op, rv)
            return ("pass" if ok else "violated"), f"'{lv}' {op} '{rv}'"
        if comparator == "in_set":
            lv = left_raw.strip().lower()
            items = [p.strip().lower() for p in re.split(r"[,;]", right_raw) if p.strip()]
            ok = _apply_op(lv, "in" if op == "in" else op, items if op == "in" else right_raw.strip().lower())
            return ("pass" if ok else "violated"), f"'{lv}' {op} {items}"
    except (InvalidVersion, ValueError, TypeError) as exc:
        return "unknown", f"Cannot parse values ({exc})"
    return "unknown", "Unhandled comparator"


class ConstraintEngine:
    """Stores and evaluates cross-entity compatibility constraints after memory updates."""

    def __init__(self, store: MemoryStore):
        self.store = store

    def add_constraint(self, rule: ConstraintRule | dict[str, Any]) -> ConstraintRule:
        if isinstance(rule, dict):
            left = rule.get("left", {})
            right = rule.get("right", {})
            rule = ConstraintRule(
                id=rule["id"],
                left_subject=left.get("subject", rule.get("left_subject", "")),
                left_attribute=left.get("attribute", rule.get("left_attribute", "")),
                op=rule["op"],
                right_subject=right.get("subject", rule.get("right_subject", "")),
                right_attribute=right.get("attribute", rule.get("right_attribute", "")),
                comparator=rule["comparator"],
                severity=rule.get("severity", "medium"),
                message=rule.get("message", ""),
                context=rule.get("context"),
                enabled=bool(rule.get("enabled", True)),
                created_at=rule.get("created_at") or datetime.utcnow().replace(microsecond=0).isoformat(),
            )
        if rule.op not in SUPPORTED_OPS:
            raise ValueError(f"Unsupported operator: {rule.op}")
        if rule.comparator not in SUPPORTED_COMPARATORS:
            raise ValueError(f"Unsupported comparator: {rule.comparator}")
        ts = rule.created_at or datetime.utcnow().replace(microsecond=0).isoformat()
        rule.created_at = ts

        with self.store._lock:
            self.store.conn.execute(
                """
                INSERT OR REPLACE INTO constraints (
                    id, left_subject, left_attribute, op, right_subject, right_attribute,
                    comparator, severity, message, context, enabled, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rule.id,
                    rule.left_subject,
                    rule.left_attribute,
                    rule.op,
                    rule.right_subject,
                    rule.right_attribute,
                    rule.comparator,
                    rule.severity,
                    rule.message,
                    rule.context,
                    int(rule.enabled),
                    ts,
                ),
            )
            self.store.conn.commit()
        return rule

    def toggle_constraint(self, constraint_id: str, enabled: bool) -> None:
        with self.store._lock:
            self.store.conn.execute(
                "UPDATE constraints SET enabled = ? WHERE id = ?",
                (int(enabled), constraint_id),
            )
            self.store.conn.commit()

    def load_rules_from_file(self, path: Path | str) -> list[ConstraintRule]:
        p = Path(path)
        if not p.exists():
            return []
        raw_text = p.read_text(encoding="utf-8")
        data = yaml.safe_load(raw_text) if p.suffix.lower() in {".yaml", ".yml"} else json.loads(raw_text)
        if isinstance(data, dict):
            data = data.get("constraints", [data])
        return [self.add_constraint(item) for item in data]

    def list_constraints(self, enabled_only: bool = False) -> list[ConstraintRule]:
        query = "SELECT * FROM constraints"
        if enabled_only:
            query += " WHERE enabled = 1"
        query += " ORDER BY created_at ASC"
        with self.store._lock:
            rows = self.store.conn.execute(query).fetchall()
            return [
                ConstraintRule(
                    id=r["id"],
                    left_subject=r["left_subject"],
                    left_attribute=r["left_attribute"],
                    op=r["op"],
                    right_subject=r["right_subject"],
                    right_attribute=r["right_attribute"],
                    comparator=r["comparator"],
                    severity=r["severity"],
                    message=r["message"],
                    context=r["context"],
                    enabled=bool(r["enabled"]),
                    created_at=r["created_at"],
                )
                for r in rows
            ]

    def list_alerts(self, status: Optional[str] = "open") -> list[ConstraintAlert]:
        query = "SELECT * FROM constraint_alerts WHERE 1=1"
        params: list[Any] = []
        if status is not None:
            query += " AND status = ?"
            params.append(status)
        query += " ORDER BY created_at DESC"
        with self.store._lock:
            rows = self.store.conn.execute(query, params).fetchall()
            return [
                ConstraintAlert(
                    id=r["id"],
                    constraint_id=r["constraint_id"],
                    status=r["status"],
                    left_node_id=r["left_node_id"],
                    right_node_id=r["right_node_id"],
                    left_value=r["left_value"],
                    right_value=r["right_value"],
                    message=r["message"],
                    created_at=r["created_at"],
                    resolved_at=r["resolved_at"],
                )
                for r in rows
            ]

    def _find_current_node(
        self,
        subject: str,
        attribute: str,
        context: Optional[str],
    ) -> Optional[MemoryNode]:
        cands = self.store.list_memories(statuses=["current"], subject=subject, attribute=attribute)
        if not cands:
            return None
        if context:
            exact = [c for c in cands if c.context == context]
            if exact:
                return exact[-1]
        global_cands = [c for c in cands if c.context == "global"]
        return global_cands[-1] if global_cands else cands[-1]

    def evaluate_for_touched(
        self,
        subject: str,
        attribute: str,
        ts: str,
    ) -> list[dict[str, Any]]:
        """Evaluate all enabled rules touching (subject, attribute)."""
        results: list[dict[str, Any]] = []
        rules = self.list_constraints(enabled_only=True)
        for rule in rules:
            touches_left = (rule.left_subject.lower() == subject.lower() and rule.left_attribute.lower() == attribute.lower())
            touches_right = (rule.right_subject.lower() == subject.lower() and rule.right_attribute.lower() == attribute.lower())
            if not (touches_left or touches_right):
                continue

            left_node = self._find_current_node(rule.left_subject, rule.left_attribute, rule.context)
            right_node = self._find_current_node(rule.right_subject, rule.right_attribute, rule.context)

            if left_node is None or right_node is None:
                results.append(
                    {
                        "constraint_id": rule.id,
                        "outcome": "unknown",
                        "reason": "Missing current value on one side",
                    }
                )
                continue

            outcome, detail = evaluate_values(left_node.value, rule.op, right_node.value, rule.comparator)
            results.append(
                {
                    "constraint_id": rule.id,
                    "outcome": outcome,
                    "reason": detail,
                    "left_node_id": left_node.id,
                    "right_node_id": right_node.id,
                }
            )

            open_alerts = [a for a in self.list_alerts(status="open") if a.constraint_id == rule.id]

            if outcome == "violated":
                dup = any(
                    a.left_node_id == left_node.id and a.right_node_id == right_node.id
                    for a in open_alerts
                )
                if not dup:
                    alert_msg = (
                        f"{rule.message or rule.id}: "
                        f"{left_node.subject}.{left_node.attribute}='{left_node.value}' vs "
                        f"{right_node.subject}.{right_node.attribute}='{right_node.value}' ({detail})"
                    )
                    alert_id = new_id("calert")
                    with self.store._lock:
                        self.store.conn.execute(
                            """
                            INSERT INTO constraint_alerts (
                                id, constraint_id, status, left_node_id, right_node_id,
                                left_value, right_value, message, created_at, resolved_at
                            ) VALUES (?, ?, 'open', ?, ?, ?, ?, ?, ?, NULL)
                            """,
                            (
                                alert_id,
                                rule.id,
                                left_node.id,
                                right_node.id,
                                left_node.value,
                                right_node.value,
                                alert_msg,
                                ts,
                            ),
                        )
                        self.store.conn.commit()

                    self.store.add_review_item(
                        ReviewItem(
                            id=new_id("rev"),
                            item_type="constraint_alert",
                            node_ids=[left_node.id, right_node.id],
                            status="open",
                            created_at=ts,
                            summary=alert_msg,
                        )
                    )
                    self.store.add_decision(
                        DecisionRecord(
                            id=new_id("dec"),
                            timestamp=ts,
                            message_id=alert_id,
                            source="constraint_engine",
                            claim_summary=f"Constraint {rule.id} violated",
                            relation="constraint_violation",
                            decision="CONSTRAINT_ALERT",
                            target_memory_id=right_node.id,
                            new_memory_id=left_node.id,
                            explanation=f"CONSTRAINT_ALERT [{rule.severity}]: {alert_msg}",
                            flagged_dependents=[left_node.id, right_node.id],
                        )
                    )
            elif outcome == "pass" and open_alerts:
                with self.store._lock:
                    for al in open_alerts:
                        self.store.conn.execute(
                            "UPDATE constraint_alerts SET status = 'resolved', resolved_at = ? WHERE id = ?",
                            (ts, al.id),
                        )
                    self.store.conn.commit()
                for rev in self.store.list_review_items(status="open"):
                    if rev.item_type == "constraint_alert" and (
                        rule.id in rev.summary or (rule.message and rule.message in rev.summary)
                    ):
                        rev.status = "resolved"
                        rev.resolved_at = ts
                        rev.reviewer = "system:constraint_pass"
                        rev.note = f"Auto-cleared: {detail}"
                        self.store.add_review_item(rev)
                self.store.add_decision(
                    DecisionRecord(
                        id=new_id("dec"),
                        timestamp=ts,
                        message_id=rule.id,
                        source="constraint_engine",
                        claim_summary=f"Constraint {rule.id} passed",
                        relation="constraint_resolved",
                        decision="CONSTRAINT_ALERT",
                        target_memory_id=right_node.id,
                        new_memory_id=left_node.id,
                        explanation=f"CONSTRAINT_ALERT (AUTO-CLEARED): {rule.id} now passes ({detail}).",
                        flagged_dependents=[],
                    )
                )

        return results
