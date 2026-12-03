"""Day 4: Benchmark evaluator comparing MemoryMesh vs Naive Append-Only RAG on 30 test questions."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from memorymesh.baseline import NaiveRAGBaseline
from memorymesh.config import EVAL_RESULTS_PATH, QUESTIONS_PATH
from memorymesh.pipeline import MemoryMeshPipeline
from memorymesh.retriever import MemoryRetriever


def _normalize_answer(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _contains_term(text: str, term: str) -> bool:
    norm_text = _normalize_answer(text)
    norm_term = _normalize_answer(term)
    pattern = r"(?<![a-z0-9.])" + re.escape(norm_term) + r"(?![a-z0-9.])"
    return bool(re.search(pattern, norm_text))


def check_answer_match(
    predicted_text: str,
    expected_keywords: list[str],
    forbidden_keywords: list[str] | None = None,
) -> bool:
    if not all(_contains_term(predicted_text, kw) for kw in expected_keywords):
        return False
    if forbidden_keywords:
        for bad in forbidden_keywords:
            if _contains_term(predicted_text, bad):
                return False
    return True


def run_benchmark(
    pipeline: MemoryMeshPipeline,
    messages: list[dict[str, Any]],
    questions_path: Path | str = QUESTIONS_PATH,
    save_path: Path | str | None = EVAL_RESULTS_PATH,
) -> dict[str, Any]:
    questions = json.loads(Path(questions_path).read_text(encoding="utf-8"))

    retriever = MemoryRetriever(pipeline.store, pipeline.normalizer)
    baseline = NaiveRAGBaseline(pipeline.normalizer)
    baseline.index_messages(messages)

    rows: list[dict[str, Any]] = []
    mm_correct = 0
    rag_correct = 0
    by_category: dict[str, dict[str, int]] = {}

    for q in questions:
        cat = q["category"]
        by_category.setdefault(cat, {"total": 0, "memorymesh": 0, "naive_rag": 0})
        by_category[cat]["total"] += 1

        # MemoryMesh query: evaluate top-1 retrieved answer (or top-2 if disputed question)
        allow_disputed = q.get("expect_disputed", False)
        mm_hits = retriever.retrieve(
            query=q["question"],
            as_of=q.get("as_of"),
            context=q.get("context"),
            top_k=2 if allow_disputed else 1,
            include_disputed=True,
        )
        if allow_disputed:
            mm_answer = " | ".join(
                f"{h.node.subject} {h.node.attribute}: {h.node.value} ({h.node.status})"
                for h in mm_hits
            )
            mm_ok = (
                len(mm_hits) >= 2
                and any(h.node.status == "disputed" for h in mm_hits)
                and check_answer_match(mm_answer, q["expected_keywords"], q.get("forbidden_keywords"))
            )
        elif q.get("expect_needs_review"):
            # Check flagged dependent memory
            flagged = [m for m in pipeline.store.list_memories() if m.needs_review]
            mm_answer = " | ".join(
                f"{m.subject} {m.attribute}={m.value} needs_review={m.needs_review}"
                for m in flagged
            )
            mm_ok = bool(flagged) and check_answer_match(
                mm_answer, q["expected_keywords"], q.get("forbidden_keywords")
            )
        else:
            mm_answer = (
                f"{mm_hits[0].node.subject} {mm_hits[0].node.attribute}: {mm_hits[0].node.value} "
                f"[{mm_hits[0].node.context}]"
                if mm_hits
                else ""
            )
            mm_ok = bool(mm_hits) and check_answer_match(
                mm_answer, q["expected_keywords"], q.get("forbidden_keywords")
            )

        # Baseline RAG: top-1 retrieved raw message (append-only has no time travel, status, or conflict filter)
        rag_hits = baseline.retrieve(q["question"], top_k=1)
        rag_answer = rag_hits[0][0].text if rag_hits else ""
        rag_ok = (
            not q.get("expect_disputed")
            and not q.get("expect_needs_review")
            and bool(rag_hits)
            and check_answer_match(rag_answer, q["expected_keywords"], q.get("forbidden_keywords"))
        )

        if mm_ok:
            mm_correct += 1
            by_category[cat]["memorymesh"] += 1
        if rag_ok:
            rag_correct += 1
            by_category[cat]["naive_rag"] += 1

        rows.append(
            {
                "id": q["id"],
                "category": cat,
                "question": q["question"],
                "as_of": q.get("as_of") or "current",
                "expected": ", ".join(q["expected_keywords"]),
                "memorymesh_answer": mm_answer,
                "memorymesh_correct": mm_ok,
                "naive_rag_answer": rag_answer,
                "naive_rag_correct": rag_ok,
            }
        )

    total = len(questions)
    summary = {
        "total": total,
        "memorymesh_correct": mm_correct,
        "memorymesh_accuracy": round(mm_correct / total * 100, 1) if total else 0.0,
        "naive_rag_correct": rag_correct,
        "naive_rag_accuracy": round(rag_correct / total * 100, 1) if total else 0.0,
        "by_category": by_category,
        "details": rows,
    }
    if save_path:
        Path(save_path).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
