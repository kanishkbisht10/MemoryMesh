"""Phase 4: FastAPI REST service wrapping MemoryService (local-first, zero decision logic)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from memorymesh.config import BASE_DIR, CACHE_PATH, DB_PATH
from memorymesh.service import MemoryService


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


def _verify_api_key(x_api_key: Optional[str] = Header(default=None)) -> None:
    expected = os.getenv("MEMORYMESH_API_KEY", "").strip()
    if expected and x_api_key != expected:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key")


def create_app(service: Optional[MemoryService] = None) -> FastAPI:
    app = FastAPI(
        title="MemoryMesh API",
        version="3.1.0",
        description="Conflict-aware long-term AI memory service.",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.state.service = service

    def get_svc() -> MemoryService:
        if app.state.service is None:
            app.state.service = MemoryService(db_path=DB_PATH, cache_path=CACHE_PATH)
        return app.state.service

    @app.exception_handler(ValueError)
    async def value_error_handler(_request: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(Exception)
    async def generic_error_handler(_request: Request, _exc: Exception) -> JSONResponse:
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})

    @app.get("/health", response_model=HealthResponse)
    def health(svc: MemoryService = Depends(get_svc)) -> HealthResponse:
        alerts = svc.get_review_alerts()
        return HealthResponse(
            status="ok",
            schema_version=svc.get_schema_version(),
            memories_count=len(svc.list_memories()),
            open_review_items=len(alerts["review_items"]),
            open_constraint_alerts=len(alerts["constraint_alerts"]),
        )

    @app.post("/ingest", response_model=IngestResponse, dependencies=[Depends(_verify_api_key)])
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

    @app.post("/ingest/batch", response_model=IngestResponse, dependencies=[Depends(_verify_api_key)])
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

    @app.post("/review/resolve", response_model=DecisionOut, dependencies=[Depends(_verify_api_key)])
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

    @app.post("/review/verify", response_model=DecisionOut, dependencies=[Depends(_verify_api_key)])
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

    @app.post("/constraints", dependencies=[Depends(_verify_api_key)])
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

    uvicorn.run("memorymesh.api:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    run_api()
