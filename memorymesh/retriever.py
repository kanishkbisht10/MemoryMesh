"""Temporal ('as-of'), context-aware hybrid retrieval (BM25 + persisted embeddings + RRF + rerank)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

from memorymesh.config import RETRIEVAL_MODE
from memorymesh.decision_engine import compute_confidence
from memorymesh.normalizer import EntityNormalizer
from memorymesh.retrieval.hybrid import HybridRetrieverCore
from memorymesh.schema import MemoryNode, MemoryStore, parse_iso


@dataclass
class RetrievedMemory:
    node: MemoryNode
    score: float
    semantic_score: float
    temporal_confidence: float
    provenance_summary: str


def _memory_to_text(node: MemoryNode) -> str:
    attr_clean = node.attribute.replace("_", " ")
    ctx_part = f" in {node.context}" if node.context != "global" else ""
    return f"{node.subject} {attr_clean} is {node.value}{ctx_part}."


class MemoryRetriever:
    """Step 7: Retrieve ranked memories filtered by 'as_of' time and optional context."""

    def __init__(
        self,
        store: MemoryStore,
        normalizer: Optional[EntityNormalizer] = None,
        retrieval_mode: str = RETRIEVAL_MODE,
    ):
        self.store = store
        self.normalizer = normalizer or EntityNormalizer(store)
        self.retrieval_mode = retrieval_mode
        self.hybrid_core = HybridRetrieverCore(self.normalizer.embedding_store)

    @staticmethod
    def is_valid_as_of(node: MemoryNode, as_of_time: Optional[str]) -> bool:
        if node.status == "rejected":
            return False
        if not as_of_time:
            return node.status in {"current", "disputed"}
        target_dt = parse_iso(as_of_time)
        start_dt = parse_iso(node.valid_from)
        if start_dt > target_dt:
            return False
        if node.valid_to:
            end_dt = parse_iso(node.valid_to)
            if target_dt >= end_dt:
                return False
        return True

    def retrieve(
        self,
        query: str,
        as_of: Optional[str] = None,
        context: Optional[str] = None,
        top_k: int = 5,
        include_disputed: bool = True,
        retrieval_mode: Optional[str] = None,
    ) -> list[RetrievedMemory]:
        mode = retrieval_mode or self.retrieval_mode
        all_nodes = self.store.list_memories(statuses=["current", "historical", "disputed"])
        norm_ctx = self.normalizer.normalize_context(context) if context else None

        inferred_ctx = norm_ctx
        if not inferred_ctx:
            ql = query.lower()
            if "staging" in ql:
                inferred_ctx = "staging"
            elif "prod" in ql or "production" in ql:
                inferred_ctx = "prod"
            elif "archive" in ql:
                inferred_ctx = "archive"
            elif "us-east" in ql:
                inferred_ctx = "us-east"
            elif "eu-west" in ql:
                inferred_ctx = "eu-west"
            elif re.search(r"\bin\s+dev\b", ql):
                inferred_ctx = "dev"

        valid_nodes: list[MemoryNode] = []
        for node in all_nodes:
            if not include_disputed and node.status == "disputed":
                continue
            if not self.is_valid_as_of(node, as_of):
                continue
            if inferred_ctx and node.context not in {inferred_ctx, "global"}:
                continue
            valid_nodes.append(node)

        if not valid_nodes:
            return []

        candidates = [(n.id, _memory_to_text(n)) for n in valid_nodes]
        q_lower = query.lower()
        q_tokens = set(re.findall(r"[a-z0-9_]+", q_lower))

        # Entity-indexed candidate safety net for 500+ node stores:
        # Ensure valid nodes whose normalized subject explicitly appears in the query
        # are always evaluated cleanly even if distractors crowd top-30.
        entity_matched = [
            n for n in valid_nodes
            if n.subject.lower() in q_lower
        ]
        if len(valid_nodes) > 40 and entity_matched:
            pool_ids = {n.id for n in entity_matched}
            extra_cands = [(n.id, _memory_to_text(n)) for n in entity_matched]
            ranked_scores = self.hybrid_core.rank(query, [(nid, txt) for nid, txt in candidates if nid not in pool_ids] + extra_cands, mode=mode, pool_size=max(30, len(extra_cands) + 20))
            entity_scores = self.hybrid_core.rank(query, extra_cands, mode=mode, pool_size=len(extra_cands))
            for eid, sc in entity_scores.items():
                ranked_scores[eid] = sc
        else:
            ranked_scores = self.hybrid_core.rank(query, candidates, mode=mode, pool_size=30)

        results: list[RetrievedMemory] = []
        for node in valid_nodes:
            sc_info = ranked_scores.get(node.id, {})
            base_score = sc_info.get("base_score", 0.0)
            sem_score = sc_info.get("vector", base_score)

            subj_match = 0.25 if node.subject.lower() in q_lower else 0.0
            attr_words = set(node.attribute.lower().split("_"))
            attr_overlap = 0.12 * len(attr_words & q_tokens)
            ctx_bonus = 0.15 if (inferred_ctx and node.context == inferred_ctx) else 0.0

            temp_conf = compute_confidence(
                node.source_reliability,
                node.valid_from,
                as_of or node.valid_from,
                len(node.corroborating_sources),
                disputed=(node.status == "disputed"),
            )

            combined = (0.55 * base_score) + (0.25 * temp_conf) + subj_match + attr_overlap + ctx_bonus
            prov = (
                f"id={node.id} | source={node.source} (rel={node.source_reliability:.2f}) | "
                f"valid={node.valid_from}..{node.valid_to or 'present'} | status={node.status}"
            )
            if node.needs_review:
                prov += " | NEEDS_REVIEW"
            results.append(
                RetrievedMemory(
                    node=node,
                    score=round(combined, 4),
                    semantic_score=round(sem_score, 4),
                    temporal_confidence=temp_conf,
                    provenance_summary=prov,
                )
            )

        results.sort(key=lambda r: r.score, reverse=True)
        return results[:top_k]
