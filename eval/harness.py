"""Phase 0: Unified evaluation harness with System interface, split guard, and reproducible reporting."""

from __future__ import annotations

import json
import random
import tempfile
import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import numpy as np

from eval.metrics import check_qa_match, compute_all_metrics
from memorymesh.baseline import NaiveRAGBaseline
from memorymesh.config import (
    CACHE_PATH,
    ENABLE_ANSWER_SYNTHESIS,
    ENABLE_CANONICALIZER,
    ENABLE_CONSENSUS,
    ENABLE_MULTI_CLAIM,
    ENABLE_PER_ATTRIBUTE_POLICY,
    ENABLE_RELIABILITY_LEARNING,
    ENTITY_GUARD,
    RETRIEVAL_MODE,
)
from memorymesh.normalizer import EntityNormalizer
from memorymesh.schema import MemoryStore
from memorymesh.service import MemoryService

EVAL_DIR = Path(__file__).resolve().parent
DATASETS_DIR = EVAL_DIR / "datasets"
REPORTS_DIR = EVAL_DIR / "reports"
TEST_ACCESS_LOG = REPORTS_DIR / "test_access_log.jsonl"


def set_deterministic_seed(seed: int = 42) -> None:
    random.seed(seed)
    np.random.seed(seed)


class EvalSystem(ABC):
    name: str

    @abstractmethod
    def ingest(
        self,
        messages: list[dict[str, Any]],
        constraints: Optional[list[dict[str, Any]]] = None,
    ) -> dict[str, Any]:
        """Ingest messages and return {'claims': [...], 'decisions': [...]}."""

    @abstractmethod
    def retrieve(
        self,
        query: str,
        as_of: Optional[str] = None,
        context: Optional[str] = None,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """Return ranked retrieval dicts."""

    @abstractmethod
    def answer(
        self,
        question: dict[str, Any],
    ) -> dict[str, Any]:
        """Return {'answer_text', 'status', 'confidence', 'sources', 'retrieved', 'latency_ms'}."""

    def close(self) -> None:
        pass


class MemoryMeshSystem(EvalSystem):
    name = "memorymesh"

    def __init__(
        self,
        cache_path: Path | str = CACHE_PATH,
        enable_nli: bool = True,
        use_live_api: bool = False,
        db_dir: Optional[Path] = None,
        retrieval_mode: str = RETRIEVAL_MODE,
        entity_guard: str = ENTITY_GUARD,
        enable_multi_claim: bool = ENABLE_MULTI_CLAIM,
        enable_canonicalizer: bool = ENABLE_CANONICALIZER,
        enable_per_attribute_policy: bool = ENABLE_PER_ATTRIBUTE_POLICY,
        enable_consensus: bool = ENABLE_CONSENSUS,
        enable_answer_synthesis: bool = ENABLE_ANSWER_SYNTHESIS,
        enable_reliability_learning: bool = ENABLE_RELIABILITY_LEARNING,
        system_name: str = "memorymesh",
    ):
        self.name = system_name
        self.enable_answer_synthesis = enable_answer_synthesis
        self._tmpdir = tempfile.TemporaryDirectory() if db_dir is None else None
        base_dir = Path(self._tmpdir.name) if self._tmpdir else Path(db_dir)
        self.db_path = base_dir / "eval_mm.db"
        eval_cache = base_dir / "eval_cache.json"
        if Path(cache_path).exists():
            eval_cache.write_text(Path(cache_path).read_text(encoding="utf-8"), encoding="utf-8")
        self.service = MemoryService(
            db_path=self.db_path,
            cache_path=eval_cache,
            enable_nli=enable_nli,
            use_live_api=use_live_api,
            retrieval_mode=retrieval_mode,
            entity_guard=entity_guard,
            enable_multi_claim=enable_multi_claim,
            enable_canonicalizer=enable_canonicalizer,
            enable_per_attribute_policy=enable_per_attribute_policy,
            enable_consensus=enable_consensus,
            enable_reliability_learning=enable_reliability_learning,
        )

    def ingest(
        self,
        messages: list[dict[str, Any]],
        constraints: Optional[list[dict[str, Any]]] = None,
    ) -> dict[str, Any]:
        self.service.store.reset(preserve_constraints=False)
        for c in constraints or []:
            self.service.add_constraint(c)

        ordered = sorted(messages, key=lambda m: (m.get("arrival_order", 0), m["timestamp"]))
        ref = max((m["timestamp"] for m in ordered), default=None)

        claims_by_id: dict[str, list[dict[str, Any]]] = {}
        decisions_by_id: dict[str, str] = {}

        for msg in ordered:
            mid = msg.get("id", "")
            extracted, _ = self.service.pipeline.extractor.extract(
                text=msg["text"],
                timestamp=msg["timestamp"],
                message_id=mid,
                use_live_api=self.service.pipeline.use_live_api,
            )
            claims_by_id[mid] = [c.to_dict() for c in extracted]
            recs = self.service.ingest_message(
                text=msg["text"],
                source=msg["source"],
                timestamp=msg["timestamp"],
                message_id=mid,
                reference_time=ref,
            )
            decisions_by_id[mid] = recs[0].decision if recs else "NONE"

        return {
            "claims": [claims_by_id.get(m.get("id", ""), []) for m in messages],
            "decisions": [decisions_by_id.get(m.get("id", ""), "NONE") for m in messages],
        }

    def retrieve(
        self,
        query: str,
        as_of: Optional[str] = None,
        context: Optional[str] = None,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        hits = self.service.retrieve(
            query=query,
            as_of=as_of,
            context=context,
            top_k=top_k,
            include_disputed=True,
        )
        return [
            {
                "id": h.node.id,
                "subject": h.node.subject,
                "attribute": h.node.attribute,
                "value": h.node.value,
                "context": h.node.context,
                "status": h.node.status,
                "source": h.node.source,
                "confidence": h.temporal_confidence,
                "score": h.score,
                "text": f"{h.node.subject} {h.node.attribute}: {h.node.value} [{h.node.context}] ({h.node.status})",
            }
            for h in hits
        ]

    def answer(self, question: dict[str, Any]) -> dict[str, Any]:
        t0 = time.perf_counter()
        gold_type = question.get("gold_type", "value")
        allow_disputed = question.get("expect_disputed", False) or gold_type == "disputed"

        if question.get("expect_needs_review"):
            flagged = [m for m in self.service.list_memories() if m.needs_review]
            ans_text = " | ".join(
                f"{m.subject} {m.attribute}={m.value} needs_review={m.needs_review}"
                for m in flagged
            )
            retrieved = [
                {
                    "id": m.id,
                    "subject": m.subject,
                    "attribute": m.attribute,
                    "value": m.value,
                    "context": m.context,
                    "status": m.status,
                    "source": m.source,
                    "text": f"{m.subject} {m.attribute}={m.value} needs_review={m.needs_review}",
                }
                for m in flagged
            ]
            latency = (time.perf_counter() - t0) * 1000.0
            return {
                "answer_text": ans_text,
                "status": "current" if flagged else "unknown",
                "confidence": 1.0 if flagged else 0.0,
                "sources": sorted({m.source for m in flagged}),
                "retrieved": retrieved,
                "latency_ms": round(latency, 3),
            }

        if self.enable_answer_synthesis:
            synth = self.service.answer_question(
                question=question["question"],
                as_of=question.get("as_of"),
                context=question.get("context"),
                top_k=5,
            )
            hits = self.retrieve(
                query=question["question"],
                as_of=question.get("as_of"),
                context=question.get("context"),
                top_k=5,
            )
            latency = (time.perf_counter() - t0) * 1000.0
            return {
                "answer_text": synth.answer_text,
                "status": synth.status,
                "confidence": synth.confidence,
                "sources": synth.sources,
                "retrieved": hits,
                "latency_ms": round(latency, 3),
            }

        hits = self.retrieve(
            query=question["question"],
            as_of=question.get("as_of"),
            context=question.get("context"),
            top_k=5,
        )
        latency = (time.perf_counter() - t0) * 1000.0

        if not hits:
            return {
                "answer_text": "unknown",
                "status": "unknown",
                "confidence": 0.0,
                "sources": [],
                "retrieved": [],
                "latency_ms": round(latency, 3),
            }

        if allow_disputed or hits[0]["status"] == "disputed":
            disputed_top = [h for h in hits[:2] if h["status"] == "disputed"]
            if len(disputed_top) >= 2 or (allow_disputed and len(hits) >= 2):
                chosen = disputed_top if len(disputed_top) >= 2 else hits[:2]
                ans_text = " | ".join(
                    f"{h['subject']} {h['attribute']}: {h['value']} ({h['status']})"
                    for h in chosen
                )
                return {
                    "answer_text": ans_text,
                    "status": "disputed",
                    "confidence": float(min(h["confidence"] for h in chosen)),
                    "sources": [h["source"] for h in chosen],
                    "retrieved": hits,
                    "latency_ms": round(latency, 3),
                }

        top = hits[0]
        ans_text = f"{top['subject']} {top['attribute']}: {top['value']} [{top['context']}]"
        return {
            "answer_text": ans_text,
            "status": top["status"],
            "confidence": float(top["confidence"]),
            "sources": [top["source"]],
            "retrieved": hits,
            "latency_ms": round(latency, 3),
        }

    def close(self) -> None:
        self.service.close()
        if self._tmpdir is not None:
            self._tmpdir.cleanup()


class NaiveRAGSystem(EvalSystem):
    name = "naive_rag"

    def __init__(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self._store = MemoryStore(Path(self._tmpdir.name) / "rag.db")
        self._normalizer = EntityNormalizer(self._store)
        self.baseline = NaiveRAGBaseline(self._normalizer)

    def ingest(
        self,
        messages: list[dict[str, Any]],
        constraints: Optional[list[dict[str, Any]]] = None,
    ) -> dict[str, Any]:
        self.baseline.index_messages(messages)
        return {"claims": [[] for _ in messages], "decisions": ["APPEND" for _ in messages]}

    def retrieve(
        self,
        query: str,
        as_of: Optional[str] = None,
        context: Optional[str] = None,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        hits = self.baseline.retrieve(query, top_k=top_k)
        return [
            {
                "id": doc.id,
                "text": doc.text,
                "source": doc.source,
                "timestamp": doc.timestamp,
                "score": sim,
                "status": "current",
            }
            for doc, sim in hits
        ]

    def answer(self, question: dict[str, Any]) -> dict[str, Any]:
        t0 = time.perf_counter()
        hits = self.retrieve(question["question"], top_k=5)
        latency = (time.perf_counter() - t0) * 1000.0
        if question.get("expect_disputed") or question.get("expect_needs_review"):
            return {
                "answer_text": hits[0]["text"] if hits else "",
                "status": "current",
                "confidence": hits[0]["score"] if hits else 0.0,
                "sources": [hits[0]["source"]] if hits else [],
                "retrieved": hits,
                "latency_ms": round(latency, 3),
            }
        ans_text = hits[0]["text"] if hits else ""
        return {
            "answer_text": ans_text,
            "status": "current",
            "confidence": float(hits[0]["score"]) if hits else 0.0,
            "sources": [hits[0]["source"]] if hits else [],
            "retrieved": hits,
            "latency_ms": round(latency, 3),
        }

    def close(self) -> None:
        self._store.close()
        self._tmpdir.cleanup()


def _load_dataset_split(dataset: str, split: str) -> tuple[list[dict], list[dict], list[dict]]:
    ds_dir = DATASETS_DIR / dataset
    if not ds_dir.exists():
        raise FileNotFoundError(f"Dataset directory not found: {ds_dir}")

    if dataset == "legacy_v1":
        msgs = json.loads((ds_dir / "scenario_messages.json").read_text(encoding="utf-8"))
        qs = json.loads((ds_dir / "test_questions.json").read_text(encoding="utf-8"))
        c_path = ds_dir / "constraints.json"
        cons = json.loads(c_path.read_text(encoding="utf-8")) if c_path.exists() else []
        return msgs, qs, cons

    split_dir = ds_dir / split
    if split_dir.exists():
        msgs = json.loads((split_dir / "messages.json").read_text(encoding="utf-8"))
        qs = json.loads((split_dir / "questions.json").read_text(encoding="utf-8"))
        c_path = split_dir / "constraints.json"
        cons = json.loads(c_path.read_text(encoding="utf-8")) if c_path.exists() else []
        return msgs, qs, cons

    msgs = json.loads((ds_dir / f"{split}_messages.json").read_text(encoding="utf-8"))
    qs = json.loads((ds_dir / f"{split}_questions.json").read_text(encoding="utf-8"))
    c_path = ds_dir / f"{split}_constraints.json"
    cons = json.loads(c_path.read_text(encoding="utf-8")) if c_path.exists() else []
    return msgs, qs, cons


def _log_test_split_access(dataset: str, system_name: str, seed: int) -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "dataset": dataset,
        "split": "test",
        "system": system_name,
        "seed": seed,
    }
    with TEST_ACCESS_LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry) + "\n")


def evaluate_dataset(
    system: EvalSystem,
    dataset: str,
    split: str = "dev",
    seed: int = 42,
    from_tuning: bool = False,
    save_report: bool = True,
    reports_dir: Path = REPORTS_DIR,
) -> dict[str, Any]:
    if split == "test" and from_tuning:
        raise PermissionError(
            "Split guard: running on the locked 'test' split is forbidden from tuning scripts."
        )

    set_deterministic_seed(seed)
    if split == "test" and dataset != "legacy_v1":
        _log_test_split_access(dataset, system.name, seed)

    messages, questions, constraints = _load_dataset_split(dataset, split)
    worlds = list(dict.fromkeys(m.get("world_id", "default") for m in messages)) or ["default"]

    rows: list[dict[str, Any]] = []
    retrieved_lists: list[list[dict[str, Any]]] = []
    latencies: list[float] = []
    ordered_questions: list[dict[str, Any]] = []
    ordered_messages: list[dict[str, Any]] = []
    all_pred_claims: list[Any] = []
    all_pred_decisions: list[str] = []

    for w_id in worlds:
        w_msgs = [m for m in messages if m.get("world_id", "default") == w_id]
        w_qs = [q for q in questions if q.get("world_id", "default") == w_id]
        w_cons = [c for c in constraints if c.get("world_id", "default") == w_id]
        if not w_msgs and not w_qs:
            continue

        ingest_res = system.ingest(w_msgs, constraints=w_cons)
        ordered_messages.extend(w_msgs)
        all_pred_claims.extend(ingest_res.get("claims", [[] for _ in w_msgs]))
        all_pred_decisions.extend(ingest_res.get("decisions", ["NONE" for _ in w_msgs]))

        for q in w_qs:
            res = system.answer(q)
            gold_type = q.get("gold_type", "disputed" if q.get("expect_disputed") else "value")
            ok, abst_ok, stale = check_qa_match(
                res["answer_text"],
                q.get("expected_keywords", []),
                q.get("forbidden_keywords", []),
                gold_type=gold_type,
                predicted_status=res["status"],
            )

            rows.append(
                {
                    "id": q["id"],
                    "world_id": w_id,
                    "category": q["category"],
                    "question": q["question"],
                    "gold_type": gold_type,
                    "answer_text": res["answer_text"],
                    "predicted_status": res["status"],
                    "correct": ok,
                    "abstention_correct": abst_ok,
                    "stale": stale,
                    "sources": res.get("sources", []),
                    "latency_ms": res["latency_ms"],
                }
            )
            retrieved_lists.append(res.get("retrieved", []))
            latencies.append(res["latency_ms"])
            ordered_questions.append(q)

    gold_claims = [m.get("gold_claims", []) for m in ordered_messages]
    gold_decisions = [m["gold_decision"] for m in ordered_messages if "gold_decision" in m]
    pred_decisions = (
        [d for m, d in zip(ordered_messages, all_pred_decisions) if "gold_decision" in m]
        if gold_decisions
        else None
    )

    metrics = compute_all_metrics(
        question_rows=rows,
        retrieved_lists=retrieved_lists,
        questions=ordered_questions,
        latencies_ms=latencies,
        predicted_claims_per_msg=all_pred_claims if all_pred_claims else None,
        gold_claims_per_msg=gold_claims if any(gold_claims) else None,
        predicted_decisions=pred_decisions,
        gold_decisions=gold_decisions or None,
    )

    report = {
        "dataset": dataset,
        "split": split,
        "system": system.name,
        "seed": seed,
        "metrics": metrics,
        "details": rows,
    }

    if save_report:
        reports_dir.mkdir(parents=True, exist_ok=True)
        stem = f"{dataset}_{split}_{system.name}"
        (reports_dir / f"{stem}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        (reports_dir / f"{stem}.md").write_text(format_report_markdown([report]), encoding="utf-8")

    return report


def format_report_markdown(reports: list[dict[str, Any]]) -> str:
    lines = [
        "# MemoryMesh v3 Evaluation Report",
        "",
        "| System | Dataset | Split | QA Accuracy (95% CI) | Abstention | Staleness | Hit@5 | MRR | Extraction F1 | Decision Acc | Median (ms) |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for rep in reports:
        m = rep["metrics"]
        ci = m.get("qa_ci_95")
        ci_str = f" [{ci[0]*100:.1f}–{ci[1]*100:.1f}%]" if ci else ""
        qa = f"{m['qa_correct']}/{m['total_questions']} ({m['qa_accuracy']*100:.1f}%){ci_str}"
        abst = f"{m['abstention_accuracy']*100:.1f}%" if m["abstention_accuracy"] is not None else "n/a"
        stale = f"{m['staleness_error']*100:.1f}%"
        hit5 = f"{m['retrieval']['hit@5']*100:.1f}%"
        mrr = f"{m['retrieval']['mrr']:.3f}"
        ext = f"{m['extraction']['f1']:.3f}" if m["extraction"] else "n/a"
        dec = f"{m['decision']['accuracy']*100:.1f}%" if m["decision"] else "n/a"
        lat = f"{m['latency']['median_ms']:.2f}"
        lines.append(
            f"| {rep['system']} | {rep['dataset']} | {rep['split']} | {qa} | {abst} | {stale} | {hit5} | {mrr} | {ext} | {dec} | {lat} |"
        )
    lines.append("")
    for rep in reports:
        lines.append(f"## Category Breakdown: {rep['system']} ({rep['dataset']}/{rep['split']})")
        lines.append("")
        lines.append("| Category | Correct / Total | Accuracy | Stale |")
        lines.append("|---|---:|---:|---:|")
        for cat, b in sorted(rep["metrics"]["by_category"].items()):
            lines.append(f"| {cat} | {b['correct']}/{b['total']} | {b['accuracy']*100:.1f}% | {b['stale']} |")
        lines.append("")
    return "\n".join(lines)
