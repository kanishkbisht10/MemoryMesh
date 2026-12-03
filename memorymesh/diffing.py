"""Phase 2: Two-point time-diff audit view (changelog + snapshot comparison).

Time Semantics:
    `date_a` and `date_b` represent **world time** (the point-in-time at which a fact
    was true in the environment, matching `valid_from` / `valid_to` and the UI
    `as_of` slider). Each entry also includes `ingested_at` (system creation time)
    as a secondary column.
"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Optional

from memorymesh.retriever import MemoryRetriever
from memorymesh.schema import DecisionRecord, MemoryNode, MemoryStore, parse_iso

DIFF_GROUPS = (
    "created",
    "superseded",
    "value_changed",
    "disputed",
    "rejected",
    "human_resolved",
    "flagged_for_review",
    "verified",
)


@dataclass
class DiffEntry:
    decision_id: str
    group: str
    decision: str
    subject: str
    attribute: str
    context: str
    old_value: str
    new_value: str
    source: str
    decision_reason: str
    timestamp: str      # World time
    ingested_at: str    # Secondary ingestion/created_at time
    flagged_dependents: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _normalize_bound(ts: str, end_of_day: bool = False) -> str:
    cleaned = ts.strip()
    if len(cleaned) == 10:  # YYYY-MM-DD
        return f"{cleaned}T23:59:59" if end_of_day else f"{cleaned}T00:00:00"
    return cleaned


def _classify_group(decision: str) -> str:
    if decision in {"CREATE", "COEXIST"}:
        return "created"
    if decision == "REPLACE":
        return "superseded"
    if decision == "MODIFY":
        return "value_changed"
    if decision == "DISPUTED":
        return "disputed"
    if decision in {"REJECT", "CYCLE_REJECTED"}:
        return "rejected"
    if decision in {"HUMAN_RESOLVE", "HUMAN_REANCHOR"}:
        return "human_resolved"
    if decision == "HUMAN_VERIFY":
        return "verified"
    return "flagged_for_review"


def _parse_claim_summary(summary: str) -> tuple[str, str, str, str]:
    """Extract (subject, attribute, value, context) from 'Subject.attr = val [ctx]'."""
    m = re.match(r"^([^.]+)\.([^\s=]+)\s*=\s*(.*?)\s*(?:\[([^\]]+)\])?$", summary.strip())
    if m:
        return m.group(1), m.group(2), m.group(3), (m.group(4) or "global")
    return "Unknown", "unknown", summary, "global"


class DiffEngine:
    """Computes changelogs and state-to-state snapshots between two world-time dates."""

    def __init__(self, store: MemoryStore):
        self.store = store

    def _entry_from_decision(self, rec: DecisionRecord) -> DiffEntry:
        new_node = self.store.get_memory(rec.new_memory_id) if rec.new_memory_id else None
        target_id = rec.target_memory_id.split(",")[0] if rec.target_memory_id else None
        old_node = self.store.get_memory(target_id) if target_id else None

        s_sum, a_sum, v_sum, c_sum = _parse_claim_summary(rec.claim_summary)
        subject = (new_node or old_node).subject if (new_node or old_node) else s_sum
        attribute = (new_node or old_node).attribute if (new_node or old_node) else a_sum
        context = (new_node or old_node).context if (new_node or old_node) else c_sum

        old_val = old_node.value if old_node else ""
        new_val = new_node.value if new_node else v_sum
        if rec.decision == "MODIFY" and not old_val:
            old_val = new_val
        if rec.decision == "REJECT":
            new_val = v_sum

        ingested_at = new_node.created_at if new_node else rec.timestamp
        return DiffEntry(
            decision_id=rec.id,
            group=_classify_group(rec.decision),
            decision=rec.decision,
            subject=subject,
            attribute=attribute,
            context=context,
            old_value=old_val,
            new_value=new_val,
            source=rec.source,
            decision_reason=rec.explanation,
            timestamp=rec.timestamp,
            ingested_at=ingested_at,
            flagged_dependents=list(rec.flagged_dependents),
        )

    def snapshot_as_of(
        self,
        as_of: str,
        entities: Optional[list[str]] = None,
        context: Optional[str] = None,
    ) -> list[MemoryNode]:
        nodes = self.store.list_memories(statuses=["current", "historical", "disputed"])
        out: list[MemoryNode] = []
        for node in nodes:
            if not MemoryRetriever.is_valid_as_of(node, as_of):
                continue
            if entities and node.subject not in entities:
                continue
            if context and node.context != context:
                continue
            out.append(node)
        return out

    def diff_between(
        self,
        date_a: str,
        date_b: str,
        filters: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        filters = filters or {}
        entities: Optional[list[str]] = filters.get("entities") or None
        decision_types: Optional[list[str]] = filters.get("decision_types") or None
        context_filter: Optional[str] = filters.get("context") or None

        groups: dict[str, list[dict[str, Any]]] = {g: [] for g in DIFF_GROUPS}

        if date_a.strip() == date_b.strip():
            snap = [n.to_dict() for n in self.snapshot_as_of(_normalize_bound(date_a, end_of_day=True), entities, context_filter)]
            return {
                "date_a": date_a,
                "date_b": date_b,
                "total_entries": 0,
                "groups": groups,
                "entries": [],
                "snapshot_a": snap,
                "snapshot_b": snap,
                "snapshot_delta": {"added": [], "removed": [], "changed": []},
            }

        bound_a = _normalize_bound(date_a, end_of_day=False)
        bound_b = _normalize_bound(date_b, end_of_day=True)
        dt_a = parse_iso(bound_a)
        dt_b = parse_iso(bound_b)
        if dt_a == dt_b:
            snap = [n.to_dict() for n in self.snapshot_as_of(bound_b, entities, context_filter)]
            return {
                "date_a": date_a,
                "date_b": date_b,
                "total_entries": 0,
                "groups": groups,
                "entries": [],
                "snapshot_a": snap,
                "snapshot_b": snap,
                "snapshot_delta": {"added": [], "removed": [], "changed": []},
            }

        if dt_a > dt_b:
            dt_a, dt_b = dt_b, dt_a
            bound_a, bound_b = bound_b, bound_a

        entries: list[dict[str, Any]] = []
        for rec in self.store.list_decisions():
            if rec.decision == "CONSOLIDATED" and (
                not decision_types or "CONSOLIDATED" not in decision_types
            ):
                continue
            rec_dt = parse_iso(rec.timestamp)
            if not (dt_a <= rec_dt <= dt_b):
                continue
            entry = self._entry_from_decision(rec)
            if entities and entry.subject not in entities:
                continue
            if decision_types and entry.decision not in decision_types:
                continue
            if context_filter and entry.context != context_filter:
                continue
            entry_dict = entry.to_dict()
            groups[entry.group].append(entry_dict)
            entries.append(entry_dict)

        snap_a_nodes = self.snapshot_as_of(bound_a, entities, context_filter)
        snap_b_nodes = self.snapshot_as_of(bound_b, entities, context_filter)

        map_a = {(n.subject, n.attribute, n.context, n.id): n for n in snap_a_nodes}
        map_b = {(n.subject, n.attribute, n.context, n.id): n for n in snap_b_nodes}
        by_key_a = {(n.subject, n.attribute, n.context): n for n in snap_a_nodes}
        by_key_b = {(n.subject, n.attribute, n.context): n for n in snap_b_nodes}

        added = [n.to_dict() for k, n in by_key_b.items() if k not in by_key_a]
        removed = [n.to_dict() for k, n in by_key_a.items() if k not in by_key_b]
        changed = []
        for k, nb in by_key_b.items():
            na = by_key_a.get(k)
            if na and (na.value != nb.value or na.id != nb.id):
                changed.append(
                    {
                        "subject": nb.subject,
                        "attribute": nb.attribute,
                        "context": nb.context,
                        "old_value": na.value,
                        "new_value": nb.value,
                        "old_id": na.id,
                        "new_id": nb.id,
                    }
                )
        # Preserve unused map_a/map_b check cleanly
        _ = (map_a, map_b)

        return {
            "date_a": date_a,
            "date_b": date_b,
            "total_entries": len(entries),
            "groups": groups,
            "entries": entries,
            "snapshot_a": [n.to_dict() for n in snap_a_nodes],
            "snapshot_b": [n.to_dict() for n in snap_b_nodes],
            "snapshot_delta": {
                "added": added,
                "removed": removed,
                "changed": changed,
            },
        }


def diff_to_markdown(diff_result: dict[str, Any]) -> str:
    lines = [
        f"# MemoryMesh Audit Changelog ({diff_result['date_a']} -> {diff_result['date_b']})",
        f"Total decisions: {diff_result['total_entries']}",
        "",
    ]
    for group, items in diff_result["groups"].items():
        if not items:
            continue
        lines.append(f"## {group.replace('_', ' ').title()} ({len(items)})")
        for it in items:
            lines.append(
                f"- **[{it['timestamp']}]** `{it['decision']}` `{it['subject']}.{it['attribute']}` "
                f"[{it['context']}]: `{it['old_value'] or '-'}` -> `{it['new_value']}` "
                f"*(source: {it['source']})* — {it['decision_reason']}"
            )
        lines.append("")
    return "\n".join(lines)


def diff_to_csv(diff_result: dict[str, Any]) -> str:
    buf = io.StringIO()
    fieldnames = [
        "timestamp",
        "ingested_at",
        "group",
        "decision",
        "subject",
        "attribute",
        "context",
        "old_value",
        "new_value",
        "source",
        "decision_reason",
    ]
    writer = csv.DictWriter(buf, fieldnames=fieldnames)
    writer.writeheader()
    for e in diff_result["entries"]:
        writer.writerow({k: e.get(k, "") for k in fieldnames})
    return buf.getvalue()
