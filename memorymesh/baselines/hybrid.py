"""Hybrid RAG baseline: BM25 + persisted embeddings merged with Reciprocal Rank Fusion (RRF)."""

from __future__ import annotations

import tempfile
import time
from pathlib import Path
from typing import Any, Optional

import numpy as np
from rank_bm25 import BM25Okapi

from eval.harness import EvalSystem
from memorymesh.baselines.bm25 import tokenize_bm25
from memorymesh.retrieval.embedding_store import PersistentEmbeddingStore
from memorymesh.schema import MemoryStore


def reciprocal_rank_fusion(
    ranked_lists: list[list[str]],
    k: int = 60,
) -> dict[str, float]:
    scores: dict[str, float] = {}
    for rlist in ranked_lists:
        for rank, doc_id in enumerate(rlist, start=1):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
    return scores


class HybridRAGSystem(EvalSystem):
    name = "hybrid_rag"

    def __init__(self, db_path: Optional[Path] = None, rrf_k: int = 60):
        self._tmpdir = tempfile.TemporaryDirectory() if db_path is None else None
        path = db_path or (Path(self._tmpdir.name) / "hybrid_rag.db")
        self._store = MemoryStore(path)
        self._emb = PersistentEmbeddingStore(self._store.conn, self._store._lock)
        self.rrf_k = rrf_k
        self.docs: list[dict[str, Any]] = []
        self._doc_by_id: dict[str, dict[str, Any]] = {}
        self._doc_vecs: dict[str, Optional[np.ndarray]] = {}
        self._bm25: Optional[BM25Okapi] = None

    def ingest(
        self,
        messages: list[dict[str, Any]],
        constraints: Optional[list[dict[str, Any]]] = None,
    ) -> dict[str, Any]:
        self.docs = [
            {
                "id": m.get("id", f"doc_{i}"),
                "text": m["text"],
                "source": m["source"],
                "timestamp": m["timestamp"],
            }
            for i, m in enumerate(messages)
        ]
        self._doc_by_id = {d["id"]: d for d in self.docs}
        self._doc_vecs = self._emb.encode_many([(f"doc:{d['id']}", d["text"]) for d in self.docs])
        corpus = [tokenize_bm25(d["text"]) for d in self.docs]
        self._bm25 = BM25Okapi(corpus) if corpus else None
        return {"claims": [[] for _ in messages], "decisions": ["APPEND" for _ in messages]}

    def retrieve(
        self,
        query: str,
        as_of: Optional[str] = None,
        context: Optional[str] = None,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        if not self.docs:
            return []

        # BM25 ranking
        bm25_scores = self._bm25.get_scores(tokenize_bm25(query)) if self._bm25 else [0.0] * len(self.docs)
        bm25_order = [
            self.docs[i]["id"]
            for i in sorted(range(len(self.docs)), key=lambda i: bm25_scores[i], reverse=True)
        ]

        # Vector ranking
        q_vec = self._emb.encode(query)
        vec_pairs = []
        for d in self.docs:
            dv = self._doc_vecs.get(f"doc:{d['id']}")
            sim = float(np.dot(q_vec, dv)) if (q_vec is not None and dv is not None) else 0.0
            vec_pairs.append((d["id"], sim))
        vec_pairs.sort(key=lambda x: x[1], reverse=True)
        vec_order = [doc_id for doc_id, _ in vec_pairs]

        fused = reciprocal_rank_fusion([bm25_order, vec_order], k=self.rrf_k)
        top_ids = sorted(fused.keys(), key=lambda did: fused[did], reverse=True)[:top_k]
        return [
            {
                "id": did,
                "text": self._doc_by_id[did]["text"],
                "source": self._doc_by_id[did]["source"],
                "timestamp": self._doc_by_id[did]["timestamp"],
                "score": round(fused[did], 6),
                "status": "current",
            }
            for did in top_ids
        ]

    def answer(self, question: dict[str, Any]) -> dict[str, Any]:
        t0 = time.perf_counter()
        hits = self.retrieve(question["question"], top_k=5)
        latency = (time.perf_counter() - t0) * 1000.0
        top = hits[0] if hits else None
        return {
            "answer_text": top["text"] if top else "",
            "status": "current",
            "confidence": float(top["score"]) if top else 0.0,
            "sources": [top["source"]] if top else [],
            "retrieved": hits,
            "latency_ms": round(latency, 3),
        }

    def close(self) -> None:
        self._store.close()
        if self._tmpdir is not None:
            self._tmpdir.cleanup()
