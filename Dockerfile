# syntax=docker/dockerfile:1

# --- Stage 1: Build static React + Vite frontend ---
FROM node:22-slim AS frontend-builder
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# --- Stage 2: Install Python dependencies (CPU-only PyTorch) & pre-cache HF models ---
FROM python:3.11-slim AS python-builder
ARG TARGETARCH
WORKDIR /build

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH" \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/app/.cache/huggingface \
    SENTENCE_TRANSFORMERS_HOME=/app/.cache/huggingface

# CPU-only PyTorch for both amd64 (explicit CPU index) and arm64 (standard PyPI CPU wheel)
RUN if [ "$TARGETARCH" = "amd64" ] || [ -z "$TARGETARCH" ]; then \
      pip install --index-url https://download.pytorch.org/whl/cpu torch==2.15.0; \
    else \
      pip install torch==2.15.0; \
    fi

COPY requirements.txt ./
RUN pip install -r requirements.txt

# Pre-download embedder, reranker, and NLI weights into /app/.cache/huggingface
RUN python -c "from sentence_transformers import SentenceTransformer, CrossEncoder; \
SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2'); \
CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2'); \
CrossEncoder('cross-encoder/nli-deberta-v3-base')"

# --- Stage 3: Minimal non-root runtime image ---
FROM python:3.11-slim AS runtime
WORKDIR /app

RUN groupadd --gid 10001 memorymesh \
    && useradd --uid 10001 --gid 10001 --create-home memorymesh

COPY --from=python-builder /opt/venv /opt/venv
COPY --from=python-builder /app/.cache/huggingface /app/.cache/huggingface
COPY --from=frontend-builder /build/frontend/dist /app/frontend/dist

COPY memorymesh /app/memorymesh
COPY scripts /app/scripts
COPY eval/reports /app/eval/reports
COPY data/demo.db /app/seed/demo.db
COPY data/extraction_cache.json /app/data/extraction_cache.json
COPY data/constraints.json /app/data/constraints.json
COPY data/scenario_messages.json /app/data/scenario_messages.json
COPY data/test_questions.json /app/data/test_questions.json

RUN mkdir -p /app/data \
    && chown -R memorymesh:memorymesh /app

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    HF_HOME=/app/.cache/huggingface \
    SENTENCE_TRANSFORMERS_HOME=/app/.cache/huggingface \
    MODEL_CACHE_DIR=/app/.cache/huggingface \
    TRANSFORMERS_OFFLINE=1 \
    HF_HUB_OFFLINE=1 \
    DB_PATH=/app/data/memorymesh.db \
    DEMO_DB_PATH=/app/seed/demo.db \
    CACHE_PATH=/app/data/extraction_cache.json \
    HOST=0.0.0.0 \
    PORT=8000

USER memorymesh
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
  CMD python -c "import urllib.request; r = urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=5); assert r.status == 200"

CMD ["uvicorn", "memorymesh.api:app", "--host", "0.0.0.0", "--port", "8000"]
