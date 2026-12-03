"""Day 3: Deterministic decision engine, confidence scoring, dependency propagation, and provenance."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Optional

from memorymesh.canonicalizer import canonicalize_value
from memorymesh.config import (
    CORROBORATION_BOOST_PER_SOURCE,
    DEFAULT_SOURCE_RELIABILITY,
    DISPUTED_CONFIDENCE_PENALTY,
    ENABLE_CONSENSUS,
    ENABLE_PER_ATTRIBUTE_POLICY,
    ENABLE_RELIABILITY_LEARNING,
    MAX_CORROBORATION_BOOST,
    MIN_TIME_DECAY,
    RELIABILITY_TIE_EPSILON,
    SOURCE_RELIABILITY,
    TIME_DECAY_HALF_LIFE_DAYS,
    TIME_TIE_HOURS,
)
from memorymesh.constraints import ConstraintEngine
from memorymesh.policies import get_attribute_policy
from memorymesh.relations import RelationClassifier, RelationResult
from memorymesh.reliability import SourceReliabilityLearner
from memorymesh.schema import (
    DecisionRecord,
    ExtractedClaim,
    MemoryNode,
    MemoryStore,
    ReviewItem,
    new_id,
    parse_iso,
)


def compute_confidence(
    source_reliability: float,
    valid_from: str,
    reference_time: Optional[str] = None,
    corroborating_count: int = 1,
    disputed: bool = False,
    half_life_days: float = TIME_DECAY_HALF_LIFE_DAYS,
) -> float:
    """Confidence = source_reliability * time_decay + corroboration_boost (penalized if disputed)."""
    valid_dt = parse_iso(valid_from)
    ref_dt = parse_iso(reference_time) if reference_time else valid_dt
    age_days = max(0.0, (ref_dt - valid_dt).total_seconds() / 86400.0)
    decay = max(
        MIN_TIME_DECAY,
        math.exp(-math.log(2.0) * age_days / max(1.0, half_life_days)),
    )
    boost = min(
        MAX_CORROBORATION_BOOST,
        max(0, corroborating_count - 1) * CORROBORATION_BOOST_PER_SOURCE,
    )
    score = min(0.99, source_reliability * decay + boost)
    if disputed:
        score *= DISPUTED_CONFIDENCE_PENALTY
    return round(score, 4)


class DecisionEngine:
    """Steps 5 & 6: Apply deterministic rules and update SQLite + NetworkX graph."""

    def __init__(
        self,
        store: MemoryStore,
        classifier: RelationClassifier,
        enable_per_attribute_policy: bool = ENABLE_PER_ATTRIBUTE_POLICY,
        enable_consensus: bool = ENABLE_CONSENSUS,
        reliability_learner: Optional[SourceReliabilityLearner] = None,
        enable_reliability_learning: bool = ENABLE_RELIABILITY_LEARNING,
    ):
        self.store = store
        self.classifier = classifier
        self.constraint_engine = ConstraintEngine(store)
        self.enable_per_attribute_policy = enable_per_attribute_policy
        self.enable_consensus = enable_consensus
        self.reliability_learner = reliability_learner
        self.enable_reliability_learning = enable_reliability_learning

    def _select_consensus_primary(
        self,
        same_ctx: list[MemoryNode],
        claim: ExtractedClaim,
    ) -> MemoryNode:
        """Select primary comparison node using reliability-weighted group consensus."""
        if not self.enable_consensus or len(same_ctx) <= 1:
            same_ctx.sort(key=lambda m: (m.valid_from, m.source_reliability), reverse=True)
            return same_ctx[0]

        groups: dict[str, list[MemoryNode]] = {}
        for m in same_ctx:
            key = canonicalize_value(m.value)
            groups.setdefault(key, []).append(m)

        incoming_key = canonicalize_value(claim.value)
        if incoming_key in groups:
            grp = sorted(groups[incoming_key], key=lambda m: (m.valid_from, m.source_reliability), reverse=True)
            return grp[0]

        best_group = max(
            groups.values(),
            key=lambda nodes: (
                sum(n.source_reliability for n in nodes),
                max(n.valid_from for n in nodes),
            ),
        )
        best_group.sort(key=lambda m: (m.valid_from, m.source_reliability), reverse=True)
        return best_group[0]

    def _resolve_dependencies(self, dep_specs: list[str]) -> list[str]:
        """Resolve 'subject:attribute' dependency specs into active MemoryNode IDs."""
        resolved: list[str] = []
        active = self.store.list_memories(statuses=["current", "disputed"])
        for spec in dep_specs:
            if ":" in spec:
                subj, attr = [p.strip() for p in spec.split(":", 1)]
                matches = [
                    m for m in active
                    if m.subject.lower() == subj.lower() and m.attribute.lower() == attr.lower()
                ]
                if matches:
                    # Pick most recent active match
                    matches.sort(key=lambda m: m.valid_from, reverse=True)
                    resolved.append(matches[0].id)
            else:
                # Direct ID reference
                if self.store.get_memory(spec):
                    resolved.append(spec)
        return resolved

    def _extract_dependency_keys(self, dep_specs: list[str]) -> list[str]:
        keys: list[str] = []
        for spec in dep_specs:
            if ":" in spec:
                subj, attr = [p.strip() for p in spec.split(":", 1)]
                if subj and attr:
                    keys.append(f"{subj}:{attr}")
        return keys

    def _attach_dependencies(self, node_id: str, dep_ids: list[str], ts: str) -> list[str]:
        attached: list[str] = []
        for dep in dep_ids:
            if self.store.add_edge(node_id, dep, "depends_on", "Claim depends on upstream memory", ts) is not None:
                attached.append(dep)
        return attached

    def _resolve_pending_dependencies(self, upstream: MemoryNode) -> list[str]:
        """Link any earlier memories whose dependency_keys match this newly arrived upstream node."""
        target_key = f"{upstream.subject}:{upstream.attribute}".lower()
        linked: list[str] = []
        for mem in self.store.list_memories(statuses=["current", "disputed"]):
            if mem.id == upstream.id or not mem.dependency_keys:
                continue
            if any(k.lower() == target_key for k in mem.dependency_keys):
                if upstream.id not in mem.depends_on:
                    edge_id = self.store.add_edge(
                        mem.id,
                        upstream.id,
                        "depends_on",
                        f"Resolved out-of-order dependency {upstream.subject}:{upstream.attribute}",
                        upstream.valid_from,
                    )
                    if edge_id is not None:
                        mem.depends_on.append(upstream.id)
                        self.store.update_memory(mem)
                        linked.append(mem.id)
        return linked

    def _ensure_dispute_review_item(self, node_ids: list[str], summary: str, ts: str) -> None:
        node_set = set(node_ids)
        for item in self.store.list_review_items(status="open"):
            if item.item_type == "dispute" and (set(item.node_ids) & node_set):
                for nid in node_ids:
                    if nid not in item.node_ids:
                        item.node_ids.append(nid)
                item.summary = summary
                self.store.add_review_item(item)
                return
        self.store.add_review_item(
            ReviewItem(
                id=new_id("rev"),
                item_type="dispute",
                node_ids=list(dict.fromkeys(node_ids)),
                status="open",
                created_at=ts,
                summary=summary,
            )
        )

    def _ensure_needs_review_item(self, dep_node: MemoryNode, reason: str, ts: str) -> None:
        for item in self.store.list_review_items(status="open"):
            if item.item_type == "needs_review" and dep_node.id in item.node_ids:
                item.summary = reason
                self.store.add_review_item(item)
                return
        self.store.add_review_item(
            ReviewItem(
                id=new_id("rev"),
                item_type="needs_review",
                node_ids=[dep_node.id],
                status="open",
                created_at=ts,
                summary=reason,
            )
        )

    def _auto_close_disputes_for_nodes(self, old_ids: list[str], ts: str, note: str) -> None:
        old_set = set(old_ids)
        for item in self.store.list_review_items(status="open"):
            if item.item_type == "dispute" and (set(item.node_ids) & old_set):
                item.status = "resolved"
                item.resolved_at = ts
                item.reviewer = "system:authoritative_replace"
                item.note = note
                self.store.add_review_item(item)

    def _flag_dependents(self, target_id: str, reason: str, ts: str = "") -> list[str]:
        dep_ids = self.store.get_dependent_memories(target_id)
        flagged: list[str] = []
        for dep_id in dep_ids:
            dep_node = self.store.get_memory(dep_id)
            if dep_node and dep_node.status in {"current", "disputed"}:
                dep_node.needs_review = True
                dep_node.review_state = "needs_review"
                dep_node.review_reason = reason
                self.store.update_memory(dep_node)
                self._ensure_needs_review_item(dep_node, reason, ts or dep_node.valid_from)
                flagged.append(dep_id)
        return flagged

    def process_claim(
        self,
        claim: ExtractedClaim,
        source: str,
        message_id: str,
        reference_time: Optional[str] = None,
    ) -> DecisionRecord:
        if self.reliability_learner is not None:
            rel_score = self.reliability_learner.get_reliability(
                source, enabled=self.enable_reliability_learning
            )
        else:
            rel_score = SOURCE_RELIABILITY.get(source, DEFAULT_SOURCE_RELIABILITY)
        candidates = self.store.find_candidates(claim.subject, claim.attribute)
        active_candidates = [c for c in candidates if c.status in {"current", "disputed"}]
        same_ctx = [c for c in active_candidates if c.context == claim.context]
        other_ctx = [c for c in active_candidates if c.context != claim.context]
        dep_ids = self._resolve_dependencies(claim.depends_on)
        dep_keys = self._extract_dependency_keys(claim.depends_on)
        claim_summary = f"{claim.subject}.{claim.attribute} = {claim.value} [{claim.context}]"

        # Case 1: No active memories in same context (either brand new or COEXIST with another context)
        if not same_ctx:
            node_id = new_id("mem")
            conf = compute_confidence(rel_score, claim.time, reference_time, 1, disputed=False)
            new_node = MemoryNode(
                id=node_id,
                subject=claim.subject,
                attribute=claim.attribute,
                value=claim.value,
                context=claim.context,
                valid_from=claim.time,
                valid_to=None,
                source=source,
                source_reliability=rel_score,
                confidence=conf,
                status="current",
                depends_on=[],
                corroborating_sources=[source],
                needs_review=False,
                review_reason="",
                raw_text=claim.raw_text,
                message_id=message_id,
                created_at=claim.time,
                dependency_keys=dep_keys,
                review_state="none",
            )
            self.store.add_memory(new_node)
            attached_deps = self._attach_dependencies(node_id, dep_ids, claim.time)
            if attached_deps:
                new_node.depends_on = attached_deps
                self.store.update_memory(new_node)
            self._resolve_pending_dependencies(new_node)

            if other_ctx:
                decision = "COEXIST"
                relation = "unrelated"
                target_id = other_ctx[-1].id
                ctx_list = ", ".join(sorted({c.context for c in other_ctx}))
                explanation = (
                    f"COEXIST: Context '{claim.context}' differs from existing context(s) "
                    f"[{ctx_list}] for {claim.subject}.{claim.attribute}; stored alongside."
                )
            else:
                decision = "CREATE"
                relation = "unrelated"
                target_id = None
                explanation = (
                    f"CREATE: First active memory for {claim.subject}.{claim.attribute} "
                    f"[{claim.context}] from {source} (reliability={rel_score:.2f})."
                )

            rec = DecisionRecord(
                id=new_id("dec"),
                timestamp=claim.time,
                message_id=message_id,
                source=source,
                claim_summary=claim_summary,
                relation=relation,
                decision=decision,
                target_memory_id=target_id,
                new_memory_id=node_id,
                explanation=explanation,
                flagged_dependents=[],
            )
            self.store.add_decision(rec)
            self.constraint_engine.evaluate_for_touched(claim.subject, claim.attribute, claim.time)
            return rec

        # Evaluate against active same-context candidate(s)
        policy = get_attribute_policy(claim.attribute, self.enable_per_attribute_policy)
        primary = self._select_consensus_primary(same_ctx, claim)
        rel_res: RelationResult = self.classifier.classify(claim, primary, source)
        if rel_res.relation not in {"same", "refinement"} and len(same_ctx) > 1:
            for alt in same_ctx:
                if alt.id == primary.id:
                    continue
                alt_rel = self.classifier.classify(claim, alt, source)
                if alt_rel.relation in {"same", "refinement"}:
                    primary = alt
                    rel_res = alt_rel
                    break

        # Case 2: Same fact (corroboration) or Refinement (adds detail) -> MODIFY
        if rel_res.relation in {"same", "refinement"}:
            if source not in primary.corroborating_sources:
                primary.corroborating_sources.append(source)
            if rel_res.relation == "refinement":
                old_val = primary.value
                primary.value = claim.value
                detail_msg = f"Refined value from '{old_val}' to '{claim.value}'"
            else:
                detail_msg = f"Corroborated existing value '{primary.value}'"

            # Authoritative corroboration resolves an active dispute in favor of primary
            resolved_siblings: list[str] = []
            if primary.status == "disputed" and rel_score >= primary.source_reliability + RELIABILITY_TIE_EPSILON:
                primary.status = "current"
                for other in same_ctx:
                    if other.id != primary.id and other.status == "disputed":
                        other.status = "historical"
                        other.valid_to = claim.time
                        self.store.update_memory(other)
                        self.store.add_edge(
                            primary.id,
                            other.id,
                            "supersedes",
                            f"Dispute settled by authoritative corroboration ({source})",
                            claim.time,
                        )
                        resolved_siblings.append(other.id)
                self._auto_close_disputes_for_nodes(
                    [primary.id] + resolved_siblings,
                    claim.time,
                    f"Confirmed by authoritative {source}: '{primary.value}'",
                )

            primary.source_reliability = max(primary.source_reliability, rel_score)
            primary.confidence = compute_confidence(
                primary.source_reliability,
                primary.valid_from,
                reference_time,
                len(primary.corroborating_sources),
                disputed=(primary.status == "disputed"),
            )
            for k in dep_keys:
                if k not in primary.dependency_keys:
                    primary.dependency_keys.append(k)
            for dep in dep_ids:
                if dep not in primary.depends_on:
                    if self.store.add_edge(primary.id, dep, "depends_on", "Merged dependency", claim.time) is not None:
                        primary.depends_on.append(dep)
            self.store.update_memory(primary)
            if (
                self.enable_reliability_learning
                and self.reliability_learner is not None
                and rel_score >= 0.85
                and source != primary.source
            ):
                self.reliability_learner.record_outcome(
                    primary.source,
                    won=True,
                    reason=f"Corroborated by authoritative source '{source}'",
                    timestamp=claim.time,
                )

            explanation = (
                f"MODIFY ({rel_res.relation}): {detail_msg} with source '{source}'. "
                f"Sources={primary.corroborating_sources}, confidence={primary.confidence:.2f}."
            )
            rec = DecisionRecord(
                id=new_id("dec"),
                timestamp=claim.time,
                message_id=message_id,
                source=source,
                claim_summary=claim_summary,
                relation=rel_res.relation,
                decision="MODIFY",
                target_memory_id=primary.id,
                new_memory_id=primary.id,
                explanation=explanation,
                flagged_dependents=[],
            )
            self.store.add_decision(rec)
            self.constraint_engine.evaluate_for_touched(claim.subject, claim.attribute, claim.time)
            return rec

        # Case 3: Update vs Contradiction -> REPLACE, DISPUTED, or REJECT
        claim_dt = parse_iso(claim.time)
        primary_dt = parse_iso(primary.valid_from)
        time_diff_hours = (claim_dt - primary_dt).total_seconds() / 3600.0
        rel_diff = rel_score - primary.source_reliability

        is_time_tie = abs(time_diff_hours) <= policy.tie_window_hours
        is_reliability_tie = abs(rel_diff) <= RELIABILITY_TIE_EPSILON

        # Check DISPUTED: similar reliability and no clear time order (or actively conflicting peer claims)
        if is_time_tie and is_reliability_tie and primary.status == "current":
            node_id = new_id("mem")
            primary.status = "disputed"
            primary.confidence = compute_confidence(
                primary.source_reliability,
                primary.valid_from,
                reference_time,
                len(primary.corroborating_sources),
                disputed=True,
            )
            self.store.update_memory(primary)

            conf = compute_confidence(rel_score, claim.time, reference_time, 1, disputed=True)
            new_node = MemoryNode(
                id=node_id,
                subject=claim.subject,
                attribute=claim.attribute,
                value=claim.value,
                context=claim.context,
                valid_from=claim.time,
                valid_to=None,
                source=source,
                source_reliability=rel_score,
                confidence=conf,
                status="disputed",
                depends_on=[],
                corroborating_sources=[source],
                needs_review=False,
                review_reason="",
                raw_text=claim.raw_text,
                message_id=message_id,
                created_at=claim.time,
                dependency_keys=dep_keys,
                review_state="none",
            )
            self.store.add_memory(new_node)
            self.store.add_edge(
                node_id,
                primary.id,
                "contradicts",
                f"Disputed conflict ({rel_res.detail})",
                claim.time,
            )
            attached_deps = self._attach_dependencies(node_id, dep_ids, claim.time)
            if attached_deps:
                new_node.depends_on = attached_deps
                self.store.update_memory(new_node)
            self._resolve_pending_dependencies(new_node)

            flagged = self._flag_dependents(
                primary.id,
                f"Upstream memory {primary.subject}.{primary.attribute} became DISPUTED ('{primary.value}' vs '{claim.value}').",
                claim.time,
            )
            self._ensure_dispute_review_item(
                [primary.id, node_id],
                f"Dispute on {claim.subject}.{claim.attribute} [{claim.context}]: '{primary.value}' ({primary.source}) vs '{claim.value}' ({source})",
                claim.time,
            )
            explanation = (
                f"DISPUTED: Conflict between '{primary.value}' ({primary.source}, rel={primary.source_reliability:.2f}, "
                f"{primary.valid_from}) and '{claim.value}' ({source}, rel={rel_score:.2f}, {claim.time}). "
                f"Similar reliability and close timestamps ({abs(time_diff_hours):.1f}h apart); kept both with lowered confidence."
            )
            rec = DecisionRecord(
                id=new_id("dec"),
                timestamp=claim.time,
                message_id=message_id,
                source=source,
                claim_summary=claim_summary,
                relation="contradiction",
                decision="DISPUTED",
                target_memory_id=primary.id,
                new_memory_id=node_id,
                explanation=explanation,
                flagged_dependents=flagged,
            )
            self.store.add_decision(rec)
            self.constraint_engine.evaluate_for_touched(claim.subject, claim.attribute, claim.time)
            return rec

        # Check REPLACE: newer timestamp AND source at least as reliable (or resolving a disputed fact)
        can_supersede = (
            time_diff_hours > 0
            and (rel_score >= primary.source_reliability - RELIABILITY_TIE_EPSILON or primary.status == "disputed")
        )
        # Also allow authoritative official correction even within short window if strictly higher reliability
        authoritative_override = (
            rel_score >= primary.source_reliability + 0.15 and time_diff_hours >= 0
        )

        if can_supersede or authoritative_override:
            node_id = new_id("mem")
            flagged_all: list[str] = []
            for old_node in same_ctx:
                old_node.status = "historical"
                old_node.valid_to = claim.time
                self.store.update_memory(old_node)
                self.store.add_edge(
                    node_id,
                    old_node.id,
                    "supersedes",
                    f"Superseded by {source} ({rel_res.detail})",
                    claim.time,
                )
                flagged = self._flag_dependents(
                    old_node.id,
                    f"Upstream {old_node.subject}.{old_node.attribute} changed from '{old_node.value}' to '{claim.value}'.",
                    claim.time,
                )
                for f_id in flagged:
                    if f_id not in flagged_all:
                        flagged_all.append(f_id)

            self._auto_close_disputes_for_nodes(
                [o.id for o in same_ctx],
                claim.time,
                f"Superseded by authoritative {source}: '{claim.value}'",
            )

            conf = compute_confidence(rel_score, claim.time, reference_time, 1, disputed=False)
            new_node = MemoryNode(
                id=node_id,
                subject=claim.subject,
                attribute=claim.attribute,
                value=claim.value,
                context=claim.context,
                valid_from=claim.time,
                valid_to=None,
                source=source,
                source_reliability=rel_score,
                confidence=conf,
                status="current",
                depends_on=[],
                corroborating_sources=[source],
                needs_review=False,
                review_reason="",
                raw_text=claim.raw_text,
                message_id=message_id,
                created_at=claim.time,
                dependency_keys=dep_keys,
                review_state="none",
            )
            self.store.add_memory(new_node)
            attached_deps = self._attach_dependencies(node_id, dep_ids, claim.time)
            if attached_deps:
                new_node.depends_on = attached_deps
                self.store.update_memory(new_node)
            self._resolve_pending_dependencies(new_node)

            explanation = (
                f"REPLACE: '{claim.value}' ({source}, rel={rel_score:.2f}, {claim.time}) superseded "
                f"'{primary.value}' ({primary.source}, rel={primary.source_reliability:.2f}, {primary.valid_from}). "
                f"Old valid_to set to {claim.time}."
            )
            if flagged_all:
                explanation += f" Flagged {len(flagged_all)} dependent memory(s) for review."

            rec = DecisionRecord(
                id=new_id("dec"),
                timestamp=claim.time,
                message_id=message_id,
                source=source,
                claim_summary=claim_summary,
                relation=rel_res.relation,
                decision="REPLACE",
                target_memory_id=primary.id,
                new_memory_id=node_id,
                explanation=explanation,
                flagged_dependents=flagged_all,
            )
            self.store.add_decision(rec)
            self.constraint_engine.evaluate_for_touched(claim.subject, claim.attribute, claim.time)
            return rec

        # Otherwise REJECT: conflict with a more reliable or more recent memory
        reason_parts = []
        if time_diff_hours < 0:
            reason_parts.append(f"older timestamp ({claim.time} < {primary.valid_from})")
        if rel_score < primary.source_reliability - RELIABILITY_TIE_EPSILON:
            reason_parts.append(f"lower source reliability ({rel_score:.2f} < {primary.source_reliability:.2f})")
        reason_str = " and ".join(reason_parts) or "existing memory is stronger"

        explanation = (
            f"REJECT: Incoming '{claim.value}' from {source} conflicts with active memory "
            f"'{primary.value}' ({primary.source}) due to {reason_str}. Kept in decision log only."
        )
        rec = DecisionRecord(
            id=new_id("dec"),
            timestamp=claim.time,
            message_id=message_id,
            source=source,
            claim_summary=claim_summary,
            relation="contradiction",
            decision="REJECT",
            target_memory_id=primary.id,
            new_memory_id=None,
            explanation=explanation,
            flagged_dependents=[],
        )
        self.store.add_decision(rec)
        return rec
