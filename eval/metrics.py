"""Phase 0 & Phase 5: Standardized evaluation metrics for MemoryMesh v3."""

from __future__ import annotations

import hashlib
import json
import os
import re
import statistics
import urllib.request
from pathlib import Path
from typing import Any, Optional


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def contains_term(text: str, term: str) -> bool:
    norm_text = normalize_text(text)
    norm_term = normalize_text(term)
    if not norm_term:
        return True
    # Reject adjacent alphanumerics or dotted sub-versions (e.g. '3.1' vs '3.12' or '3.1.2'),
    # while allowing sentence-ending periods (e.g. 'updated to 5671.' or 'Python 3.11.').
    pattern = r"(?<![a-z0-9.])" + re.escape(norm_term) + r"(?![a-z0-9]|\.\d)"
    return bool(re.search(pattern, norm_text))


def wilson_ci_95(correct: int, total: int) -> tuple[float, float]:
    """95% Wilson score confidence interval (lower, upper) as proportions in [0, 1]."""
    if total <= 0:
        return (0.0, 0.0)
    z = 1.959963984540054
    p = correct / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half = (z * ((p * (1.0 - p) + (z * z) / (4.0 * total)) / total) ** 0.5) / denom
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


def check_qa_match(
    predicted_text: str,
    expected_keywords: list[str],
    forbidden_keywords: Optional[list[str]] = None,
    gold_type: str = "value",
    predicted_status: str = "current",
) -> tuple[bool, bool, bool]:
    """Return (qa_correct, abstention_correct, is_stale).

    - For `gold_type == 'unknown'`: system must explicitly report `unknown` (or abstain).
    - For `gold_type == 'disputed'`: system must explicitly mark `disputed` and include expected sides.
    - For `gold_type == 'value'`: all `expected_keywords` must match and no `forbidden_keywords` may appear.
    """
    if gold_type == "unknown":
        abstained = predicted_status == "unknown" or contains_term(predicted_text, "unknown") or "no information" in normalize_text(predicted_text)
        return abstained, abstained, False

    if gold_type == "disputed":
        marked_disputed = predicted_status == "disputed" or contains_term(predicted_text, "disputed")
        kw_ok = all(contains_term(predicted_text, kw) for kw in expected_keywords)
        bad_ok = not any(contains_term(predicted_text, bad) for bad in (forbidden_keywords or []))
        ok = marked_disputed and kw_ok and bad_ok
        return ok, marked_disputed, False

    # gold_type == "value"
    if not predicted_text.strip() or predicted_status == "unknown":
        return False, False, False

    has_expected = all(contains_term(predicted_text, kw) for kw in expected_keywords)
    has_forbidden = any(contains_term(predicted_text, bad) for bad in (forbidden_keywords or []))
    is_stale = has_forbidden and not has_expected
    return (has_expected and not has_forbidden), True, is_stale


def _claim_key(c: dict[str, Any]) -> tuple[str, str, str, str]:
    return (
        normalize_text(str(c.get("subject", ""))),
        normalize_text(str(c.get("attribute", "")).replace(" ", "_")),
        normalize_text(str(c.get("value", ""))),
        normalize_text(str(c.get("context", "global"))),
    )


def compute_extraction_f1(
    predicted_claims_per_msg: list[list[dict[str, Any]]],
    gold_claims_per_msg: list[list[dict[str, Any]]],
) -> dict[str, float]:
    tp = 0
    fp = 0
    fn = 0
    for pred_list, gold_list in zip(predicted_claims_per_msg, gold_claims_per_msg):
        pred_set = {_claim_key(c) for c in pred_list}
        gold_set = {_claim_key(c) for c in gold_list}
        tp += len(pred_set & gold_set)
        fp += len(pred_set - gold_set)
        fn += len(gold_set - pred_set)

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "tp": tp,
        "fp": fp,
        "fn": fn,
    }


def compute_decision_accuracy(
    predicted_decisions: list[str],
    gold_decisions: list[str],
) -> dict[str, Any]:
    if not gold_decisions:
        return {"total": 0, "correct": 0, "accuracy": None}
    correct = sum(1 for p, g in zip(predicted_decisions, gold_decisions) if p == g)
    total = len(gold_decisions)
    return {
        "total": total,
        "correct": correct,
        "accuracy": round(correct / total, 4),
    }


def compute_retrieval_metrics(
    retrieved_lists: list[list[dict[str, Any]]],
    questions: list[dict[str, Any]],
) -> dict[str, float]:
    """Compute hit@1, hit@3, hit@5, and MRR across questions with answerable gold facts."""
    eval_pairs = [
        (hits, q)
        for hits, q in zip(retrieved_lists, questions)
        if q.get("gold_type", "value") != "unknown" and not q.get("expect_needs_review")
    ]
    if not eval_pairs:
        return {"total": 0, "hit@1": 0.0, "hit@3": 0.0, "hit@5": 0.0, "mrr": 0.0}

    h1 = h3 = h5 = 0
    rr_sum = 0.0
    for hits, q in eval_pairs:
        exp = q.get("expected_keywords", [])
        forb = q.get("forbidden_keywords", [])
        first_rank = None
        for idx, item in enumerate(hits[:5], start=1):
            blob = item.get("text") or f"{item.get('subject', '')} {item.get('attribute', '')} {item.get('value', '')} {item.get('status', '')} {item.get('context', '')}"
            if all(contains_term(blob, kw) for kw in exp) and not any(contains_term(blob, b) for b in forb):
                first_rank = idx
                break
        if first_rank is not None:
            rr_sum += 1.0 / first_rank
            if first_rank <= 1:
                h1 += 1
            if first_rank <= 3:
                h3 += 1
            if first_rank <= 5:
                h5 += 1

    n = len(eval_pairs)
    return {
        "total": n,
        "hit@1": round(h1 / n, 4),
        "hit@3": round(h3 / n, 4),
        "hit@5": round(h5 / n, 4),
        "mrr": round(rr_sum / n, 4),
    }


def compute_latency_stats(latencies_ms: list[float]) -> dict[str, float]:
    if not latencies_ms:
        return {"median_ms": 0.0, "p95_ms": 0.0}
    ordered = sorted(latencies_ms)
    p95_idx = min(len(ordered) - 1, int(0.95 * (len(ordered) - 1)))
    return {
        "median_ms": round(statistics.median(ordered), 2),
        "p95_ms": round(ordered[p95_idx], 2),
    }


def compute_all_metrics(
    question_rows: list[dict[str, Any]],
    retrieved_lists: list[list[dict[str, Any]]],
    questions: list[dict[str, Any]],
    latencies_ms: list[float],
    predicted_claims_per_msg: Optional[list[list[dict[str, Any]]]] = None,
    gold_claims_per_msg: Optional[list[list[dict[str, Any]]]] = None,
    predicted_decisions: Optional[list[str]] = None,
    gold_decisions: Optional[list[str]] = None,
) -> dict[str, Any]:
    total = len(question_rows)
    qa_correct = sum(1 for r in question_rows if r["correct"])
    stale_count = sum(1 for r in question_rows if r.get("stale"))

    abst_rows = [r for r in question_rows if r.get("gold_type") in {"disputed", "unknown"}]
    abst_correct = sum(1 for r in abst_rows if r.get("abstention_correct"))

    by_category: dict[str, dict[str, Any]] = {}
    for r in question_rows:
        cat = r["category"]
        bucket = by_category.setdefault(cat, {"total": 0, "correct": 0, "stale": 0})
        bucket["total"] += 1
        if r["correct"]:
            bucket["correct"] += 1
        if r.get("stale"):
            bucket["stale"] += 1
    for bucket in by_category.values():
        bucket["accuracy"] = round(bucket["correct"] / bucket["total"], 4) if bucket["total"] else 0.0

    extraction = (
        compute_extraction_f1(predicted_claims_per_msg, gold_claims_per_msg)
        if predicted_claims_per_msg is not None and gold_claims_per_msg is not None and any(gold_claims_per_msg)
        else None
    )
    decision = (
        compute_decision_accuracy(predicted_decisions, gold_decisions)
        if predicted_decisions is not None and gold_decisions is not None and gold_decisions
        else None
    )

    ci_low, ci_high = wilson_ci_95(qa_correct, total)
    return {
        "total_questions": total,
        "qa_correct": qa_correct,
        "qa_accuracy": round(qa_correct / total, 4) if total else 0.0,
        "qa_ci_95": [ci_low, ci_high],
        "abstention_total": len(abst_rows),
        "abstention_correct": abst_correct,
        "abstention_accuracy": round(abst_correct / len(abst_rows), 4) if abst_rows else None,
        "staleness_count": stale_count,
        "staleness_error": round(stale_count / total, 4) if total else 0.0,
        "retrieval": compute_retrieval_metrics(retrieved_lists, questions),
        "extraction": extraction,
        "decision": decision,
        "latency": compute_latency_stats(latencies_ms),
        "by_category": by_category,
    }


def llm_judge_answer(
    question: str,
    predicted_answer: str,
    expected_keywords: list[str],
    gold_type: str = "value",
    cache_path: Optional[Path] = None,
) -> dict[str, Any]:
    """Optional cached LLM judge for free-text answers (never replaces deterministic grading).

    Uses local Ollama if `MEMORYMESH_OLLAMA_MODEL` is set, returning
    `{"verdict": bool | None, "provider": str, "cached": bool, "reason": str}`.
    """
    payload_key = hashlib.sha256(
        json.dumps(
            {
                "q": question,
                "pred": predicted_answer,
                "kw": expected_keywords,
                "gold_type": gold_type,
            },
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    cache: dict[str, Any] = {}
    if cache_path and cache_path.exists():
        try:
            cache = json.loads(cache_path.read_text(encoding="utf-8"))
        except Exception:
            cache = {}
    if payload_key in cache:
        res = dict(cache[payload_key])
        res["cached"] = True
        return res

    det_ok, _, _ = check_qa_match(predicted_answer, expected_keywords, gold_type=gold_type)
    ollama_model = os.environ.get("MEMORYMESH_OLLAMA_MODEL", "").strip()
    if not ollama_model:
        out = {
            "verdict": det_ok,
            "provider": "deterministic_fallback",
            "cached": False,
            "reason": "LLM judge disabled (MEMORYMESH_OLLAMA_MODEL unset); used deterministic check.",
        }
        if cache_path:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache[payload_key] = out
            cache_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")
        return out

    prompt = (
        "Grade whether the predicted answer matches the expected keywords and gold_type. "
        "Reply ONLY JSON: {\"verdict\": true|false, \"reason\": \"short\"}.\n"
        f"Question: {question}\nGoldType: {gold_type}\nExpected: {expected_keywords}\nPredicted: {predicted_answer}"
    )
    try:
        req = urllib.request.Request(
            os.environ.get("MEMORYMESH_OLLAMA_URL", "http://127.0.0.1:11434/api/generate"),
            data=json.dumps({"model": ollama_model, "prompt": prompt, "stream": False}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = json.loads(resp.read().decode("utf-8")).get("response", "")
        parsed = json.loads(raw[raw.find("{") : raw.rfind("}") + 1])
        out = {
            "verdict": bool(parsed.get("verdict", det_ok)),
            "provider": f"ollama:{ollama_model}",
            "cached": False,
            "reason": str(parsed.get("reason", ""))[:200],
        }
    except Exception as exc:
        out = {
            "verdict": det_ok,
            "provider": "deterministic_fallback",
            "cached": False,
            "reason": f"Ollama judge unavailable ({exc}); used deterministic check.",
        }

    if cache_path:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache[payload_key] = out
        cache_path.write_text(json.dumps(cache, indent=2), encoding="utf-8")
    return out
