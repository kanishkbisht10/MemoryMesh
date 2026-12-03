"""Example Python client calling the local MemoryMesh FastAPI service."""

from __future__ import annotations

import httpx

BASE_URL = "http://127.0.0.1:8000"


def main() -> None:
    with httpx.Client(base_url=BASE_URL, timeout=15.0) as client:
        print("Health:", client.get("/health").json())

        ingest_resp = client.post(
            "/ingest",
            json={
                "text": "ServerA uses Python 3.12 on Ubuntu 24.04.",
                "source": "official_doc",
                "timestamp": "2026-06-01T10:00:00",
            },
        )
        print("Ingest:", ingest_resp.json())

        ret_resp = client.get(
            "/retrieve",
            params={"query": "What Python version does ServerA use?", "top_k": 3},
        )
        print("Retrieve:", ret_resp.json())

        alerts = client.get("/review-alerts").json()
        print("Review Alerts:", alerts)


if __name__ == "__main__":
    main()
