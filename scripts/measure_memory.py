"""Measure exact MemoryMesh process RSS memory in Full vs LITE_MODE subprocesses."""

from __future__ import annotations

import json
import os
import subprocess
import sys

PROBE_CODE = """
import json, os, tempfile, psutil
from pathlib import Path
from memorymesh.service import MemoryService

proc = psutil.Process()
rss_before_mb = round(proc.memory_info().rss / (1024 * 1024), 1)
with tempfile.TemporaryDirectory() as td:
    cache = Path(td) / "cache.json"
    cache.write_text(Path("data/extraction_cache.json").read_text(encoding="utf-8"), encoding="utf-8")
    svc = MemoryService(db_path=Path(td) / "mem.db", cache_path=cache, use_live_api=False)
    svc.ingest_message("ServerA uses Python 3.11.", "official_doc", "2026-01-10T09:00:00", "m1")
    svc.ingest_message("ServerA upgraded to Python 3.12.", "official_doc", "2026-02-01T09:00:00", "m2")
    # Trigger NLI fallback (no-op in LITE_MODE where enable_nli=False)
    svc.pipeline.classifier.predict_nli("BillingAPI supports async webhooks", "BillingAPI disabled webhook retries")
    ans = svc.answer_question("What Python version does ServerA use?")
    rss_after_mb = round(proc.memory_info().rss / (1024 * 1024), 1)
    loaded = {
        "embedder": svc.pipeline.normalizer.embedding_store._model is not None,
        "reranker": svc.retriever.hybrid_core.reranker._model is not None,
        "nli": svc.pipeline.classifier._nli is not None,
    }
    svc.close()
print(json.dumps({
    "lite_mode": os.getenv("LITE_MODE"),
    "rss_before_mb": rss_before_mb,
    "rss_after_mb": rss_after_mb,
    "models_loaded": loaded,
    "answer_status": ans.status,
}))
"""


def measure(lite: bool) -> dict:
    env = dict(os.environ)
    env["LITE_MODE"] = "true" if lite else "false"
    res = subprocess.run(
        [sys.executable, "-c", PROBE_CODE],
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )
    last_line = [ln for ln in res.stdout.splitlines() if ln.strip()][-1]
    return json.loads(last_line)


def main() -> None:
    full = measure(lite=False)
    lite = measure(lite=True)
    print(json.dumps({"full_mode": full, "lite_mode": lite}, indent=2))


if __name__ == "__main__":
    main()
