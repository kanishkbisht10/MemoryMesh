"""BM25-only baseline using rank_bm25."""

from __future__ import annotations

import re
import time
from typing import Any, Optional

from rank_bm25 import BM25Okapi

from eval.harness import EvalSystem


def tokenize_bm25(text: str) -> list[str]:
    return re.findall(r"[a-z0-9._-]+", text.lower())


class BM25System(EvalSystem):
    name = "bm25"

    def __init__(self):
        self.docs: list[dict[str, Any]] = []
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
        if not self._bm25 or not self.docs:
            return []
        scores = self._bm25.get_scores(tokenize_bm25(query))
        indexed = sorted(
            [(self.docs[i], float(scores[i])) for i in range(len(self.docs))],
            key=lambda x: x[1],
            reverse=True,
        )
        return [
            {
                "id": d["id"],
                "text": d["text"],
                "source": d["source"],
                "timestamp": d["timestamp"],
                "score": round(sc, 4),
                "status": "current",
            }
            for d, sc in indexed[:top_k]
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
