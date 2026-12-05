"""Persisted SQLite cache backed by Jina's hosted embedding API."""

from __future__ import annotations

import hashlib
import os
import sqlite3
from pathlib import Path
from typing import Optional

import numpy as np
import httpx

class PersistentEmbeddingStore:
    """Caches normalized float32 embeddings in SQLite keyed by text hash."""

    def __init__(self, conn: sqlite3.Connection, lock, model_name: str = "jina-embeddings-v3"):
        self.conn = conn
        self._lock = lock
        self.model_name = os.getenv("JINA_EMBEDDING_MODEL", "jina-embeddings-v3").strip()
        self._model = None  # Compatibility marker: local models are never loaded.
        self._mem_cache: dict[str, np.ndarray] = {}

    def _embed_remote(self, texts: list[str]) -> list[Optional[np.ndarray]]:
        key = os.getenv("JINA_API_KEY", "").strip()
        if not key:
            return [None] * len(texts)
        payload = {"model": self.model_name, "input": texts, "task": "retrieval.passage"}
        try:
            response = httpx.post(
                "https://api.jina.ai/v1/embeddings",
                headers={"Authorization": f"Bearer {key}"}, json=payload, timeout=20.0,
            )
            response.raise_for_status()
            return [np.asarray(item["embedding"], dtype=np.float32) for item in response.json().get("data", [])]
        except Exception:
            return [None] * len(texts)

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

        vec = self._embed_remote([text])[0]
        if vec is None:
            return None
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
            vecs = self._embed_remote([text for _, text, _ in missing])
            if not any(vec is not None for vec in vecs):
                for key, _, _ in missing:
                    out[key] = None
            else:
                with self._lock:
                    for (key, _, th), raw_v in zip(missing, vecs):
                        if raw_v is None:
                            out[key] = None
                            continue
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
