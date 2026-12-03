"""Phase 3: Local cross-encoder reranker (ms-marco-MiniLM-L-6-v2)."""

from __future__ import annotations

import math
from typing import Sequence

from memorymesh.config import RERANKER_MODEL


class CrossEncoderReranker:
    """Reranks (query, text) candidate pairs locally using ms-marco-MiniLM-L-6-v2."""

    def __init__(self, model_name: str = RERANKER_MODEL):
        self.model_name = model_name
        self._model = None
        self._failed = False

    def _get_model(self):
        if self._model is None and not self._failed:
            try:
                from sentence_transformers import CrossEncoder

                try:
                    self._model = CrossEncoder(self.model_name, local_files_only=True)
                except Exception:
                    self._model = CrossEncoder(self.model_name)
            except Exception:
                self._failed = True
        return self._model

    @staticmethod
    def _sigmoid(x: float) -> float:
        return 1.0 / (1.0 + math.exp(-max(-20.0, min(20.0, x))))

    def score_pairs(self, query: str, texts: Sequence[str]) -> list[float]:
        if not texts:
            return []
        model = self._get_model()
        if model is None:
            return [0.5 for _ in texts]
        raw = model.predict([(query, t) for t in texts])
        return [self._sigmoid(float(s)) for s in raw]
