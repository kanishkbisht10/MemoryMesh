"""Download & sample a deterministic fixed-seed LongMemEval oracle subset (Phase 7)."""

from __future__ import annotations

import json
import random
import urllib.request
from pathlib import Path

ORACLE_URL = "https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned/resolve/main/longmemeval_oracle.json"
OUT_DIR = Path(__file__).resolve().parent.parent / "eval" / "datasets" / "public_subset"


def main(seed: int = 42, per_category: int = 25) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    raw_full = OUT_DIR / ".tmp_longmemeval_oracle.json"
    if not raw_full.exists():
        print(f"Downloading {ORACLE_URL} ...")
        req = urllib.request.Request(ORACLE_URL, headers={"User-Agent": "MemoryMesh-v3/1.0"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw_full.write_bytes(resp.read())

    data = json.loads(raw_full.read_text(encoding="utf-8"))
    rng = random.Random(seed)
    target_types = ("knowledge-update", "temporal-reasoning")
    subset: list[dict] = []
    chosen_ids: list[str] = []

    for qtype in target_types:
        pool = [
            row for row in data
            if row.get("question_type") == qtype and not str(row.get("question_id", "")).endswith("_abs")
        ]
        pool.sort(key=lambda r: str(r.get("question_id", "")))
        picks = rng.sample(pool, min(per_category, len(pool)))
        for p in picks:
            subset.append(p)
            chosen_ids.append(str(p.get("question_id", "")))

    sample_path = OUT_DIR / "longmemeval_sample.json"
    sample_path.write_text(json.dumps(subset, indent=2), encoding="utf-8")
    manifest = {
        "source_dataset": "xiaowu0162/longmemeval-cleaned",
        "source_file": "longmemeval_oracle.json",
        "source_url": ORACLE_URL,
        "seed": seed,
        "per_category": per_category,
        "categories": list(target_types),
        "selected_question_ids": chosen_ids,
        "total_instances": len(subset),
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    if raw_full.exists():
        raw_full.unlink()
    print(f"Saved {len(subset)} LongMemEval instances to {sample_path}")
    if subset:
        print("Sample keys:", sorted(subset[0].keys()))
        print("Sample #0 question_type:", subset[0].get("question_type"), "| q:", subset[0].get("question"))
        print("Sample #0 answer:", subset[0].get("answer"))


if __name__ == "__main__":
    main()
