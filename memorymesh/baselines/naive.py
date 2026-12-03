"""Naive cosine-similarity RAG baseline wrapped as EvalSystem with persisted embeddings."""

from __future__ import annotations

import tempfile
import time
from pathlib import Path
from typing import Any, Optional

import numpy as np

from eval.harness import EvalSystem
from memorymesh.retrieval.embedding_store import PersistentEmbeddingStore
from memorymesh.schema import MemoryStore


class NaiveRAGBaselineSystem(EvalSystem):
    name = "naive_rag"

    def __init__(self, db_path: Optional[Path] = None):
        self._tmpdir = tempfile.TemporaryDirectory() if db_path is None else None
        path = db_path or (Path(self._tmpdir.name) / "naive_rag.db")
        self._store = MemoryStore(path)
        self._emb = PersistentEmbeddingStore(self._store.conn, self._store._lock)
        self.docs: list[dict[str, Any]] = []
        self._doc_vecs: dict[str, Optional[np.ndarray]] = {}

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
        self._doc_vecs = self._emb.encode_many(
            [(f"doc:{d['id']}", d["text"]) for d in self.docs]
        )
        return {"claims": [[] for _ in messages], "decisions": ["APPEND" for _ in messages]}

    def retrieve(
        self,
        query: str,
        as_of: Optional[str] = None,
        context: Optional[str] = None,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        q_vec = self._emb.encode(query)
        scored: list[tuple[dict[str, Any], float]] = []
        for d in self.docs:
            dv = self._doc_vecs.get(f"doc:{d['id']}")
            sim = float(np.dot(q_vec, dv)) if (q_vec is not None and dv is not None) else 0.0
            scored.append((d, round(sim, 4)))
        scored.sort(key=lambda x: x[1], reverse=True)
        return [
            {
                "id": d["id"],
                "text": d["text"],
                "source": d["source"],
                "timestamp": d["timestamp"],
                "score": sim,
                "status": "current",
            }
            for d, sim in scored[:top_k]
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
