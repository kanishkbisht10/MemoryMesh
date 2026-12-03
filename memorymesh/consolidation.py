"""Phase 6: Non-destructive historical epoch consolidation and graph health checks."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime
from typing import Any, Optional

from memorymesh.config import CONSOLIDATION_MIN_AGE_DAYS, CONSOLIDATION_MIN_CHAIN
from memorymesh.graph_guard import find_cycles
from memorymesh.schema import DecisionRecord, MemoryNode, MemoryStore, new_id, parse_iso


class ConsolidationEngine:
    """Groups aged historical chains into non-destructive epoch summaries."""

    def __init__(self, store: MemoryStore):
        self.store = store

    def consolidate(
        self,
        dry_run: bool = True,
        reference_time: Optional[str] = None,
        min_chain: int = CONSOLIDATION_MIN_CHAIN,
        min_age_days: int = CONSOLIDATION_MIN_AGE_DAYS,
    ) -> dict[str, Any]:
        all_memories = self.store.list_memories()
        if reference_time:
            ref_dt = parse_iso(reference_time)
        else:
            ref_dt = datetime.utcnow()

        historical = [
            m for m in all_memories
            if m.status == "historical" and m.consolidated_into is None
        ]

        grouped: dict[tuple[str, str, str], list[MemoryNode]] = defaultdict(list)
        for node in historical:
            end_ref = parse_iso(node.valid_to or node.valid_from)
            age_days = (ref_dt - end_ref).total_seconds() / 86400.0
            if age_days >= min_age_days:
                grouped[(node.subject, node.attribute, node.context)].append(node)

        candidates: list[dict[str, Any]] = []
        created_summaries: list[dict[str, Any]] = []
        ts_now = ref_dt.replace(microsecond=0).isoformat()

        for (subject, attribute, context), chain in sorted(grouped.items()):
            chain.sort(key=lambda n: n.valid_from)
            if len(chain) < min_chain:
                continue

            values_trail = " -> ".join(n.value for n in chain)
            sources = sorted({s for n in chain for s in (n.corroborating_sources or [n.source])})
            start_time = chain[0].valid_from
            end_time = chain[-1].valid_to or chain[-1].valid_from
            summary_text = (
                f"{subject} {attribute} [{context}]: {values_trail}, "
                f"{start_time[:10]} to {end_time[:10]}, sources: {', '.join(sources)}"
            )
            epoch_id = new_id("epoch")
            entry = {
                "id": epoch_id,
                "subject": subject,
                "attribute": attribute,
                "context": context,
                "summary_text": summary_text,
                "node_ids": [n.id for n in chain],
                "sources": sources,
                "start_time": start_time,
                "end_time": end_time,
                "created_at": ts_now,
            }
            candidates.append(entry)

            if not dry_run:
                with self.store._lock:
                    self.store.conn.execute(
                        """
                        INSERT INTO epoch_summaries (
                            id, subject, attribute, context, summary_text,
                            node_ids, sources, start_time, end_time, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            epoch_id,
                            subject,
                            attribute,
                            context,
                            summary_text,
                            json.dumps(entry["node_ids"]),
                            json.dumps(sources),
                            start_time,
                            end_time,
                            ts_now,
                        ),
                    )
                    self.store.conn.commit()

                for node in chain:
                    node.consolidated_into = epoch_id
                    self.store.update_memory(node)

                self.store.add_decision(
                    DecisionRecord(
                        id=new_id("dec"),
                        timestamp=ts_now,
                        message_id=epoch_id,
                        source="consolidation_engine",
                        claim_summary=f"{subject}.{attribute} [{context}] ({len(chain)} historical nodes)",
                        relation="consolidation",
                        decision="CONSOLIDATED",
                        target_memory_id=chain[0].id,
                        new_memory_id=epoch_id,
                        explanation=f"CONSOLIDATED: {summary_text}",
                        flagged_dependents=[],
                    )
                )
                created_summaries.append(entry)

        return {
            "dry_run": dry_run,
            "reference_time": ts_now,
            "candidates_count": len(candidates),
            "consolidated_count": len(created_summaries),
            "summaries": candidates if dry_run else created_summaries,
        }

    def list_epoch_summaries(self) -> list[dict[str, Any]]:
        with self.store._lock:
            rows = self.store.conn.execute(
                "SELECT * FROM epoch_summaries ORDER BY created_at DESC"
            ).fetchall()
            return [
                {
                    "id": r["id"],
                    "subject": r["subject"],
                    "attribute": r["attribute"],
                    "context": r["context"],
                    "summary_text": r["summary_text"],
                    "node_ids": json.loads(r["node_ids"]),
                    "sources": json.loads(r["sources"]),
                    "start_time": r["start_time"],
                    "end_time": r["end_time"],
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def get_graph_health(self) -> dict[str, Any]:
        with self.store._lock:
            cycles = find_cycles(self.store.graph)
            summaries = self.list_epoch_summaries()
            return {
                "cycle_count": len(cycles),
                "cycles": cycles,
                "nodes_count": self.store.graph.number_of_nodes(),
                "edges_count": self.store.graph.number_of_edges(),
                "epoch_summaries_count": len(summaries),
            }
