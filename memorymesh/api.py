"""Phase 4: FastAPI REST service wrapping MemoryService (local-first, zero decision logic)."""

from __future__ import annotations

import json
import logging
import os
import shutil
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
from typing import Any, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from memorymesh.config import BASE_DIR, get_runtime_settings
from memorymesh.service import MemoryService


class _JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        for key in ("event", "method", "path", "status", "latency_ms", "client_ip"):
            val = getattr(record, key, None)
            if val is not None:
                payload[key] = val
        return json.dumps(payload)


def _get_api_logger() -> logging.Logger:
    logger = logging.getLogger("memorymesh.api")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(_JsonLogFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger


class IngestRequest(BaseModel):
    text: str = Field(..., min_length=1)
    source: str = Field(..., min_length=1)
    timestamp: str = Field(..., min_length=1)
    message_id: str = ""
    context: Optional[str] = None


class BatchIngestItem(BaseModel):
    text: Optional[str] = None
    claims: Optional[list[dict[str, Any]]] = None
    source: str = Field(..., min_length=1)
    timestamp: str = Field(..., min_length=1)
    message_id: str = ""
    context_hint: Optional[str] = None


class BatchIngestRequest(BaseModel):
    items: list[BatchIngestItem]


class DecisionOut(BaseModel):
    id: str
    timestamp: str
    message_id: str
    source: str
    claim_summary: str
    relation: str
    decision: str
    target_memory_id: Optional[str] = None
    new_memory_id: Optional[str] = None
    explanation: str
    flagged_dependents: list[str] = Field(default_factory=list)


class IngestResponse(BaseModel):
    decisions: list[DecisionOut]


class RetrieveItemOut(BaseModel):
    id: str
    subject: str
    attribute: str
    value: str
    context: str
    status: str
    source: str
    source_reliability: float
    confidence: float
    temporal_confidence: float
    score: float
    valid_from: str
    valid_to: Optional[str] = None
    needs_review: bool
    review_state: str
    provenance: str


class RetrieveResponse(BaseModel):
    query: str
    as_of: Optional[str] = None
    context: Optional[str] = None
    results: list[RetrieveItemOut]


class ResolveDisputeRequest(BaseModel):
    item_id: str = Field(..., min_length=1)
    winner_node_id: str = Field(..., min_length=1)
    reviewer: str = Field(..., min_length=1)
    note: str = Field(..., min_length=1)
    decision_time: Optional[str] = None


class VerifyNodeRequest(BaseModel):
    node_id: str = Field(..., min_length=1)
    reviewer: str = Field(..., min_length=1)
    note: str = Field(..., min_length=1)
    decision_time: Optional[str] = None


class ConstraintCreateRequest(BaseModel):
    id: str = Field(..., min_length=1)
    left_subject: str = Field(..., min_length=1)
    left_attribute: str = Field(..., min_length=1)
    operator: str = Field(..., min_length=1)
    right_subject: Optional[str] = None
    right_attribute: Optional[str] = None
    right_literal: Optional[str] = None
    value_type: str = "version"
    context_scope: str = "global"
    description: str = ""
    enabled: bool = True


class HealthResponse(BaseModel):
    status: str
    schema_version: int
    memories_count: int
    open_review_items: int
    open_constraint_alerts: int
    models_loaded: dict[str, bool] = Field(default_factory=dict)
    db_writable: bool = True
    demo_mode: bool = False
    lite_mode: bool = False


def _verify_api_key(x_api_key: Optional[str] = Header(default=None)) -> None:
    expected = get_runtime_settings()["api_key"]
    if expected and x_api_key != expected:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key")


def _verify_write_access(x_api_key: Optional[str] = Header(default=None)) -> None:
    cfg = get_runtime_settings()
    expected = cfg["api_key"]
    if expected:
        if x_api_key != expected:
            raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key")
        return
    if cfg["demo_mode"]:
        raise HTTPException(status_code=403, detail="Public demo mode is read-only")


def _reset_demo_db_if_needed(logger: logging.Logger) -> None:
    cfg = get_runtime_settings()
    if not cfg["demo_mode"]:
        return
    demo_src: Path = cfg["demo_db_path"]
    db_dst: Path = cfg["db_path"]
    if demo_src.exists():
        db_dst.parent.mkdir(parents=True, exist_ok=True)
        for suffix in ("", "-wal", "-shm"):
            p = Path(f"{db_dst}{suffix}")
            if p.exists():
                p.unlink()
        shutil.copy2(demo_src, db_dst)
        logger.info(
            f"Demo database reset from {demo_src} -> {db_dst}",
            extra={"event": "demo_db_reset"},
        )


def create_app(service: Optional[MemoryService] = None) -> FastAPI:
    cfg = get_runtime_settings()
    logger = _get_api_logger()
    rate_buckets: dict[str, deque[float]] = defaultdict(deque)
    rate_lock = Lock()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if _app.state.service is None:
            _reset_demo_db_if_needed(logger)
        logger.info(
            "MemoryMesh API initialized",
            extra={"event": "startup"},
        )
        yield

    app = FastAPI(
        title="MemoryMesh API",
        version="3.1.0",
        description="Conflict-aware long-term AI memory service.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg["allowed_origins"],
        allow_origin_regex=cfg["allowed_origin_regex"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.service = service

    @app.middleware("http")
    async def guard_and_log_requests(request: Request, call_next):
        runtime = get_runtime_settings()
        t0 = time.perf_counter()
        client_ip = request.client.host if request.client else "unknown"
        path = request.url.path

        # Request payload size guard
        content_len = request.headers.get("content-length")
        if content_len and content_len.isdigit() and int(content_len) > runtime["max_request_bytes"]:
            return JSONResponse(status_code=413, content={"detail": "Request payload too large"})

        body = await request.body()
        if len(body) > runtime["max_request_bytes"]:
            return JSONResponse(status_code=413, content={"detail": "Request payload too large"})

        # Per-IP rate limit in demo mode (or whenever RATE_LIMIT_RPM > 0 and path != /health)
        if runtime["demo_mode"] and runtime["rate_limit_rpm"] > 0 and path != "/health":
            now = time.monotonic()
            with rate_lock:
                q = rate_buckets[client_ip]
                while q and now - q[0] >= 60.0:
                    q.popleft()
                if len(q) >= runtime["rate_limit_rpm"]:
                    logger.warning(
                        "Rate limit exceeded",
                        extra={"event": "rate_limit", "method": request.method, "path": path, "status": 429, "client_ip": client_ip},
                    )
                    return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded. Try again shortly."})
                q.append(now)

        response = await call_next(request)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        logger.info(
            f"{request.method} {path} -> {response.status_code}",
            extra={
                "event": "http_request",
                "method": request.method,
                "path": path,
                "status": response.status_code,
                "latency_ms": latency_ms,
                "client_ip": client_ip,
            },
        )
        return response

    def get_svc() -> MemoryService:
        if app.state.service is None:
            runtime = get_runtime_settings()
            app.state.service = MemoryService(
                db_path=runtime["db_path"],
                cache_path=runtime["cache_path"],
            )
        return app.state.service

    @app.exception_handler(ValueError)
    async def value_error_handler(_request: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(Exception)
    async def generic_error_handler(_request: Request, _exc: Exception) -> JSONResponse:
        logger.error("Unhandled request error", extra={"event": "unhandled_error", "status": 500})
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    @app.get("/health", response_model=HealthResponse)
    def health(svc: MemoryService = Depends(get_svc)) -> HealthResponse:
        runtime = get_runtime_settings()
        alerts = svc.get_review_alerts()
        db_writable = False
        try:
            with svc.store._lock:
                svc.store.conn.execute("CREATE TEMP TABLE IF NOT EXISTS _health_probe (x INTEGER)")
                svc.store.conn.execute("DROP TABLE IF EXISTS _health_probe")
                db_writable = True
        except Exception:
            db_writable = False

        models_loaded = {
            "embedder": svc.pipeline.normalizer.embedding_store._model is not None,
            "reranker": svc.retriever.hybrid_core.reranker._model is not None,
            "nli": svc.pipeline.classifier._nli is not None,
        }
        return HealthResponse(
            status="ok" if db_writable else "degraded",
            schema_version=svc.get_schema_version(),
            memories_count=len(svc.list_memories()),
            open_review_items=len(alerts["review_items"]),
            open_constraint_alerts=len(alerts["constraint_alerts"]),
            models_loaded=models_loaded,
            db_writable=db_writable,
            demo_mode=runtime["demo_mode"],
            lite_mode=runtime["lite_mode"],
        )

    @app.post("/ingest", response_model=IngestResponse, dependencies=[Depends(_verify_write_access)])
    def ingest(req: IngestRequest, svc: MemoryService = Depends(get_svc)) -> IngestResponse:
        text = req.text
        if req.context and req.context.lower() not in text.lower():
            text = f"{text.rstrip('.')} in {req.context}."
        recs = svc.ingest_message(
            text=text,
            source=req.source,
            timestamp=req.timestamp,
            message_id=req.message_id,
        )
        return IngestResponse(decisions=[DecisionOut(**r.to_dict()) for r in recs])

    @app.post("/ingest/batch", response_model=IngestResponse, dependencies=[Depends(_verify_write_access)])
    def ingest_batch(req: BatchIngestRequest, svc: MemoryService = Depends(get_svc)) -> IngestResponse:
        all_recs: list[DecisionOut] = []
        for item in req.items:
            if item.claims:
                recs = svc.ingest_claims(
                    raw_claims=item.claims,
                    source=item.source,
                    timestamp=item.timestamp,
                    message_id=item.message_id,
                    context_hint=item.context_hint,
                )
            elif item.text:
                recs = svc.ingest_message(
                    text=item.text,
                    source=item.source,
                    timestamp=item.timestamp,
                    message_id=item.message_id,
                    context_hint=item.context_hint,
                )
            else:
                raise ValueError("Each batch item must provide either 'text' or 'claims'.")
            all_recs.extend(DecisionOut(**r.to_dict()) for r in recs)
        return IngestResponse(decisions=all_recs)

    @app.get("/retrieve", response_model=RetrieveResponse, dependencies=[Depends(_verify_api_key)])
    def retrieve(
        query: str = Query(..., min_length=1),
        as_of: Optional[str] = Query(default=None),
        context: Optional[str] = Query(default=None),
        top_k: int = Query(default=5, ge=1, le=50),
        svc: MemoryService = Depends(get_svc),
    ) -> RetrieveResponse:
        hits = svc.retrieve(query=query, as_of=as_of, context=context, top_k=top_k)
        items = [
            RetrieveItemOut(
                id=h.node.id,
                subject=h.node.subject,
                attribute=h.node.attribute,
                value=h.node.value,
                context=h.node.context,
                status=h.node.status,
                source=h.node.source,
                source_reliability=h.node.source_reliability,
                confidence=h.node.confidence,
                temporal_confidence=h.temporal_confidence,
                score=h.score,
                valid_from=h.node.valid_from,
                valid_to=h.node.valid_to,
                needs_review=h.node.needs_review,
                review_state=h.node.review_state,
                provenance=h.provenance_summary,
            )
            for h in hits
        ]
        return RetrieveResponse(query=query, as_of=as_of, context=context, results=items)

    @app.get("/review-alerts", dependencies=[Depends(_verify_api_key)])
    def review_alerts(svc: MemoryService = Depends(get_svc)) -> dict[str, Any]:
        return svc.get_review_alerts()

    @app.post("/review/resolve", response_model=DecisionOut, dependencies=[Depends(_verify_write_access)])
    def resolve_dispute(
        req: ResolveDisputeRequest,
        svc: MemoryService = Depends(get_svc),
    ) -> DecisionOut:
        rec = svc.resolve_dispute(
            item_id=req.item_id,
            winner_node_id=req.winner_node_id,
            reviewer=req.reviewer,
            note=req.note,
            decision_time=req.decision_time,
        )
        return DecisionOut(**rec.to_dict())

    @app.get("/diff", dependencies=[Depends(_verify_api_key)])
    def diff(
        date_a: str = Query(..., min_length=4),
        date_b: str = Query(..., min_length=4),
        entity: Optional[str] = Query(default=None),
        decision_type: Optional[str] = Query(default=None),
        context: Optional[str] = Query(default=None),
        svc: MemoryService = Depends(get_svc),
    ) -> dict[str, Any]:
        filters: dict[str, Any] = {}
        if entity:
            filters["entities"] = [entity]
        if decision_type:
            filters["decision_types"] = [decision_type]
        if context:
            filters["context"] = context
        return svc.diff_between(date_a=date_a, date_b=date_b, filters=filters)

    @app.get("/ask", dependencies=[Depends(_verify_api_key)])
    def ask(
        question: str = Query(..., min_length=1),
        as_of: Optional[str] = Query(default=None),
        context: Optional[str] = Query(default=None),
        top_k: int = Query(default=5, ge=1, le=20),
        svc: MemoryService = Depends(get_svc),
    ) -> dict[str, Any]:
        ans = svc.answer_question(question=question, as_of=as_of, context=context, top_k=top_k)
        hits = svc.retrieve(query=question, as_of=as_of, context=context, top_k=top_k)
        raw = ans.to_dict()
        citations = [
            {
                **c,
                "memory_id": c.get("node_id"),
            }
            for c in raw.get("citations", [])
        ]
        warnings: list[str] = []
        if ans.needs_review:
            warnings.append("This fact or an upstream dependency is flagged for human review.")
        return {
            **raw,
            "question": question,
            "as_of": as_of,
            "context": context,
            "answer": ans.answer_text,
            "citations": citations,
            "warnings": warnings,
            "hits": [
                {
                    "id": h.node.id,
                    "subject": h.node.subject,
                    "attribute": h.node.attribute,
                    "value": h.node.value,
                    "context": h.node.context,
                    "status": h.node.status,
                    "source": h.node.source,
                    "source_reliability": h.node.source_reliability,
                    "confidence": h.node.confidence,
                    "temporal_confidence": h.temporal_confidence,
                    "score": h.score,
                    "valid_from": h.node.valid_from,
                    "valid_to": h.node.valid_to,
                    "needs_review": h.node.needs_review,
                    "review_state": h.node.review_state,
                    "provenance": h.provenance_summary,
                }
                for h in hits
            ],
        }

    @app.get("/memories", dependencies=[Depends(_verify_api_key)])
    def memories(
        status: Optional[str] = Query(default=None),
        subject: Optional[str] = Query(default=None),
        attribute: Optional[str] = Query(default=None),
        svc: MemoryService = Depends(get_svc),
    ) -> dict[str, Any]:
        statuses = [s.strip() for s in status.split(",") if s.strip()] if status else None
        nodes = svc.list_memories(statuses=statuses, subject=subject, attribute=attribute)
        edges = svc.list_edges()
        return {
            "memories": [n.to_dict() for n in nodes],
            "edges": edges,
            "graph_health": svc.get_graph_health(),
        }

    @app.get("/decisions", dependencies=[Depends(_verify_api_key)])
    def decisions(svc: MemoryService = Depends(get_svc)) -> dict[str, Any]:
        return {"decisions": [d.to_dict() for d in svc.list_decisions()]}

    @app.post("/review/verify", response_model=DecisionOut, dependencies=[Depends(_verify_write_access)])
    def verify_node(req: VerifyNodeRequest, svc: MemoryService = Depends(get_svc)) -> DecisionOut:
        rec = svc.verify_node(
            node_id=req.node_id,
            reviewer=req.reviewer,
            note=req.note,
            decision_time=req.decision_time,
        )
        return DecisionOut(**rec.to_dict())

    @app.get("/constraints", dependencies=[Depends(_verify_api_key)])
    def constraints(svc: MemoryService = Depends(get_svc)) -> dict[str, Any]:
        return {
            "constraints": [c.to_dict() for c in svc.list_constraints()],
            "alerts": [a.to_dict() for a in svc.list_constraint_alerts(status=None)],
        }

    @app.post("/constraints", dependencies=[Depends(_verify_write_access)])
    def add_constraint(req: ConstraintCreateRequest, svc: MemoryService = Depends(get_svc)) -> dict[str, Any]:
        rule = svc.add_constraint(req.model_dump())
        return {"constraint": rule.to_dict()}

    @app.get("/reliability", dependencies=[Depends(_verify_api_key)])
    def reliability(svc: MemoryService = Depends(get_svc)) -> dict[str, Any]:
        return {
            "stats": svc.get_source_reliabilities(),
            "history": svc.get_reliability_history(),
        }

    @app.get("/eval/reports", dependencies=[Depends(_verify_api_key)])
    def eval_reports() -> dict[str, Any]:
        reports_dir = BASE_DIR / "eval" / "reports"
        def _load(name: str) -> Any:
            p = reports_dir / name
            return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None

        return {
            "benchmark_v3_test": _load("benchmark_v3_test_comparison.json"),
            "benchmark_v3_dev": _load("benchmark_v3_dev_comparison.json"),
            "ablations_v3_dev": _load("ablations_benchmark_v3_dev.json"),
            "longmemeval": _load("longmemeval_public_subset.json"),
            "legacy_v1": _load("legacy_v1_test_comparison.json"),
        }

    # Serve built Vite frontend bundle when present without masking API routes.
    dist_dir = BASE_DIR / "frontend" / "dist"
    if dist_dir.exists() and (dist_dir / "index.html").exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend_assets")

        @app.get("/", include_in_schema=False)
        def serve_root() -> FileResponse:
            return FileResponse(str(dist_dir / "index.html"))

        @app.get("/console", include_in_schema=False)
        @app.get("/benchmarks", include_in_schema=False)
        @app.get("/how-it-works", include_in_schema=False)
        def serve_spa_routes() -> FileResponse:
            return FileResponse(str(dist_dir / "index.html"))

    return app


app = create_app()


def run_api() -> None:
    import uvicorn

    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("memorymesh.api:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    run_api()
