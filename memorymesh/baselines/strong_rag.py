"""Strong RAG baseline: Hybrid RRF -> Cross-Encoder Reranker -> Recency & Reliability Boost."""

from __future__ import annotations

import math
import time
from pathlib import Path
from typing import Any, Optional

from memorymesh.baselines.hybrid import HybridRAGSystem
from memorymesh.config import SOURCE_RELIABILITY, DEFAULT_SOURCE_RELIABILITY
from memorymesh.schema import parse_iso

RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"


class StrongRAGSystem(HybridRAGSystem):
    name = "strong_rag"

    def __init__(
        self,
        db_path: Optional[Path] = None,
        reranker_model: str = RERANKER_MODEL,
        candidate_pool: int = 30,
        recency_weight: float = 0.25,
    ):
        super().__init__(db_path=db_path)
        self.reranker_model = reranker_model
        self.candidate_pool = candidate_pool
        self.recency_weight = recency_weight
        self._reranker = None
        self._reranker_failed = False
        self._max_dt = None

    def _get_reranker(self):
        if self._reranker is None and not self._reranker_failed:
            try:
                from sentence_transformers import CrossEncoder

                try:
                    self._reranker = CrossEncoder(self.reranker_model, local_files_only=True)
                except Exception:
                    self._reranker = CrossEncoder(self.reranker_model)
            except Exception:
                self._reranker_failed = True
        return self._reranker

    def ingest(
        self,
        messages: list[dict[str, Any]],
        constraints: Optional[list[dict[str, Any]]] = None,
    ) -> dict[str, Any]:
        res = super().ingest(messages, constraints=constraints)
        if self.docs:
            self._max_dt = max(parse_iso(d["timestamp"]) for d in self.docs)
        return res

    @staticmethod
    def _sigmoid(x: float) -> float:
        return 1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, x))))

    def retrieve(
        self,
        query: str,
        as_of: Optional[str] = None,
        context: Optional[str] = None,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        pool = super().retrieve(query=query, as_of=as_of, context=context, top_k=self.candidate_pool)
        if not pool:
            return []

        reranker = self._get_reranker()
        if reranker is not None:
            pairs = [(query, d["text"]) for d in pool]
            raw_scores = reranker.predict(pairs)
            ce_probs = [self._sigmoid(float(s)) for s in raw_scores]
        else:
            ce_probs = [min(1.0, d["score"] * 20.0) for d in pool]

        ref_dt = parse_iso(as_of) if as_of else self._max_dt
        rescored: list[tuple[dict[str, Any], float]] = []
        for idx, d in enumerate(pool):
            doc_dt = parse_iso(d["timestamp"])
            if ref_dt is not None and doc_dt <= ref_dt:
                days_old = max(0.0, (ref_dt - doc_dt).total_seconds() / 86400.0)
                recency = math.exp(-days_old / 90.0)
            elif ref_dt is not None and doc_dt > ref_dt:
                recency = 0.05  # Penalize future docs relative to as_of query
            else:
                recency = 0.5
            rel = SOURCE_RELIABILITY.get(d["source"], DEFAULT_SOURCE_RELIABILITY)
            combined = (1.0 - self.recency_weight) * ce_probs[idx] + self.recency_weight * (0.7 * recency + 0.3 * rel)
            item = dict(d)
            item["score"] = round(combined, 4)
            rescored.append((item, combined))

        rescored.sort(key=lambda x: x[1], reverse=True)
        return [item for item, _ in rescored[:top_k]]

    def answer(self, question: dict[str, Any]) -> dict[str, Any]:
        t0 = time.perf_counter()
        hits = self.retrieve(
            question["question"],
            as_of=question.get("as_of"),
            context=question.get("context"),
            top_k=5,
        )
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
