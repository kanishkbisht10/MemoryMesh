"""Verification tests for the extended FastAPI endpoints powering the React web frontend."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from memorymesh.api import create_app
from memorymesh.service import MemoryService


def test_frontend_api_endpoints_end_to_end(tmp_path: Path) -> None:
    cache_copy = tmp_path / "cache.json"
    cache_copy.write_text("{}", encoding="utf-8")
    svc = MemoryService(
        db_path=tmp_path / "ui_api.db",
        cache_path=cache_copy,
        enable_nli=False,
        use_live_api=False,
    )
    try:
        app = create_app(svc)
        client = TestClient(app)

        # Ingest a real statement and query /ask
        ing = client.post(
            "/ingest",
            json={
                "text": "ServerA upgraded to Python 3.12 in prod.",
                "source": "official_doc",
                "timestamp": "2026-06-01T09:00:00",
            },
        )
        assert ing.status_code == 200
        assert len(ing.json()["decisions"]) >= 1

        ask = client.get("/ask", params={"question": "What Python version does ServerA use in prod?"})
        assert ask.status_code == 200
        ask_body = ask.json()
        assert ask_body["status"] == "current"
        assert "3.12" in ask_body["answer"]
        assert len(ask_body["citations"]) >= 1

        # Unknown entity should abstain cleanly
        unk = client.get("/ask", params={"question": "What port does QuantumProxy use?"})
        assert unk.status_code == 200
        assert unk.json()["status"] == "unknown"

        # Memories, decisions, constraints, reliability, eval/reports
        mem = client.get("/memories")
        assert mem.status_code == 200
        assert len(mem.json()["memories"]) >= 1

        dec = client.get("/decisions")
        assert dec.status_code == 200
        assert len(dec.json()["decisions"]) >= 1

        con = client.get("/constraints")
        assert con.status_code == 200
        assert "constraints" in con.json()

        rel = client.get("/reliability")
        assert rel.status_code == 200
        assert len(rel.json()["stats"]) >= 1

        rep = client.get("/eval/reports")
        assert rep.status_code == 200
        assert rep.json()["benchmark_v3_test"] is not None

        diff = client.get("/diff", params={"date_a": "2026-01-01", "date_b": "2026-12-31"})
        assert diff.status_code == 200
        diff_body = diff.json()
        assert "entries" in diff_body and "snapshot_delta" in diff_body

        root = client.get("/")
        assert root.status_code == 200
        assert "MemoryMesh" in root.text
    finally:
        svc.close()
