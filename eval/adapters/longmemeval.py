"""Phase 7: LongMemEval schema adapter into MemoryMesh evaluation instances."""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from eval.metrics import check_qa_match, compute_latency_stats


def parse_longmemeval_date(raw_date: str) -> str:
    """Convert LongMemEval timestamp 'YYYY/MM/DD (Day) HH:MM' into ISO-8601."""
    cleaned = re.sub(r"\s*\([^)]+\)\s*", " ", raw_date.strip())
    for fmt in ("%Y/%m/%d %H:%M", "%Y/%m/%d", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(cleaned.strip(), fmt)
            return dt.strftime("%Y-%m-%dT%H:%M:%S")
        except ValueError:
            continue
    return raw_date.strip()


def convert_longmemeval_instance(
    row: dict[str, Any],
    roles: tuple[str, ...] = ("user",),
) -> dict[str, Any]:
    """Convert one LongMemEval record into MemoryMesh (messages, question) format."""
    qid = str(row["question_id"])
    qtype = str(row.get("question_type", "unknown"))
    q_iso = parse_longmemeval_date(str(row.get("question_date", "")))
    sessions = row.get("haystack_sessions", [])
    dates = row.get("haystack_dates", [])

    messages: list[dict[str, Any]] = []
    order = 0
    for s_idx, sess in enumerate(sessions):
        s_date_raw = dates[s_idx] if s_idx < len(dates) else row.get("question_date", "")
        s_iso = parse_longmemeval_date(str(s_date_raw))
        for t_idx, turn in enumerate(sess):
            role = str(turn.get("role", "user")).lower()
            if role not in roles:
                continue
            text = str(turn.get("content", "")).strip()
            if not text:
                continue
            messages.append(
                {
                    "id": f"lme_{qid}_s{s_idx}_t{t_idx}",
                    "text": text,
                    "source": "user_chat" if role == "user" else "assistant_chat",
                    "timestamp": s_iso,
                    "arrival_order": order,
                    "context": "global",
                    "has_answer": bool(turn.get("has_answer", False)),
                }
            )
            order += 1

    answer_str = str(row.get("answer", "")).strip()
    is_abs = qid.endswith("_abs")
    question_rec = {
        "id": qid,
        "category": qtype,
        "question": str(row.get("question", "")).strip(),
        "as_of": None,
        "context": None,
        "expected_keywords": [answer_str] if (answer_str and not is_abs) else [],
        "forbidden_keywords": [],
        "gold_type": "unknown" if is_abs else "value",
        "gold_answer": answer_str,
        "question_date": q_iso,
    }
    return {
        "question_id": qid,
        "question_type": qtype,
        "messages": messages,
        "question": question_rec,
    }


def load_longmemeval_instances(
    path: Path | str,
    categories: tuple[str, ...] | None = ("knowledge-update", "temporal-reasoning"),
    limit: int | None = None,
    roles: tuple[str, ...] = ("user",),
) -> list[dict[str, Any]]:
    """Load and convert LongMemEval JSON file into per-episode evaluation instances."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    instances: list[dict[str, Any]] = []
    for row in raw:
        if categories and row.get("question_type") not in categories:
            continue
        instances.append(convert_longmemeval_instance(row, roles=roles))
        if limit is not None and len(instances) >= limit:
            break
    return instances


def evaluate_longmemeval_subset(
    path: Path | str,
    systems: list[Any],
    categories: tuple[str, ...] | None = ("knowledge-update", "temporal-reasoning"),
    limit: int | None = None,
    roles: tuple[str, ...] = ("user",),
) -> dict[str, Any]:
    """Evaluate systems per-instance on LongMemEval converted episodes."""
    instances = load_longmemeval_instances(path, categories=categories, limit=limit, roles=roles)
    reports: list[dict[str, Any]] = []

    for sys in systems:
        rows: list[dict[str, Any]] = []
        latencies: list[float] = []
        by_cat: dict[str, dict[str, Any]] = {}

        for inst in instances:
            sys.ingest(inst["messages"], constraints=[])
            q = inst["question"]
            res = sys.answer(q)
            ok, abst_ok, stale = check_qa_match(
                res["answer_text"],
                q["expected_keywords"],
                q["forbidden_keywords"],
                gold_type=q["gold_type"],
                predicted_status=res["status"],
            )
            cat = q["category"]
            b = by_cat.setdefault(cat, {"total": 0, "correct": 0, "abstained": 0})
            b["total"] += 1
            if ok:
                b["correct"] += 1
            if res["status"] == "unknown":
                b["abstained"] += 1
            latencies.append(float(res.get("latency_ms", 0.0)))
            rows.append(
                {
                    "id": q["id"],
                    "category": cat,
                    "question": q["question"],
                    "gold_answer": q["gold_answer"],
                    "predicted": res["answer_text"],
                    "status": res["status"],
                    "correct": ok,
                    "abstention_correct": abst_ok,
                    "stale": stale,
                    "latency_ms": float(res.get("latency_ms", 0.0)),
                }
            )

        total = len(rows)
        correct = sum(1 for r in rows if r["correct"])
        abstained = sum(1 for r in rows if r["status"] == "unknown")
        for b in by_cat.values():
            b["accuracy"] = round(b["correct"] / b["total"], 4) if b["total"] else 0.0

        reports.append(
            {
                "system": sys.name,
                "dataset": "longmemeval_public_subset",
                "total_questions": total,
                "qa_correct": correct,
                "qa_accuracy": round(correct / total, 4) if total else 0.0,
                "abstention_rate": round(abstained / total, 4) if total else 0.0,
                "by_category": by_cat,
                "latency": compute_latency_stats(latencies),
                "rows": rows,
            }
        )
    return {"instances": len(instances), "reports": reports}
