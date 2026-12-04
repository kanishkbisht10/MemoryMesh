"""Phase 1: Validate benchmark_v2 integrity, schema, category balance, and locked test hash."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

DS_DIR = Path(__file__).resolve().parent.parent / "eval" / "datasets" / "benchmark_v2"
V3_DIR = Path(__file__).resolve().parent.parent / "eval" / "datasets" / "benchmark_v3"
VALID_GOLD_TYPES = {"value", "disputed", "unknown"}


def validate_benchmark_v2(ds_dir: Path = DS_DIR) -> dict[str, int]:
    all_msg_ids: set[str] = set()
    all_q_ids: set[str] = set()
    cat_counts: Counter[str] = Counter()
    total_msgs = 0
    total_qs = 0

    for split in ("dev", "test"):
        sdir = ds_dir / split
        msgs = json.loads((sdir / "messages.json").read_text(encoding="utf-8"))
        qs = json.loads((sdir / "questions.json").read_text(encoding="utf-8"))

        for m in msgs:
            mid = m["id"]
            if mid in all_msg_ids:
                raise ValueError(f"Duplicate message id: {mid}")
            all_msg_ids.add(mid)
            datetime.fromisoformat(m["timestamp"])
            assert "gold_claims" in m and "gold_decision" in m
            total_msgs += 1

        for q in qs:
            qid = q["id"]
            if qid in all_q_ids:
                raise ValueError(f"Duplicate question id: {qid}")
            all_q_ids.add(qid)
            if q.get("gold_type") not in VALID_GOLD_TYPES:
                raise ValueError(f"Invalid gold_type on {qid}: {q.get('gold_type')}")
            if q.get("as_of"):
                datetime.fromisoformat(q["as_of"])
            cat_counts[q["category"]] += 1
            total_qs += 1

    assert total_msgs >= 150, f"Expected >= 150 messages, got {total_msgs}"
    assert total_qs >= 120, f"Expected >= 120 questions, got {total_qs}"
    for cat, cnt in cat_counts.items():
        assert cnt >= 6, f"Category '{cat}' has only {cnt} questions (need >= 6)"

    # Verify locked test SHA-256 manifest
    manifest = json.loads((ds_dir / "test_manifest.sha256").read_text(encoding="utf-8"))
    for rel_path, expected_hash in manifest.items():
        actual_hash = hashlib.sha256((ds_dir / rel_path).read_bytes()).hexdigest()
        if actual_hash != expected_hash:
            raise ValueError(f"Locked test hash mismatch on {rel_path}: {actual_hash} != {expected_hash}")

    return {"messages": total_msgs, "questions": total_qs, "categories": len(cat_counts)}


def validate_benchmark_v3(ds_dir: Path = V3_DIR) -> dict[str, int]:
    """Validate ~400-question benchmark_v3: unique questions, disjoint dev/test entities, and SHA-256 test lock."""
    all_msg_ids: set[str] = set()
    all_q_ids: set[str] = set()
    seen_q_texts: set[str] = set()
    subjects_by_split: dict[str, set[str]] = {"dev": set(), "test": set()}
    worlds_by_split: dict[str, set[str]] = {"dev": set(), "test": set()}
    cat_counts: Counter[str] = Counter()
    total_msgs = 0
    total_qs = 0

    for split in ("dev", "test"):
        sdir = ds_dir / split
        msgs = json.loads((sdir / "messages.json").read_text(encoding="utf-8"))
        qs = json.loads((sdir / "questions.json").read_text(encoding="utf-8"))

        for m in msgs:
            mid = m["id"]
            if mid in all_msg_ids:
                raise ValueError(f"Duplicate message id: {mid}")
            all_msg_ids.add(mid)
            datetime.fromisoformat(m["timestamp"])
            assert "gold_claims" in m and "gold_decision" in m
            worlds_by_split[split].add(m.get("world_id", "default"))
            for c in m.get("gold_claims", []):
                subjects_by_split[split].add(c["subject"])
            total_msgs += 1

        for q in qs:
            qid = q["id"]
            if qid in all_q_ids:
                raise ValueError(f"Duplicate question id: {qid}")
            all_q_ids.add(qid)
            norm_q = re.sub(r"\s+", " ", q["question"].strip().lower())
            if norm_q in seen_q_texts:
                raise ValueError(f"Duplicate question text: {qid} -> {q['question']}")
            seen_q_texts.add(norm_q)
            if q.get("gold_type") not in VALID_GOLD_TYPES:
                raise ValueError(f"Invalid gold_type on {qid}: {q.get('gold_type')}")
            if q.get("as_of"):
                datetime.fromisoformat(q["as_of"])
            cat_counts[q["category"]] += 1
            total_qs += 1

    assert total_qs >= 350, f"Expected >= 350 questions in benchmark_v3, got {total_qs}"
    overlap = subjects_by_split["dev"] & subjects_by_split["test"]
    assert not overlap, f"Dev/Test entity overlap detected: {sorted(overlap)}"

    manifest = json.loads((ds_dir / "test_manifest.sha256").read_text(encoding="utf-8"))
    for rel_path, expected_hash in manifest.items():
        actual_hash = hashlib.sha256((ds_dir / rel_path).read_bytes()).hexdigest()
        if actual_hash != expected_hash:
            raise ValueError(f"Locked test hash mismatch on {rel_path}: {actual_hash} != {expected_hash}")

    return {
        "messages": total_msgs,
        "questions": total_qs,
        "categories": len(cat_counts),
        "dev_worlds": len(worlds_by_split["dev"]),
        "test_worlds": len(worlds_by_split["test"]),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="all", choices=["all", "benchmark_v2", "benchmark_v3"])
    args = parser.parse_args()
    if args.dataset in ("all", "benchmark_v2"):
        print(f"benchmark_v2 valid: {validate_benchmark_v2()}")
    if args.dataset in ("all", "benchmark_v3"):
        print(f"benchmark_v3 valid: {validate_benchmark_v3()}")
