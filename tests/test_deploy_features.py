"""Deployment hardening tests: DEMO_MODE, LITE_MODE, rate limiting, size limit, and /health."""

from __future__ import annotations

import shutil
from pathlib import Path

from fastapi.testclient import TestClient

from memorymesh.api import create_app


def test_demo_mode_resets_db_guards_writes_and_reports_health(tmp_path: Path, monkeypatch) -> None:
    seed_src = Path("data/demo.db")
    assert seed_src.exists(), "Seeded data/demo.db must exist for DEMO_MODE tests."

    demo_copy = tmp_path / "seed_demo.db"
    shutil.copy2(seed_src, demo_copy)
    runtime_db = tmp_path / "runtime.db"
    runtime_db.write_text("corrupt_or_stale_placeholder", encoding="utf-8")

    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setenv("LITE_MODE", "true")
    monkeypatch.setenv("API_KEY", "")
    monkeypatch.setenv("MEMORYMESH_API_KEY", "")
    monkeypatch.setenv("DB_PATH", str(runtime_db))
    monkeypatch.setenv("DEMO_DB_PATH", str(demo_copy))
    monkeypatch.setenv("RATE_LIMIT_RPM", "10")
    monkeypatch.setenv("MAX_REQUEST_BYTES", "512")

    app = create_app()
    with TestClient(app) as client:
        # 1. Extended /health reports schema, writable DB, demo_mode, lite_mode
        h = client.get("/health")
        assert h.status_code == 200
        hb = h.json()
        assert hb["status"] == "ok"
        assert hb["db_writable"] is True
        assert hb["demo_mode"] is True
        assert hb["lite_mode"] is True
        assert hb["memories_count"] > 0

        # 2. LITE_MODE keeps reranker and nli unloaded even after ask/ingest queries
        ask = client.get("/ask", params={"question": "What Python version does ServerA use?"})
        assert ask.status_code == 200
        assert "3.12" in ask.json()["answer"]

        h2 = client.get("/health").json()
        assert h2["models_loaded"]["reranker"] is False
        assert h2["models_loaded"]["nli"] is False

        # 3. Read-only mutation block (403) in DEMO_MODE without API_KEY
        w = client.post(
            "/ingest",
            json={
                "text": "ServerA uses Python 3.9.",
                "source": "slack_message",
                "timestamp": "2026-06-10T10:00:00",
            },
        )
        assert w.status_code == 403

        # 4. Request size guard (413)
        big = client.post(
            "/ingest",
            json={
                "text": "x" * 700,
                "source": "official_doc",
                "timestamp": "2026-06-10T10:00:00",
            },
        )
        assert big.status_code == 413

        # 5. Rate limiting triggers 429 cleanly after RATE_LIMIT_RPM=10 calls
        statuses = [client.get("/decisions").status_code for _ in range(12)]
        assert 429 in statuses

    if getattr(app.state, "service", None) is not None:
        app.state.service.close()


def test_no_ml_mode_uses_bm25_without_loading_models(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setenv("NO_ML_MODE", "true")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "runtime.db"))
    monkeypatch.setenv("DEMO_DB_PATH", str(Path("data/demo.db")))

    app = create_app()
    with TestClient(app) as client:
        response = client.get("/ask", params={"question": "What Python version does ServerA use?"})
        assert response.status_code == 200
        assert "3.12" in response.json()["answer"]
        models = client.get("/health").json()["models_loaded"]

    assert models == {"embedder": False, "reranker": False, "nli": False}
    app.state.service.close()
