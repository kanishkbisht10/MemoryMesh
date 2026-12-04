"""v3.1 Step 1: Audit dev failures for MemoryMesh and baseline StrongRAG before code changes."""

from __future__ import annotations

import json
import re
from pathlib import Path

from eval.harness import REPORTS_DIR
from eval.metrics import check_qa_match

MM_REPORT = REPORTS_DIR / "benchmark_v2_dev_memorymesh.json"
SR_REPORT = REPORTS_DIR / "benchmark_v2_dev_strong_rag.json"
DEV_Q_PATH = Path("eval/datasets/benchmark_v2/dev/questions.json")

CAUSE_LABELS = {
    "dev_q25": ("wrong_decision", "Region value ('us-east'/'eu-west') was not parsed as context, causing false DISPUTED in global."),
    "dev_q34": ("answer_rendering", "Relevance filter rejected 'owner' node for question phrasing 'ownership settled or disputed?'."),
    "dev_q37": ("answer_rendering", "Query 'Does EdgeProxy use Memcached?' lacked keyword 'cache', so active 'Redis 7.2' hit was filtered out."),
    "dev_q41": ("extraction_miss", "Deterministic extractor missed 'ServerWest updated metrics port to 9200' verb-before-attribute phrasing."),
    "dev_q65": ("abstention_error", "Returned 'EdgeProxy python_version' at as_of when query asked about missing 'cache backend'."),
    "dev_q68": ("extraction_miss", "Context stripper didn't strip trailing 'for legacy tests', causing python_version regex miss."),
    "dev_q69": ("extraction_miss", "No deterministic shorthand rule for '<Subj> uses PostgreSQL 11' without 'database engine' label."),
}


def main() -> None:
    qs = {q["id"]: q for q in json.loads(DEV_Q_PATH.read_text(encoding="utf-8"))}
    mm = json.loads(MM_REPORT.read_text(encoding="utf-8"))
    sr = json.loads(SR_REPORT.read_text(encoding="utf-8"))

    lines = [
        "# MemoryMesh v3.1 Pre-Fix Dev Failure Audit (`benchmark_v2/dev`)",
        "",
        "## 1. MemoryMesh Dev Failures (7 / 70)",
        "",
        "| Question ID | Category | Cause Label | Question | Predicted | Root Cause |",
        "|---|---|---|---|---|---|",
    ]
    for d in mm["details"]:
        if not d["correct"]:
            qid = d["id"]
            cause, note = CAUSE_LABELS.get(qid, ("unknown", "Inspect manually"))
            lines.append(
                f"| {qid} | {d['category']} | `{cause}` | {d['question']} | `{d['answer_text'][:65]}` | {note} |"
            )

    lines.extend([
        "",
        "## 2. Baseline `Hit@5` & Raw-Chunk Grading Audit (First 10 Failing `StrongRAG` Questions)",
        "",
        "Old regex `(?![a-z0-9.])` rejected trailing sentence periods (e.g., `'5671.'`, `'PostgreSQL 16.'`) in raw baseline chunks:",
        "",
        "| Question ID | Old Graded Correct | Re-Graded With Sentence-Period Fix | StrongRAG Chunk Returned | Expected |",
        "|---|---:|---:|---|---|",
    ])
    sr_fails = [d for d in sr["details"] if not d["correct"]][:10]
    for d in sr_fails:
        q = qs[d["id"]]
        ok_fixed, _, _ = check_qa_match(
            d["answer_text"],
            q.get("expected_keywords", []),
            q.get("forbidden_keywords", []),
            gold_type=q.get("gold_type", "value"),
            predicted_status=d.get("predicted_status", "current"),
        )
        lines.append(
            f"| {d['id']} | {d['correct']} | {ok_fixed} | `{d['answer_text']}` | `{q.get('expected_keywords')}` |"
        )

    out_path = REPORTS_DIR / "v3_dev_failure_audit.md"
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote audit report to {out_path}")


if __name__ == "__main__":
    main()
