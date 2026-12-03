"""Persisted SQLite embedding store + shared local SentenceTransformer encoder."""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path
from typing import Optional

import numpy as np

from memorymesh.config import EMBEDDING_MODEL


class PersistentEmbeddingStore:
    """Caches normalized float32 embeddings in SQLite keyed by text hash."""

    def __init__(self, conn: sqlite3.Connection, lock, model_name: str = EMBEDDING_MODEL):
        self.conn = conn
        self._lock = lock
        self.model_name = model_name
        self._model = None
        self._model_failed = False
        self._mem_cache: dict[str, np.ndarray] = {}

    def _get_model(self):
        if self._model is None and not self._model_failed:
            try:
                from sentence_transformers import SentenceTransformer

                try:
                    self._model = SentenceTransformer(self.model_name, local_files_only=True)
                except Exception:
                    self._model = SentenceTransformer(self.model_name)
            except Exception:
                self._model_failed = True
        return self._model

    @staticmethod
    def _hash_text(text: str) -> str:
        return hashlib.sha256(text.strip().encode("utf-8")).hexdigest()[:24]

    def encode(self, text: str, key: Optional[str] = None) -> Optional[np.ndarray]:
        th = self._hash_text(text)
        cache_key = key or f"txt:{th}"
        if cache_key in self._mem_cache:
            return self._mem_cache[cache_key]

        with self._lock:
            row = self.conn.execute(
                "SELECT text_hash, dim, vector FROM embeddings_cache WHERE key = ?",
                (cache_key,),
            ).fetchone()
            if row and row["text_hash"] == th:
                arr = np.frombuffer(row["vector"], dtype=np.float32).copy()
                self._mem_cache[cache_key] = arr
                return arr

        model = self._get_model()
        if model is None:
            return None

        vec = np.asarray(model.encode(text, normalize_embeddings=True), dtype=np.float32)
        with self._lock:
            self.conn.execute(
                "INSERT OR REPLACE INTO embeddings_cache (key, text_hash, dim, vector) VALUES (?, ?, ?, ?)",
                (cache_key, th, int(vec.shape[0]), vec.tobytes()),
            )
            self.conn.commit()
        self._mem_cache[cache_key] = vec
        return vec

    def encode_many(self, items: list[tuple[str, str]]) -> dict[str, Optional[np.ndarray]]:
        """Encode (key, text) pairs, batching uncached texts for speed."""
        out: dict[str, Optional[np.ndarray]] = {}
        missing: list[tuple[str, str, str]] = []

        for key, text in items:
            th = self._hash_text(text)
            if key in self._mem_cache:
                out[key] = self._mem_cache[key]
                continue
            with self._lock:
                row = self.conn.execute(
                    "SELECT text_hash, vector FROM embeddings_cache WHERE key = ?",
                    (key,),
                ).fetchone()
                if row and row["text_hash"] == th:
                    arr = np.frombuffer(row["vector"], dtype=np.float32).copy()
                    self._mem_cache[key] = arr
                    out[key] = arr
                    continue
            missing.append((key, text, th))

        if missing:
            model = self._get_model()
            if model is None:
                for key, _, _ in missing:
                    out[key] = None
            else:
                vecs = model.encode([t for _, t, _ in missing], normalize_embeddings=True)
                with self._lock:
                    for (key, _, th), raw_v in zip(missing, vecs):
                        arr = np.asarray(raw_v, dtype=np.float32)
                        self.conn.execute(
                            "INSERT OR REPLACE INTO embeddings_cache (key, text_hash, dim, vector) VALUES (?, ?, ?, ?)",
                            (key, th, int(arr.shape[0]), arr.tobytes()),
                        )
                        self._mem_cache[key] = arr
                        out[key] = arr
                    self.conn.commit()
        return out

    def cosine_similarity(self, a: str, b: str) -> Optional[float]:
        va = self.encode(a)
        vb = self.encode(b)
        if va is None or vb is None:
            return None
        return float(np.dot(va, vb))
