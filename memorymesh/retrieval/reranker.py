"""Hosted Jina reranker with a deterministic neutral fallback."""

from __future__ import annotations

from typing import Sequence

import os

import httpx


class CrossEncoderReranker:
    """Reranks (query, text) candidate pairs locally using ms-marco-MiniLM-L-6-v2."""

    def __init__(self):
        self._model = None  # No local cross-encoder in the API-only build.
        self.model_name = os.getenv("JINA_RERANK_MODEL", "jina-reranker-v2-base-multilingual").strip()

    def score_pairs(self, query: str, texts: Sequence[str]) -> list[float]:
        if not texts:
            return []
        key = os.getenv("JINA_API_KEY", "").strip()
        if not key:
            return [0.5 for _ in texts]
        try:
            response = httpx.post(
                "https://api.jina.ai/v1/rerank",
                headers={"Authorization": f"Bearer {key}"},
                json={"model": self.model_name, "query": query, "documents": list(texts), "top_n": len(texts)},
                timeout=20.0,
            )
            response.raise_for_status()
            scores = [0.0] * len(texts)
            for item in response.json().get("results", []):
                scores[int(item["index"])] = float(item["relevance_score"])
            return scores
        except (httpx.HTTPError, KeyError, TypeError, ValueError, IndexError):
            return [0.5 for _ in texts]
