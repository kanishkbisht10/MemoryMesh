"""Phase 1: Human-in-the-loop dispute resolution, verification, and dependency re-anchoring."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from memorymesh.config import ENABLE_RELIABILITY_LEARNING
from memorymesh.decision_engine import compute_confidence
from memorymesh.reliability import SourceReliabilityLearner
from memorymesh.schema import DecisionRecord, MemoryNode, MemoryStore, ReviewItem, new_id


class ReviewQueueManager:
    """Backend actions for adjudicating disputes and clearing needs_review flags."""

    def __init__(
        self,
        store: MemoryStore,
        reliability_learner: Optional[SourceReliabilityLearner] = None,
        enable_reliability_learning: bool = ENABLE_RELIABILITY_LEARNING,
    ):
        self.store = store
        self.reliability_learner = reliability_learner
        self.enable_reliability_learning = enable_reliability_learning

    def list_review_items(self, status: Optional[str] = "open") -> list[ReviewItem]:
        return self.store.list_review_items(status=status)

    def resolve_dispute(
        self,
        item_id: str,
        winner_node_id: str,
        reviewer: str,
        note: str,
        decision_time: Optional[str] = None,
    ) -> DecisionRecord:
        if not reviewer.strip() or not note.strip():
            raise ValueError("Reviewer and note are required to resolve a dispute.")

        item = self.store.get_review_item(item_id)
        if item is None:
            raise ValueError(f"Review item '{item_id}' not found.")
        if winner_node_id not in item.node_ids:
            raise ValueError(f"Winner node '{winner_node_id}' is not part of review item '{item_id}'.")

        winner = self.store.get_memory(winner_node_id)
        if winner is None:
            raise ValueError(f"Winner memory '{winner_node_id}' not found.")

        ts = decision_time or datetime.utcnow().replace(microsecond=0).isoformat()

        # Winner becomes current
        winner.status = "current"
        winner.valid_to = None
        winner.needs_review = False
        winner.review_state = "verified"
        winner.confidence = compute_confidence(
            winner.source_reliability,
            winner.valid_from,
            ts,
            len(winner.corroborating_sources),
            disputed=False,
        )
        self.store.update_memory(winner)

        # Every losing node becomes historical with valid_to set
        losers: list[str] = []
        for nid in item.node_ids:
            if nid == winner_node_id:
                continue
            loser = self.store.get_memory(nid)
            if loser:
                loser.status = "historical"
                loser.valid_to = ts
                self.store.update_memory(loser)
                self.store.add_edge(
                    winner.id,
                    loser.id,
                    "supersedes",
                    f"Human dispute resolution by {reviewer}: {note}",
                    ts,
                )
                losers.append(nid)

        item.status = "resolved"
        item.resolved_at = ts
        item.reviewer = reviewer.strip()
        item.note = note.strip()
        self.store.add_review_item(item)

        rec = DecisionRecord(
            id=new_id("dec"),
            timestamp=ts,
            message_id=item.id,
            source=f"human:{reviewer.strip()}",
            claim_summary=f"{winner.subject}.{winner.attribute} = {winner.value} [{winner.context}]",
            relation="human_adjudication",
            decision="HUMAN_RESOLVE",
            target_memory_id=",".join(losers) if losers else None,
            new_memory_id=winner.id,
            explanation=(
                f"HUMAN_RESOLVE by {reviewer.strip()}: Selected '{winner.value}' ({winner.id}) "
                f"over {losers}. Note: {note.strip()}"
            ),
            flagged_dependents=[],
        )
        self.store.add_decision(rec)
        if self.enable_reliability_learning and self.reliability_learner is not None:
            loser_sources: list[str] = []
            for nid in losers:
                loser = self.store.get_memory(nid)
                if loser:
                    loser_sources.extend(loser.corroborating_sources or [loser.source])
            self.reliability_learner.record_adjudication(
                winner_sources=winner.corroborating_sources or [winner.source],
                loser_sources=loser_sources,
                reason=f"Human dispute resolution by {reviewer.strip()}: {note.strip()}",
                timestamp=ts,
            )
        return rec

    def _close_open_review_items_for_node(
        self,
        node_id: str,
        reviewer: str,
        note: str,
        ts: str,
    ) -> None:
        for item in self.store.list_review_items(status="open"):
            if item.item_type == "needs_review" and node_id in item.node_ids:
                item.status = "resolved"
                item.resolved_at = ts
                item.reviewer = reviewer
                item.note = note
                self.store.add_review_item(item)

    def verify_node(
        self,
        node_id: str,
        reviewer: str,
        note: str,
        decision_time: Optional[str] = None,
    ) -> DecisionRecord:
        if not reviewer.strip() or not note.strip():
            raise ValueError("Reviewer and note are required to verify a memory.")
        node = self.store.get_memory(node_id)
        if node is None:
            raise ValueError(f"Memory '{node_id}' not found.")

        ts = decision_time or datetime.utcnow().replace(microsecond=0).isoformat()
        node.review_state = "verified"
        node.needs_review = False
        node.review_reason = f"Verified by {reviewer.strip()}: {note.strip()}"
        self.store.update_memory(node)
        self._close_open_review_items_for_node(node_id, reviewer.strip(), note.strip(), ts)

        rec = DecisionRecord(
            id=new_id("dec"),
            timestamp=ts,
            message_id=node_id,
            source=f"human:{reviewer.strip()}",
            claim_summary=f"{node.subject}.{node.attribute} = {node.value} [{node.context}]",
            relation="verification",
            decision="HUMAN_VERIFY",
            target_memory_id=node_id,
            new_memory_id=node_id,
            explanation=f"HUMAN_VERIFY by {reviewer.strip()} on {node_id}: {note.strip()}",
            flagged_dependents=[],
        )
        self.store.add_decision(rec)
        if self.enable_reliability_learning and self.reliability_learner is not None:
            self.reliability_learner.record_outcome(
                node.source,
                won=True,
                reason=f"Human verification by {reviewer.strip()}: {note.strip()}",
                timestamp=ts,
            )
        return rec

    def reanchor_dependency(
        self,
        node_id: str,
        new_upstream_id: str,
        reviewer: str,
        note: str,
        decision_time: Optional[str] = None,
    ) -> DecisionRecord:
        if not reviewer.strip() or not note.strip():
            raise ValueError("Reviewer and note are required to re-anchor a dependency.")
        node = self.store.get_memory(node_id)
        upstream = self.store.get_memory(new_upstream_id)
        if node is None:
            raise ValueError(f"Dependent memory '{node_id}' not found.")
        if upstream is None:
            raise ValueError(f"New upstream memory '{new_upstream_id}' not found.")

        ts = decision_time or datetime.utcnow().replace(microsecond=0).isoformat()

        # Replace stale depends_on edges targeting same (subject, attribute) or previous upstreams
        old_deps = list(node.depends_on)
        kept_deps: list[str] = []
        for old_id in old_deps:
            old_node = self.store.get_memory(old_id)
            if old_node and old_node.subject == upstream.subject and old_node.attribute == upstream.attribute:
                continue
            if old_id != new_upstream_id:
                kept_deps.append(old_id)

        self.store.remove_edges(node_id, edge_type="depends_on")
        rebuilt_deps: list[str] = []
        for dep_id in kept_deps + [new_upstream_id]:
            edge_id = self.store.add_edge(
                node_id,
                dep_id,
                "depends_on",
                f"Re-anchored by {reviewer.strip()}: {note.strip()}",
                ts,
            )
            if edge_id is None:
                raise ValueError(
                    f"Re-anchoring {node_id} -> {dep_id} rejected because it would create a cycle."
                )
            rebuilt_deps.append(dep_id)

        node.depends_on = rebuilt_deps
        key = f"{upstream.subject}:{upstream.attribute}"
        if key not in node.dependency_keys:
            node.dependency_keys.append(key)
        node.review_state = "verified"
        node.needs_review = False
        node.review_reason = f"Re-anchored to {new_upstream_id} by {reviewer.strip()}: {note.strip()}"
        self.store.update_memory(node)
        self._close_open_review_items_for_node(node_id, reviewer.strip(), note.strip(), ts)

        rec = DecisionRecord(
            id=new_id("dec"),
            timestamp=ts,
            message_id=node_id,
            source=f"human:{reviewer.strip()}",
            claim_summary=f"{node.subject}.{node.attribute} -> {upstream.subject}.{upstream.attribute} ({new_upstream_id})",
            relation="reanchor",
            decision="HUMAN_REANCHOR",
            target_memory_id=old_deps[0] if old_deps else None,
            new_memory_id=new_upstream_id,
            explanation=(
                f"HUMAN_REANCHOR by {reviewer.strip()}: {node_id} re-anchored to {new_upstream_id} "
                f"({upstream.value}). Note: {note.strip()}"
            ),
            flagged_dependents=[],
        )
        self.store.add_decision(rec)
        return rec
