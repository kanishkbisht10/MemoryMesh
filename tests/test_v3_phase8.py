"""Phase 8 verification tests: Streamlit UI AppTest, reports completeness, and benchmark integrity."""

from __future__ import annotations

import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

from scripts.validate_benchmark import validate_benchmark_v2, validate_benchmark_v3

REPORTS_DIR = Path("eval/reports")


def test_benchmark_v2_test_manifest_intact():
    summary = validate_benchmark_v2()
    assert summary["messages"] == 168
    assert summary["questions"] == 140
    assert summary["categories"] == 14


def test_benchmark_v3_test_manifest_intact():
    summary = validate_benchmark_v3()
    assert summary["questions"] == 400
    assert summary["categories"] == 15


def test_phase8_reports_present_and_well_formed():
    expected_files = [
        REPORTS_DIR / "ablations_benchmark_v2_dev.json",
        REPORTS_DIR / "ablations_benchmark_v2_dev.md",
        REPORTS_DIR / "benchmark_v2_test_comparison.json",
        REPORTS_DIR / "benchmark_v2_test_comparison.md",
        REPORTS_DIR / "ablations_benchmark_v3_dev.json",
        REPORTS_DIR / "ablations_benchmark_v3_dev.md",
        REPORTS_DIR / "benchmark_v3_test_comparison.json",
        REPORTS_DIR / "benchmark_v3_test_comparison.md",
        REPORTS_DIR / "longmemeval_public_subset.json",
        REPORTS_DIR / "longmemeval_public_subset.md",
    ]
    for path in expected_files:
        assert path.exists(), f"Missing Phase 8 report: {path}"

    test_comp = json.loads((REPORTS_DIR / "benchmark_v3_test_comparison.json").read_text(encoding="utf-8"))
    by_sys = {r["system"]: r["metrics"] for r in test_comp}
    assert "memorymesh" in by_sys and "strong_rag_reader" in by_sys and "strong_rag" in by_sys
    assert by_sys["memorymesh"]["qa_accuracy"] > by_sys["strong_rag_reader"]["qa_accuracy"]
    assert by_sys["strong_rag_reader"]["qa_accuracy"] > by_sys["strong_rag"]["qa_accuracy"]


def test_streamlit_app_renders_all_v3_tabs_cleanly():
    app_path = Path(__file__).resolve().parent.parent / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=45)
    at.run()
    assert not at.exception
    tab_labels = [t.label for t in at.tabs]
    assert "💬 Ask" in tab_labels
    assert "📈 Evaluation" in tab_labels
