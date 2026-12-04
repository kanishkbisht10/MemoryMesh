"""Deployment smoke test: verifies /health, /retrieve, and /ask against a live server."""

from __future__ import annotations

import argparse
import json
import sys

import httpx


def run_smoke_test(base_url: str, timeout: float = 60.0) -> int:
    url = base_url.rstrip("/")
    with httpx.Client(timeout=timeout) as client:
        # 1. Health check
        h = client.get(f"{url}/health")
        h.raise_for_status()
        health = h.json()
        assert health.get("status") == "ok", f"Unhealthy status: {health}"
        assert health.get("db_writable") is True, f"Database not writable: {health}"
        assert int(health.get("schema_version", 0)) >= 6, f"Unexpected schema: {health}"

        # 2. Retrieve check
        ret = client.get(f"{url}/retrieve", params={"query": "What Python version does ServerA use?", "top_k": 3})
        ret.raise_for_status()
        ret_body = ret.json()
        assert len(ret_body.get("results", [])) >= 1, f"Empty retrieve hits: {ret_body}"

        # 3. Grounded Ask check
        ask = client.get(f"{url}/ask", params={"question": "What Python version does ServerA use?", "top_k": 5})
        ask.raise_for_status()
        ask_body = ask.json()
        assert ask_body.get("status") in {"current", "historical", "disputed"}, f"Unexpected status: {ask_body}"
        assert len(ask_body.get("citations", [])) >= 1, f"Missing citations: {ask_body}"
        assert "3.12" in ask_body.get("answer", ""), f"Expected Python 3.12 in answer: {ask_body}"

    print(
        json.dumps(
            {
                "smoke_test": "passed",
                "base_url": url,
                "schema_version": health["schema_version"],
                "memories_count": health["memories_count"],
                "models_loaded": health.get("models_loaded"),
                "ask_status": ask_body["status"],
                "citations": len(ask_body["citations"]),
            },
            indent=2,
        )
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify a deployed MemoryMesh API endpoint.")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="Target MemoryMesh API URL.")
    parser.add_argument("--timeout", type=float, default=60.0)
    args = parser.parse_args()
    try:
        return run_smoke_test(args.base_url, timeout=args.timeout)
    except Exception as exc:
        print(f"Smoke test FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
