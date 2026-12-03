#!/usr/bin/env bash
# Example curl calls against a local MemoryMesh FastAPI server (127.0.0.1:8000)

set -euo pipefail
BASE_URL="${MEMORYMESH_URL:-http://127.0.0.1:8000}"

echo "=== Health ==="
curl -s "$BASE_URL/health" | python -m json.tool

echo "=== Ingest ==="
curl -s -X POST "$BASE_URL/ingest" \
  -H "Content-Type: application/json" \
  -d '{"text": "ServerA upgraded to Python 3.13.", "source": "terraform_config", "timestamp": "2026-06-05T10:00:00"}' \
  | python -m json.tool

echo "=== Retrieve (as of March 2026) ==="
curl -s "$BASE_URL/retrieve?query=What+Python+does+ServerA+use&as_of=2026-03-15T00:00:00&top_k=2" \
  | python -m json.tool

echo "=== Review Alerts ==="
curl -s "$BASE_URL/review-alerts" | python -m json.tool

echo "=== Diff ==="
curl -s "$BASE_URL/diff?date_a=2026-01-01&date_b=2026-06-10" | python -m json.tool
