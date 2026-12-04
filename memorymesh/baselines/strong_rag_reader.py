"""Strong RAG + Reader baseline: retrieves top-5 timestamped chunks and synthesizes answer via LLM router (or temporal reader fallback)."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any, Optional

from memorymesh.baselines.strong_rag import StrongRAGSystem
from memorymesh.config import DEFAULT_SOURCE_RELIABILITY, LLM_ROUTER_CACHE_PATH, SOURCE_RELIABILITY
from memorymesh.llm_router import FreeLLMRouter
from memorymesh.schema import parse_iso


class StrongRAGReaderSystem(StrongRAGSystem):
    name = "strong_rag_reader"

    def __init__(
        self,
        db_path: Optional[Path] = None,
        cache_path: Path | str = LLM_ROUTER_CACHE_PATH,
        use_live_api: bool = True,
    ):
        super().__init__(db_path=db_path)
        self.use_live_api = use_live_api
        self.router = FreeLLMRouter(cache_path=cache_path)

    def _heuristic_reader(
        self,
        question: dict[str, Any],
        hits: list[dict[str, Any]],
    ) -> tuple[str, str, list[str]]:
        """Offline fallback reader: respects as_of/context filters over top-5 chunks and picks best timestamped/reliable hit."""
        as_of = question.get("as_of")
        ctx = question.get("context")
        q_text = question["question"]
        q_lower = q_text.lower()

        filtered = list(hits)
        if as_of:
            ref_dt = parse_iso(as_of)
            filtered = [h for h in filtered if parse_iso(h["timestamp"]) <= ref_dt]
        if ctx:
            ctx_matches = [h for h in filtered if h.get("context") == ctx or ctx.lower() in h["text"].lower()]
            if ctx_matches:
                filtered = ctx_matches

        # Check explicit entity match on top chunks to avoid false answers when nothing matches
        q_entities = re.findall(r"\b[A-Z][a-z]+[A-Z][A-Za-z0-9]*\b", re.split(r"\b(?:despite|ignoring)\b", q_text, maxsplit=1, flags=re.IGNORECASE)[0])
        if q_entities:
            ent_hits = [h for h in filtered if any(e.lower() in h["text"].lower() for e in q_entities)]
            filtered = ent_hits

        if not filtered:
            return "unknown: no matching timestamped context chunk in top-5.", "unknown", []

        # Prefer authoritative reliable source, then newest valid timestamp (with low threshold ignoring slack rumors if official exists)
        def _rank_key(h: dict[str, Any]) -> tuple[int, float, str, float]:
            rel = SOURCE_RELIABILITY.get(h["source"], DEFAULT_SOURCE_RELIABILITY)
            tier = 1 if rel >= 0.70 else 0
            return (tier, float(h["score"]), h["timestamp"], rel)

        best = max(filtered, key=_rank_key)
        return best["text"], "current", [best["source"]]

    def answer(self, question: dict[str, Any]) -> dict[str, Any]:
        t0 = time.perf_counter()
        hits = self.retrieve(
            question["question"],
            as_of=question.get("as_of"),
            context=question.get("context"),
            top_k=5,
        )
        ans_text = ""
        status = "unknown"
        sources: list[str] = []

        if self.use_live_api and hits:
            snippets = "\n".join(
                f"[{i + 1}] ({h['timestamp']} | source={h['source']}) {h['text']}"
                for i, h in enumerate(hits)
            )
            prompt = (
                "Answer the question strictly from the retrieved timestamped snippets below.\n"
                "Rules: respect `as_of` cutoff if provided, prefer newer authoritative snippets on updates, "
                "report 'disputed' if peer reliable sources directly conflict, and return 'unknown' if no snippet answers it.\n"
                'Return ONLY JSON: {"answer": str, "status": "current"|"disputed"|"unknown", "sources": [str]}.\n\n'
                f"Question: {question['question']}\n"
                f"as_of: {question.get('as_of')}\n"
                f"context: {question.get('context')}\n\n"
                f"Top-5 Snippets:\n{snippets}"
            )
            r_out = self.router.complete_json(prompt=prompt, task="rag_reader")
            if r_out.get("ok") and isinstance(r_out.get("data"), dict):
                data = r_out["data"]
                ans_text = str(data.get("answer", "")).strip()
                status = str(data.get("status", "current")).strip().lower()
                raw_srcs = data.get("sources") or []
                sources = [str(s) for s in raw_srcs] if isinstance(raw_srcs, list) else []

        if not ans_text:
            ans_text, status, sources = self._heuristic_reader(question, hits)

        latency = (time.perf_counter() - t0) * 1000.0
        return {
            "answer_text": ans_text,
            "status": status if status in {"current", "disputed", "unknown"} else "current",
            "confidence": float(hits[0]["score"]) if hits else 0.0,
            "sources": sources,
            "retrieved": hits,
            "latency_ms": round(latency, 3),
        }
