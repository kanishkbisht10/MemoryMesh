"""Phase 3: Hybrid BM25 + Persisted Embedding RRF + Cross-Encoder Reranking for MemoryMesh."""

from __future__ import annotations

import re
from typing import Any, Optional, Sequence

import numpy as np
from rank_bm25 import BM25Okapi

from memorymesh.retrieval.embedding_store import PersistentEmbeddingStore
from memorymesh.retrieval.reranker import CrossEncoderReranker


def tokenize_bm25(text: str) -> list[str]:
    return re.findall(r"[a-z0-9._-]+", text.lower())


def rrf_fuse(ranked_lists: list[list[str]], k: int = 60) -> dict[str, float]:
    scores: dict[str, float] = {}
    for rlist in ranked_lists:
        for rank, item_id in enumerate(rlist, start=1):
            scores[item_id] = scores.get(item_id, 0.0) + 1.0 / (k + rank)
    return scores


class HybridRetrieverCore:
    """Combines BM25, persisted embeddings, RRF, and optional cross-encoder reranking."""

    def __init__(self, embedding_store: PersistentEmbeddingStore, rrf_k: int = 60):
        self.embedding_store = embedding_store
        self.rrf_k = rrf_k
        self.reranker = CrossEncoderReranker()

    def rank(
        self,
        query: str,
        candidates: Sequence[tuple[str, str]],
        mode: str = "hybrid_rerank",
        pool_size: int = 30,
    ) -> dict[str, dict[str, float]]:
        """Return {item_id: {'base_score': float, 'vector': float, 'bm25': float, 'rerank': float}}."""
        if not candidates:
            return {}

        id_list = [cid for cid, _ in candidates]
        texts = [txt for _, txt in candidates]
        id_to_text = dict(candidates)

        # BM25 scores
        bm25_scores: dict[str, float] = {cid: 0.0 for cid in id_list}
        if mode in {"bm25", "hybrid", "hybrid_rerank"}:
            tokenized = [tokenize_bm25(t) for t in texts]
            bm25 = BM25Okapi(tokenized)
            raw_b = bm25.get_scores(tokenize_bm25(query))
            max_b = max(float(max(raw_b)) if len(raw_b) else 0.0, 1e-6)
            for cid, sc in zip(id_list, raw_b):
                bm25_scores[cid] = float(sc) / max_b if max_b > 0 else 0.0

        # Vector scores (persisted in SQLite)
        vec_scores: dict[str, float] = {cid: 0.0 for cid in id_list}
        if mode in {"vector", "hybrid", "hybrid_rerank"}:
            q_vec = self.embedding_store.encode(query)
            doc_vecs = self.embedding_store.encode_many([(f"node:{cid}", txt) for cid, txt in candidates])
            for cid in id_list:
                dv = doc_vecs.get(f"node:{cid}")
                if q_vec is not None and dv is not None:
                    vec_scores[cid] = max(0.0, float(np.dot(q_vec, dv)))

        if mode == "vector":
            return {
                cid: {"base_score": vec_scores[cid], "vector": vec_scores[cid], "bm25": 0.0, "rerank": 0.0}
                for cid in id_list
            }

        if mode == "bm25":
            return {
                cid: {"base_score": bm25_scores[cid], "vector": 0.0, "bm25": bm25_scores[cid], "rerank": 0.0}
                for cid in id_list
            }

        bm25_order = sorted(id_list, key=lambda cid: bm25_scores[cid], reverse=True)
        vec_order = sorted(id_list, key=lambda cid: vec_scores[cid], reverse=True)
        fused = rrf_fuse([bm25_order, vec_order], k=self.rrf_k)
        max_rrf = max(fused.values()) if fused else 1.0
        norm_rrf = {cid: fused[cid] / max_rrf for cid in id_list}

        if mode == "hybrid":
            return {
                cid: {"base_score": norm_rrf[cid], "vector": vec_scores[cid], "bm25": bm25_scores[cid], "rerank": 0.0}
                for cid in id_list
            }

        # hybrid_rerank: cross-encoder reranks top pool_size
        pool_ids = sorted(id_list, key=lambda cid: norm_rrf[cid], reverse=True)[:pool_size]
        ce_scores = self.reranker.score_pairs(query, [id_to_text[cid] for cid in pool_ids])
        ce_map = dict(zip(pool_ids, ce_scores))

        out: dict[str, dict[str, float]] = {}
        for cid in id_list:
            ce = ce_map.get(cid, 0.0)
            base = (0.55 * ce + 0.45 * norm_rrf[cid]) if cid in ce_map else (0.35 * norm_rrf[cid])
            out[cid] = {
                "base_score": base,
                "vector": vec_scores[cid],
                "bm25": bm25_scores[cid],
                "rerank": ce,
            }
        return out
