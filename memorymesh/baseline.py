"""Day 4: Naive append-only RAG baseline for apples-to-apples evaluation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from memorymesh.normalizer import EntityNormalizer


@dataclass
class BaselineDoc:
    id: str
    text: str
    source: str
    timestamp: str


class NaiveRAGBaseline:
    """Append-only memory with plain semantic similarity retrieval (no conflict resolution or time travel)."""

    def __init__(self, normalizer: EntityNormalizer):
        self.normalizer = normalizer
        self.docs: list[BaselineDoc] = []

    def index_messages(self, messages: list[dict[str, Any]]) -> None:
        self.docs = [
            BaselineDoc(
                id=m.get("id", f"msg_{i}"),
                text=m["text"],
                source=m["source"],
                timestamp=m["timestamp"],
            )
            for i, m in enumerate(messages)
        ]

    def retrieve(self, query: str, top_k: int = 3) -> list[tuple[BaselineDoc, float]]:
        scored: list[tuple[BaselineDoc, float]] = []
        for doc in self.docs:
            sim = self.normalizer.cosine_similarity(query, doc.text)
            scored.append((doc, round(sim, 4)))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]
