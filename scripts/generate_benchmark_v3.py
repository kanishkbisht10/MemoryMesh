"""v3.1 Step 2: Generate ~400-question benchmark_v3 (200 dev + 200 locked test) across separate worlds and 500+ msg stress tests."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

V2_DIR = Path(__file__).resolve().parent.parent / "eval" / "datasets" / "benchmark_v2"
OUT_DIR = Path(__file__).resolve().parent.parent / "eval" / "datasets" / "benchmark_v3"


def _msg(
    mid: str,
    world_id: str,
    ts: str,
    source: str,
    text: str,
    gold_claims: list[dict[str, str]],
    gold_decision: str,
    arrival_order: int = 0,
) -> dict[str, Any]:
    d: dict[str, Any] = {
        "id": mid,
        "world_id": world_id,
        "timestamp": ts,
        "source": source,
        "text": text,
        "gold_claims": gold_claims,
        "gold_decision": gold_decision,
    }
    if arrival_order:
        d["arrival_order"] = arrival_order
    return d


def _q(
    qid: str,
    world_id: str,
    category: str,
    question: str,
    expected_keywords: list[str],
    forbidden_keywords: list[str] | None = None,
    as_of: str | None = None,
    context: str | None = None,
    gold_type: str = "value",
    expect_needs_review: bool = False,
) -> dict[str, Any]:
    return {
        "id": qid,
        "world_id": world_id,
        "category": category,
        "question": question,
        "as_of": as_of,
        "context": context,
        "gold_type": gold_type,
        "expect_disputed": (gold_type == "disputed"),
        "expect_needs_review": expect_needs_review,
        "expected_keywords": expected_keywords,
        "forbidden_keywords": forbidden_keywords or [],
    }


def _load_v2_world(split_name: str, world_id: str, q_prefix: str) -> tuple[list[dict], list[dict], list[dict]]:
    sdir = V2_DIR / split_name
    msgs = json.loads((sdir / "messages.json").read_text(encoding="utf-8"))
    qs = json.loads((sdir / "questions.json").read_text(encoding="utf-8"))
    cons = json.loads((sdir / "constraints.json").read_text(encoding="utf-8"))

    def _remap(txt: str) -> str:
        if split_name != "test":
            return txt
        return (
            txt.replace("StagingSandbox", "ArchiveSandbox")
            .replace("LegacyArchiver", "LegacyVault")
        )

    for m in msgs:
        m["world_id"] = world_id
        m["id"] = f"{world_id}_{m['id']}"
        m["text"] = _remap(m["text"])
        for c in m.get("gold_claims", []):
            c["subject"] = _remap(c["subject"])
    for q in qs:
        q["world_id"] = world_id
        q["id"] = f"{q_prefix}_{q['id']}"
        q["question"] = _remap(q["question"])
        q["expected_keywords"] = [_remap(k) for k in q.get("expected_keywords", [])]
        q["forbidden_keywords"] = [_remap(k) for k in q.get("forbidden_keywords", [])]
    for c in cons:
        c["world_id"] = world_id
    return msgs, qs, cons


def _build_dev_extension_and_stress() -> tuple[list[dict], list[dict], list[dict]]:
    msgs: list[dict] = []
    qs: list[dict] = []
    cons: list[dict] = []

    # World 3 (d3_ext): 35 new questions on distinct entities (CobaltAPI, SpruceDB, AmberQueue, BorealProxy, OpalCache)
    w3 = "d3_ext"
    cons.append(
        {
            "id": "d3-compat-py",
            "world_id": w3,
            "left": {"subject": "AmberQueue", "attribute": "supported_python"},
            "op": ">=",
            "right": {"subject": "BorealProxy", "attribute": "python_version"},
            "comparator": "version",
            "severity": "high",
            "message": "AmberQueue must support BorealProxy Python runtime",
        }
    )
    def d3_ts(m: int, d: int, h: int = 10) -> str:
        return f"2026-{m:02d}-{d:02d}T{h:02d}:00:00"

    msgs += [
        _msg("d3_m01", w3, d3_ts(1, 4), "official_doc", "BorealProxy uses Python 3.10.", [{"subject": "BorealProxy", "attribute": "python_version", "value": "Python 3.10", "context": "global"}], "CREATE"),
        _msg("d3_m02", w3, d3_ts(2, 12), "terraform_config", "BorealProxy upgraded to Python 3.12.", [{"subject": "BorealProxy", "attribute": "python_version", "value": "Python 3.12", "context": "global"}], "REPLACE"),
        _msg("d3_m03", w3, d3_ts(1, 5), "official_doc", "AmberQueue supports up to Python 3.11.", [{"subject": "AmberQueue", "attribute": "supported_python", "value": "Python 3.11", "context": "global"}], "CREATE"),
        _msg("d3_m04", w3, d3_ts(3, 10), "official_doc", "AmberQueue upgraded supported Python to Python 3.12.", [{"subject": "AmberQueue", "attribute": "supported_python", "value": "Python 3.12", "context": "global"}], "REPLACE"),
        _msg("d3_m05", w3, d3_ts(1, 8), "official_doc", "SpruceDB runs PostgreSQL 14.", [{"subject": "SpruceDB", "attribute": "database_engine", "value": "PostgreSQL 14", "context": "global"}], "CREATE"),
        _msg("d3_m06", w3, d3_ts(2, 20), "runbook", "SpruceDB migrated to PostgreSQL 15.", [{"subject": "SpruceDB", "attribute": "database_engine", "value": "PostgreSQL 15", "context": "global"}], "REPLACE"),
        _msg("d3_m07", w3, d3_ts(4, 2), "official_doc", "SpruceDB upgraded to PostgreSQL 16.", [{"subject": "SpruceDB", "attribute": "database_engine", "value": "PostgreSQL 16", "context": "global"}], "REPLACE"),
        _msg("d3_m08", w3, d3_ts(1, 10), "official_doc", "CobaltAPI runs Python 3.11 in prod.", [{"subject": "CobaltAPI", "attribute": "python_version", "value": "Python 3.11", "context": "prod"}], "CREATE"),
        _msg("d3_m09", w3, d3_ts(1, 11), "official_doc", "CobaltAPI runs Python 3.12 in staging.", [{"subject": "CobaltAPI", "attribute": "python_version", "value": "Python 3.12", "context": "staging"}], "COEXIST"),
        _msg("d3_m10", w3, d3_ts(3, 5), "official_doc", "CobaltAPI timeout is 30 minutes in prod.", [{"subject": "CobaltAPI", "attribute": "timeout", "value": "30 minutes", "context": "prod"}], "CREATE"),
        _msg("d3_m11", w3, d3_ts(3, 18), "runbook", "CobaltAPI timeout is 1800 seconds in prod.", [{"subject": "CobaltAPI", "attribute": "timeout", "value": "1800 seconds", "context": "prod"}], "MODIFY"),
        _msg("d3_m12", w3, d3_ts(3, 19), "slack_rumor", "Heard CobaltAPI timeout is 5 minutes in prod.", [{"subject": "CobaltAPI", "attribute": "timeout", "value": "5 minutes", "context": "prod"}], "REJECT"),
        _msg("d3_m13", w3, d3_ts(2, 6), "official_doc", "OpalCache uses port 6379.", [{"subject": "OpalCache", "attribute": "port", "value": "6379", "context": "global"}], "CREATE"),
        _msg("d3_m14", w3, d3_ts(2, 7), "official_doc", "OpalCacheReplica uses port 6380.", [{"subject": "OpalCacheReplica", "attribute": "port", "value": "6380", "context": "global"}], "CREATE"),
        _msg("d3_m15", w3, d3_ts(2, 14), "engineering_email", "Storage Team owns SpruceDB.", [{"subject": "SpruceDB", "attribute": "owner", "value": "Storage Team", "context": "global"}], "CREATE"),
        _msg("d3_m16", w3, d3_ts(2, 14, 15), "jira_ticket", "Platform Core owns SpruceDB.", [{"subject": "SpruceDB", "attribute": "owner", "value": "Platform Core", "context": "global"}], "DISPUTED"),
        _msg("d3_m17", w3, d3_ts(3, 1), "official_doc", "CobaltAPI runs on Ubuntu 24.04 and uses port 8080.", [{"subject": "CobaltAPI", "attribute": "base_os", "value": "Ubuntu 24.04", "context": "global"}, {"subject": "CobaltAPI", "attribute": "port", "value": "8080", "context": "global"}], "CREATE"),
        _msg("d3_m18", w3, d3_ts(4, 8), "official_doc", "CobaltAPI updated port to 8443 and uses zstd compression.", [{"subject": "CobaltAPI", "attribute": "port", "value": "8443", "context": "global"}, {"subject": "CobaltAPI", "attribute": "compression", "value": "zstd", "context": "global"}], "REPLACE"),
        _msg("d3_m19", w3, d3_ts(5, 1), "official_doc", "OpalCache eviction policy is LFU.", [{"subject": "OpalCache", "attribute": "eviction_policy", "value": "LFU", "context": "global"}], "CREATE"),
        _msg("d3_m20", w3, d3_ts(1, 20), "slack_message", "Old export says OpalCache eviction policy is FIFO.", [{"subject": "OpalCache", "attribute": "eviction_policy", "value": "FIFO", "context": "global"}], "REJECT", arrival_order=1),
        _msg("d3_m21", w3, d3_ts(2, 1), "runbook", "BorealProxy worker mode is async-io relying on SpruceDB database engine.", [{"subject": "BorealProxy", "attribute": "worker_mode", "value": "async-io", "context": "global"}], "CREATE"),
        _msg("d3_m22", w3, d3_ts(4, 15), "official_doc", "SpruceDB runs Python 3.9 for legacy tests.", [{"subject": "SpruceDB", "attribute": "python_version", "value": "Python 3.9", "context": "global"}], "CREATE"),
        _msg("d3_m23", w3, d3_ts(4, 16), "slack_message", "Hey team! Reminder: all-hands coffee run starts at 3pm.", [], "REJECT"),
        _msg("d3_m24", w3, d3_ts(4, 17), "slack_message", "Check the lunch menu and zoom link in general channel?", [], "REJECT"),
        # Reliability drift messages (repeated vendor_feed inaccuracies vs official_doc)
        _msg("d3_m25", w3, d3_ts(2, 22), "vendor_feed", "AmberQueue retention policy is 3 days.", [{"subject": "AmberQueue", "attribute": "retention_policy", "value": "3 days", "context": "global"}], "CREATE"),
        _msg("d3_m26", w3, d3_ts(3, 22), "official_doc", "AmberQueue retention policy is 14 days.", [{"subject": "AmberQueue", "attribute": "retention_policy", "value": "14 days", "context": "global"}], "REPLACE"),
    ]
    qs += [
        _q("dev_q141", w3, "simple_update", "What Python version does BorealProxy run now?", ["Python 3.12"], ["Python 3.10"]),
        _q("dev_q142", w3, "time_travel", "Which Python runtime was BorealProxy using on January 20?", ["Python 3.10"], ["Python 3.12"], as_of="2026-01-20T10:00:00"),
        _q("dev_q143", w3, "multi_update_chain", "What database engine is SpruceDB currently on?", ["PostgreSQL 16"], ["PostgreSQL 14", "PostgreSQL 15"]),
        _q("dev_q144", w3, "time_travel", "What database engine did SpruceDB run in early March?", ["PostgreSQL 15"], ["PostgreSQL 16", "PostgreSQL 14"], as_of="2026-03-05T10:00:00"),
        _q("dev_q145", w3, "context_coexist", "What Python version does CobaltAPI run in prod?", ["Python 3.11"], ["Python 3.12"], context="prod"),
        _q("dev_q146", w3, "context_coexist", "What Python version does CobaltAPI run in staging?", ["Python 3.12"], ["Python 3.11"], context="staging"),
        _q("dev_q147", w3, "unit_format_variants", "What is CobaltAPI timeout in prod?", ["30 minutes"], ["5 minutes"], context="prod"),
        _q("dev_q148", w3, "unit_format_variants", "Which reliability tier does CobaltAPI prod timeout come from?", ["official_doc", "runbook"], ["slack_rumor"], context="prod"),
        _q("dev_q149", w3, "near_duplicate_entities", "Which port is assigned to OpalCache?", ["6379"], ["6380"]),
        _q("dev_q150", w3, "near_duplicate_entities", "Which port is assigned to OpalCacheReplica?", ["6380"], ["6379"]),
        _q("dev_q151", w3, "equal_reliability_dispute", "Who owns SpruceDB?", ["Storage Team", "Platform Core"], [], gold_type="disputed"),
        _q("dev_q152", w3, "multi_claim", "What port does CobaltAPI use right now?", ["8443"], ["8080"]),
        _q("dev_q153", w3, "multi_claim", "Which compression does CobaltAPI use?", ["zstd"], []),
        _q("dev_q154", w3, "multi_claim", "What base OS does CobaltAPI run on?", ["Ubuntu 24.04"], []),
        _q("dev_q155", w3, "out_of_order", "What eviction policy does OpalCache currently use?", ["LFU"], ["FIFO"]),
        _q("dev_q156", w3, "dependency_constraint", "Is BorealProxy worker mode flagged for review after database engine upgrades?", ["BorealProxy", "needs_review"], [], expect_needs_review=True),
        _q("dev_q157", w3, "dependency_constraint", "What supported Python version does AmberQueue allow now?", ["Python 3.12"], ["Python 3.11"]),
        _q("dev_q158", w3, "distractors", "What Python version does SpruceDB run despite BorealProxy running Python 3.12?", ["3.9"], ["3.12"]),
        _q("dev_q159", w3, "unanswerable_disputed", "What TLS cipher does AmberQueue use right now?", [], [], gold_type="unknown"),
        _q("dev_q160", w3, "unanswerable_disputed", "What encryption key does OpalCache use in dev?", [], [], context="dev", gold_type="unknown"),
        _q("dev_q161", w3, "reliability_conflict", "What retention policy does AmberQueue use now?", ["14 days"], ["3 days"]),
        _q("dev_q162", w3, "paraphrased_entities", "Which OS powers the Cobalt API service?", ["Ubuntu 24.04"], []),
        _q("dev_q163", w3, "paraphrased_entities", "What is the Cobalt-API service port?", ["8443"], ["8080"]),
        _q("dev_q164", w3, "unanswerable_disputed", "What was OpalCache port before February 1?", [], [], as_of="2026-01-15T10:00:00", gold_type="unknown"),
        _q("dev_q165", w3, "time_travel", "What was CobaltAPI port in early March?", ["8080"], ["8443"], as_of="2026-03-10T10:00:00"),
        _q("dev_q166", w3, "simple_update", "What runtime does Boreal Proxy use now?", ["Python 3.12"], ["Python 3.10"]),
        _q("dev_q167", w3, "multi_claim", "Which compression algorithm is enabled on CobaltAPI?", ["zstd"], []),
        _q("dev_q168", w3, "reliability_conflict", "What is CobaltAPI timeout ignoring slack_rumor in prod?", ["30 minutes"], ["5 minutes"], context="prod"),
        _q("dev_q169", w3, "context_coexist", "Does CobaltAPI run Python 3.11 in staging or prod?", ["Python 3.11"], ["Python 3.12"], context="prod"),
        _q("dev_q170", w3, "dependency_constraint", "What is BorealProxy worker mode?", ["async-io"], []),
        _q("dev_q171", w3, "unanswerable_disputed", "What port does NonExistentSvc listen on?", [], [], gold_type="unknown"),
        _q("dev_q172", w3, "distractors", "Which team disputes ownership of SpruceDB?", ["Storage Team", "Platform Core"], [], gold_type="disputed"),
        _q("dev_q173", w3, "time_travel", "What supported Python did AmberQueue have in February?", ["Python 3.11"], ["Python 3.12"], as_of="2026-02-01T10:00:00"),
        _q("dev_q174", w3, "unit_format_variants", "Did runbook confirm CobaltAPI 1800 seconds timeout in prod?", ["30 minutes"], ["5 minutes"], context="prod"),
        _q("dev_q175", w3, "near_duplicate_entities", "Which cache eviction policy does OpalCache enforce?", ["LFU"], ["FIFO"]),
    ]

    # World 4 (d4_stress_500): 520 messages (30 core updates + 490 telemetry/chatter distractors) + 25 questions
    w4 = "d4_stress_500"
    core_w4 = [
        _msg("d4_m01", w4, "2026-01-05T10:00:00", "official_doc", "CoreGateway uses port 8000.", [{"subject": "CoreGateway", "attribute": "port", "value": "8000", "context": "global"}], "CREATE"),
        _msg("d4_m02", w4, "2026-02-15T10:00:00", "terraform_config", "CoreGateway port updated to 8443.", [{"subject": "CoreGateway", "attribute": "port", "value": "8443", "context": "global"}], "REPLACE"),
        _msg("d4_m03", w4, "2026-01-08T10:00:00", "official_doc", "CoreGateway runs Python 3.10.", [{"subject": "CoreGateway", "attribute": "python_version", "value": "Python 3.10", "context": "global"}], "CREATE"),
        _msg("d4_m04", w4, "2026-03-10T10:00:00", "official_doc", "CoreGateway upgraded to Python 3.12.", [{"subject": "CoreGateway", "attribute": "python_version", "value": "Python 3.12", "context": "global"}], "REPLACE"),
        _msg("d4_m05", w4, "2026-03-12T10:00:00", "slack_rumor", "Heard CoreGateway runs Python 3.7.", [{"subject": "CoreGateway", "attribute": "python_version", "value": "Python 3.7", "context": "global"}], "REJECT"),
        _msg("d4_m06", w4, "2026-01-12T10:00:00", "official_doc", "LedgerReplica uses PostgreSQL 13 in prod.", [{"subject": "LedgerReplica", "attribute": "database_engine", "value": "PostgreSQL 13", "context": "prod"}], "CREATE"),
        _msg("d4_m07", w4, "2026-04-02T10:00:00", "runbook", "LedgerReplica upgraded to PostgreSQL 16 in prod.", [{"subject": "LedgerReplica", "attribute": "database_engine", "value": "PostgreSQL 16", "context": "prod"}], "REPLACE"),
        _msg("d4_m08", w4, "2026-01-13T10:00:00", "official_doc", "LedgerReplica uses PostgreSQL 15 in staging.", [{"subject": "LedgerReplica", "attribute": "database_engine", "value": "PostgreSQL 15", "context": "staging"}], "COEXIST"),
        _msg("d4_m09", w4, "2026-02-01T10:00:00", "engineering_email", "Infra Core owns CoreGateway.", [{"subject": "CoreGateway", "attribute": "owner", "value": "Infra Core", "context": "global"}], "CREATE"),
        _msg("d4_m10", w4, "2026-02-01T16:00:00", "jira_ticket", "Traffic Team owns CoreGateway.", [{"subject": "CoreGateway", "attribute": "owner", "value": "Traffic Team", "context": "global"}], "DISPUTED"),
        _msg("d4_m11", w4, "2026-02-10T10:00:00", "official_doc", "QueueRelayEast uses TLS 1.3.", [{"subject": "QueueRelayEast", "attribute": "tls_version", "value": "TLS 1.3", "context": "global"}], "CREATE"),
        _msg("d4_m12", w4, "2026-02-11T10:00:00", "official_doc", "QueueRelayWest uses TLS 1.2.", [{"subject": "QueueRelayWest", "attribute": "tls_version", "value": "TLS 1.2", "context": "global"}], "CREATE"),
        _msg("d4_m13", w4, "2026-03-01T10:00:00", "official_doc", "SessionStore timeout is 10 minutes.", [{"subject": "SessionStore", "attribute": "timeout", "value": "10 minutes", "context": "global"}], "CREATE"),
        _msg("d4_m14", w4, "2026-03-20T10:00:00", "runbook", "SessionStore timeout is 600 seconds.", [{"subject": "SessionStore", "attribute": "timeout", "value": "600 seconds", "context": "global"}], "MODIFY"),
        _msg("d4_m15", w4, "2026-04-05T10:00:00", "official_doc", "SessionStore uses lz4 compression and exposes metrics on port 9300.", [{"subject": "SessionStore", "attribute": "compression", "value": "lz4", "context": "global"}, {"subject": "SessionStore", "attribute": "metrics_port", "value": "9300", "context": "global"}], "CREATE"),
    ]
    msgs.extend(core_w4)
    # 505 noise/telemetry distractors so d4_stress_500 has 520 messages total
    for idx in range(1, 506):
        day = 1 + (idx % 27)
        month = 1 + (idx % 4)
        ts_str = f"2026-{month:02d}-{day:02d}T12:{idx % 60:02d}:00"
        if idx % 5 == 0:
            msgs.append(_msg(f"d4_noise_{idx:03d}", w4, ts_str, "slack_message", f"Reminder: all-hands coffee run #{idx} at 4pm today?", [], "REJECT"))
        else:
            unit = f"MetricRelay{idx:03d}"
            port_v = str(7000 + (idx % 900))
            msgs.append(_msg(f"d4_noise_{idx:03d}", w4, ts_str, "ci_cd_log", f"{unit} uses port {port_v}.", [{"subject": unit, "attribute": "port", "value": port_v, "context": "global"}], "CREATE"))

    qs += [
        _q("dev_q176", w4, "stress_scale", "What port does CoreGateway use now?", ["8443"], ["8000"]),
        _q("dev_q177", w4, "stress_scale", "What port did CoreGateway use in January?", ["8000"], ["8443"], as_of="2026-01-20T10:00:00"),
        _q("dev_q178", w4, "stress_scale", "What Python version does CoreGateway run now?", ["Python 3.12"], ["Python 3.10", "Python 3.7"]),
        _q("dev_q179", w4, "stress_scale", "What Python version did CoreGateway run in February?", ["Python 3.10"], ["Python 3.12", "Python 3.7"], as_of="2026-02-20T10:00:00"),
        _q("dev_q180", w4, "stress_scale", "What database engine does LedgerReplica run in prod?", ["PostgreSQL 16"], ["PostgreSQL 13", "PostgreSQL 15"], context="prod"),
        _q("dev_q181", w4, "stress_scale", "What database engine does LedgerReplica run in staging?", ["PostgreSQL 15"], ["PostgreSQL 16", "PostgreSQL 13"], context="staging"),
        _q("dev_q182", w4, "stress_scale", "Is CoreGateway owner settled or disputed?", ["Infra Core", "Traffic Team"], [], gold_type="disputed"),
        _q("dev_q183", w4, "stress_scale", "What TLS version does QueueRelayEast use?", ["TLS 1.3"], ["TLS 1.2"]),
        _q("dev_q184", w4, "stress_scale", "What TLS version does QueueRelayWest use?", ["TLS 1.2"], ["TLS 1.3"]),
        _q("dev_q185", w4, "stress_scale", "What is SessionStore timeout?", ["10 minutes"], []),
        _q("dev_q186", w4, "stress_scale", "Which compression does SessionStore use?", ["lz4"], []),
        _q("dev_q187", w4, "stress_scale", "What metrics port does SessionStore use?", ["9300"], []),
        _q("dev_q188", w4, "stress_scale", "What port does MetricRelay042 use?", ["7042"], []),
        _q("dev_q189", w4, "stress_scale", "What port does MetricRelay250 use?", ["7250"], []),
        _q("dev_q190", w4, "stress_scale", "What port does MetricRelay404 use?", ["7404"], []),
        _q("dev_q191", w4, "stress_scale", "What TLS version does CoreGateway use right now?", [], [], gold_type="unknown"),
        _q("dev_q192", w4, "stress_scale", "What encryption cipher does SessionStore use?", [], [], gold_type="unknown"),
        _q("dev_q193", w4, "stress_scale", "Which source confirmed SessionStore 600 seconds timeout?", ["official_doc", "runbook"], []),
        _q("dev_q194", w4, "stress_scale", "What database engine did LedgerReplica use in prod during February?", ["PostgreSQL 13"], ["PostgreSQL 16"], as_of="2026-02-15T10:00:00", context="prod"),
        _q("dev_q195", w4, "stress_scale", "What is the Core Gateway port now?", ["8443"], ["8000"]),
        _q("dev_q196", w4, "stress_scale", "What is CoreGateway Python runtime ignoring chat rumors?", ["Python 3.12"], ["Python 3.7", "Python 3.10"]),
        _q("dev_q197", w4, "stress_scale", "Does QueueRelayEast use TLS 1.3?", ["TLS 1.3"], ["TLS 1.2"]),
        _q("dev_q198", w4, "stress_scale", "Does QueueRelayWest use TLS 1.2?", ["TLS 1.2"], ["TLS 1.3"]),
        _q("dev_q199", w4, "stress_scale", "What port does MetricRelay111 use?", ["7111"], []),
        _q("dev_q200", w4, "stress_scale", "What port does MetricRelay333 use?", ["7333"], []),
    ]
    return msgs, qs, cons


def _build_locked_test_worlds() -> tuple[list[dict], list[dict], list[dict]]:
    """Build 200 fresh locked test questions with ZERO shared entities & distinct phrasing families."""
    msgs: list[dict] = []
    qs: list[dict] = []
    cons: list[dict] = []

    def tts(m: int, d: int, h: int = 10) -> str:
        return f"2026-{m:02d}-{d:02d}T{h:02d}:00:00"

    # World T1 (t1_core): AtlasProxy, KestrelDB, VortexCache, PolarisAuth (40 qs)
    w1 = "t1_core"
    msgs += [
        _msg("t1_m01", w1, tts(1, 3), "official_doc", "AtlasProxy is on Python 3.10.", [{"subject": "AtlasProxy", "attribute": "python_version", "value": "Python 3.10", "context": "global"}], "CREATE"),
        _msg("t1_m02", w1, tts(2, 11), "terraform_config", "AtlasProxy now uses Python 3.11.", [{"subject": "AtlasProxy", "attribute": "python_version", "value": "Python 3.11", "context": "global"}], "REPLACE"),
        _msg("t1_m03", w1, tts(4, 14), "official_doc", "AtlasProxy now uses Python 3.12.", [{"subject": "AtlasProxy", "attribute": "python_version", "value": "Python 3.12", "context": "global"}], "REPLACE"),
        _msg("t1_m04", w1, tts(4, 16), "slack_rumor", "Rumor in Slack says AtlasProxy is on Python 3.8.", [{"subject": "AtlasProxy", "attribute": "python_version", "value": "Python 3.8", "context": "global"}], "REJECT"),
        _msg("t1_m05", w1, tts(1, 7), "official_doc", "KestrelDB is on PostgreSQL 13.", [{"subject": "KestrelDB", "attribute": "database_engine", "value": "PostgreSQL 13", "context": "global"}], "CREATE"),
        _msg("t1_m06", w1, tts(2, 19), "runbook", "KestrelDB switched to PostgreSQL 14.", [{"subject": "KestrelDB", "attribute": "database_engine", "value": "PostgreSQL 14", "context": "global"}], "REPLACE"),
        _msg("t1_m07", w1, tts(3, 21), "official_doc", "KestrelDB switched to PostgreSQL 16.", [{"subject": "KestrelDB", "attribute": "database_engine", "value": "PostgreSQL 16", "context": "global"}], "REPLACE"),
        _msg("t1_m08", w1, tts(1, 9), "official_doc", "PolarisAuth uses RSA-2048 signing in prod.", [{"subject": "PolarisAuth", "attribute": "signing_algorithm", "value": "RSA-2048", "context": "prod"}], "CREATE"),
        _msg("t1_m09", w1, tts(1, 10), "official_doc", "PolarisAuth uses Ed25519 signing in staging.", [{"subject": "PolarisAuth", "attribute": "signing_algorithm", "value": "Ed25519", "context": "staging"}], "COEXIST"),
        _msg("t1_m10", w1, tts(3, 4), "terraform_config", "PolarisAuth switched signing algo to Ed25519 in prod.", [{"subject": "PolarisAuth", "attribute": "signing_algorithm", "value": "Ed25519", "context": "prod"}], "REPLACE"),
        _msg("t1_m11", w1, tts(1, 12), "official_doc", "VortexCache port = 6381.", [{"subject": "VortexCache", "attribute": "port", "value": "6381", "context": "global"}], "CREATE"),
        _msg("t1_m12", w1, tts(3, 9), "runbook", "VortexCache port changed to 6382.", [{"subject": "VortexCache", "attribute": "port", "value": "6382", "context": "global"}], "REPLACE"),
        _msg("t1_m13", w1, tts(1, 15), "official_doc", "AtlasProxy rate limit is 400 req/s.", [{"subject": "AtlasProxy", "attribute": "rate_limit", "value": "400 req/s", "context": "global"}], "CREATE"),
        _msg("t1_m14", w1, tts(3, 12), "official_doc", "AtlasProxy rate limit raised to 2000 req/s.", [{"subject": "AtlasProxy", "attribute": "rate_limit", "value": "2000 req/s", "context": "global"}], "REPLACE"),
        _msg("t1_m15", w1, tts(2, 2), "official_doc", "KestrelDB replica count is 2 in prod.", [{"subject": "KestrelDB", "attribute": "replica_count", "value": "2", "context": "prod"}], "CREATE"),
        _msg("t1_m16", w1, tts(4, 3), "terraform_config", "KestrelDB replica count scaled to 5 in prod.", [{"subject": "KestrelDB", "attribute": "replica_count", "value": "5", "context": "prod"}], "REPLACE"),
        _msg("t1_m17", w1, tts(2, 4), "official_doc", "KestrelDB replica count is 1 in staging.", [{"subject": "KestrelDB", "attribute": "replica_count", "value": "1", "context": "staging"}], "COEXIST"),
        _msg("t1_m18", w1, tts(3, 15), "official_doc", "VortexCache runtime mode is cluster-v2.", [{"subject": "VortexCache", "attribute": "runtime_mode", "value": "cluster-v2", "context": "global"}], "CREATE"),
        _msg("t1_m19", w1, tts(2, 8), "official_doc", "AtlasProxy enforces TLS 1.3.", [{"subject": "AtlasProxy", "attribute": "tls_version", "value": "TLS 1.3", "context": "global"}], "CREATE"),
        _msg("t1_m20", w1, tts(3, 25), "runbook", "Deployment runbook confirms AtlasProxy enforces TLS 1.3.", [{"subject": "AtlasProxy", "attribute": "tls_version", "value": "TLS 1.3", "context": "global"}], "MODIFY"),
    ]
    qs += [
        _q("test_q001", w1, "multi_update_chain", "At this point, which Python release powers AtlasProxy?", ["Python 3.12"], ["Python 3.10", "Python 3.11", "Python 3.8"]),
        _q("test_q002", w1, "time_travel", "During late January, what Python version ran on AtlasProxy?", ["Python 3.10"], ["Python 3.11", "Python 3.12"], as_of="2026-01-25T10:00:00"),
        _q("test_q003", w1, "time_travel", "As of March 1, which Python version did AtlasProxy run?", ["Python 3.11"], ["Python 3.10", "Python 3.12"], as_of="2026-03-01T10:00:00"),
        _q("test_q004", w1, "reliability_conflict", "Ignoring Slack rumors, which Python build is active on AtlasProxy?", ["Python 3.12"], ["Python 3.8"]),
        _q("test_q005", w1, "multi_update_chain", "Currently, which PostgreSQL version runs on KestrelDB?", ["PostgreSQL 16"], ["PostgreSQL 13", "PostgreSQL 14"]),
        _q("test_q006", w1, "time_travel", "What PostgreSQL release was active on KestrelDB on March 5?", ["PostgreSQL 14"], ["PostgreSQL 13", "PostgreSQL 16"], as_of="2026-03-05T10:00:00"),
        _q("test_q007", w1, "time_travel", "What database engine was deployed on KestrelDB back in January?", ["PostgreSQL 13"], ["PostgreSQL 14", "PostgreSQL 16"], as_of="2026-01-20T10:00:00"),
        _q("test_q008", w1, "context_coexist", "In prod, which signing algorithm is active on PolarisAuth?", ["Ed25519"], ["RSA-2048"], context="prod"),
        _q("test_q009", w1, "time_travel", "What signing algorithm was PolarisAuth using in prod on February 1?", ["RSA-2048"], ["Ed25519"], as_of="2026-02-01T10:00:00", context="prod"),
        _q("test_q010", w1, "context_coexist", "In staging, which signing algorithm does PolarisAuth run?", ["Ed25519"], ["RSA-2048"], context="staging"),
        _q("test_q011", w1, "simple_update", "Which network port is VortexCache currently bound to?", ["6382"], ["6381"]),
        _q("test_q012", w1, "time_travel", "Before March, what port number did VortexCache use?", ["6381"], ["6382"], as_of="2026-02-15T10:00:00"),
        _q("test_q013", w1, "simple_update", "Today, what rate limit applies to AtlasProxy?", ["2000 req/s"], ["400 req/s"]),
        _q("test_q014", w1, "time_travel", "On February 10, what was AtlasProxy rate limit?", ["400 req/s"], ["2000 req/s"], as_of="2026-02-10T10:00:00"),
        _q("test_q015", w1, "context_coexist", "How many replicas does KestrelDB keep in prod?", ["5"], ["2", "1"], context="prod"),
        _q("test_q016", w1, "context_coexist", "How many replicas does KestrelDB keep in staging?", ["1"], ["5", "2"], context="staging"),
        _q("test_q017", w1, "simple_update", "Which runtime mode is configured for VortexCache?", ["cluster-v2"], []),
        _q("test_q018", w1, "reliability_conflict", "Which TLS standard is verified on AtlasProxy?", ["TLS 1.3"], []),
        _q("test_q019", w1, "reliability_conflict", "Did deployment runbook corroborate AtlasProxy TLS 1.3?", ["official_doc", "runbook"], []),
        _q("test_q020", w1, "paraphrased_entities", "Which port is active on the Vortex-Cache service?", ["6382"], ["6381"]),
        _q("test_q021", w1, "paraphrased_entities", "What Python runtime powers the Atlas Proxy service?", ["Python 3.12"], ["Python 3.10", "Python 3.8"]),
        _q("test_q022", w1, "paraphrased_entities", "Which DB engine is currently serving Kestrel DB?", ["PostgreSQL 16"], ["PostgreSQL 13", "PostgreSQL 14"]),
        _q("test_q023", w1, "time_travel", "As of March 1, how many prod replicas did KestrelDB run?", ["2"], ["5"], as_of="2026-03-01T10:00:00", context="prod"),
        _q("test_q024", w1, "unanswerable_disputed", "What backup retention policy does AtlasProxy follow?", [], [], gold_type="unknown"),
        _q("test_q025", w1, "unanswerable_disputed", "What port did KestrelDB use before January 1?", [], [], as_of="2025-12-20T10:00:00", gold_type="unknown"),
        _q("test_q026", w1, "context_coexist", "In dev, which port does PolarisAuth bind?", [], [], context="dev", gold_type="unknown"),
        _q("test_q027", w1, "simple_update", "Is AtlasProxy running Python 3.12 right now?", ["Python 3.12"], ["Python 3.8"]),
        _q("test_q028", w1, "simple_update", "Does KestrelDB currently run PostgreSQL 16?", ["PostgreSQL 16"], ["PostgreSQL 13"]),
        _q("test_q029", w1, "paraphrased_entities", "Which signing algorithm does Polaris Auth enforce in prod?", ["Ed25519"], ["RSA-2048"], context="prod"),
        _q("t1_q030", w1, "unanswerable_disputed", "What compression method does PolarisAuth enable?", [], [], gold_type="unknown"),
        _q("test_q031", w1, "context_coexist", "Between prod and staging, what is KestrelDB prod replica count?", ["5"], ["1"], context="prod"),
        _q("test_q032", w1, "time_travel", "What was AtlasProxy rate limit as of January 20?", ["400 req/s"], ["2000 req/s"], as_of="2026-01-20T10:00:00"),
        _q("test_q033", w1, "time_travel", "In February, what port was configured on VortexCache?", ["6381"], ["6382"], as_of="2026-02-20T10:00:00"),
        _q("test_q034", w1, "simple_update", "Has VortexCache updated its port away from 6381?", ["6382"], []),
        _q("test_q035", w1, "simple_update", "What is the current throughput cap for AtlasProxy?", ["2000 req/s"], ["400 req/s"]),
        _q("test_q036", w1, "unanswerable_disputed", "What encryption scheme is configured on AtlasProxy?", [], [], gold_type="unknown"),
        _q("test_q037", w1, "paraphrased_entities", "What TLS version is enforced by the Atlas-Proxy gateway?", ["TLS 1.3"], []),
        _q("test_q038", w1, "multi_update_chain", "How many times did KestrelDB upgrade before reaching PostgreSQL 16?", ["PostgreSQL 16"], ["PostgreSQL 14"]),
        _q("test_q039", w1, "context_coexist", "Which replica count applies to KestrelDB staging?", ["1"], ["5"], context="staging"),
        _q("test_q040", w1, "unanswerable_disputed", "Who is the owner of PolarisAuth right now?", [], [], gold_type="unknown"),
    ]
    # Normalize t1_q030 id cleanly
    qs[29]["id"] = "test_q030"

    # World T2 (t2_units_constraints): HeliosQueue, NebulaStore, QuasarGateway, BorealWorker (40 qs)
    w2 = "t2_units_constraints"
    cons.append(
        {
            "id": "t2-compat-py",
            "world_id": w2,
            "left": {"subject": "HeliosQueue", "attribute": "supported_python"},
            "op": ">=",
            "right": {"subject": "QuasarGateway", "attribute": "python_version"},
            "comparator": "version",
            "severity": "high",
            "message": "HeliosQueue supported Python must cover QuasarGateway runtime",
        }
    )
    msgs += [
        _msg("t2_m01", w2, tts(1, 5), "official_doc", "HeliosQueue supports up to Python 3.11.", [{"subject": "HeliosQueue", "attribute": "supported_python", "value": "Python 3.11", "context": "global"}], "CREATE"),
        _msg("t2_m02", w2, tts(1, 6), "official_doc", "QuasarGateway is on Python 3.11.", [{"subject": "QuasarGateway", "attribute": "python_version", "value": "Python 3.11", "context": "global"}], "CREATE"),
        _msg("t2_m03", w2, tts(3, 5), "terraform_config", "QuasarGateway upgraded to Python 3.12.", [{"subject": "QuasarGateway", "attribute": "python_version", "value": "Python 3.12", "context": "global"}], "REPLACE"),
        _msg("t2_m04", w2, tts(4, 18), "official_doc", "HeliosQueue upgraded supported Python to Python 3.12.", [{"subject": "HeliosQueue", "attribute": "supported_python", "value": "Python 3.12", "context": "global"}], "REPLACE"),
        _msg("t2_m05", w2, tts(2, 2), "official_doc", "NebulaStore timeout is 45 minutes in prod.", [{"subject": "NebulaStore", "attribute": "timeout", "value": "45 minutes", "context": "prod"}], "CREATE"),
        _msg("t2_m06", w2, tts(2, 22), "runbook", "NebulaStore timeout is 2700 seconds in prod.", [{"subject": "NebulaStore", "attribute": "timeout", "value": "2700 seconds", "context": "prod"}], "MODIFY"),
        _msg("t2_m07", w2, tts(3, 1), "slack_rumor", "Heard NebulaStore timeout is 2 minutes in prod.", [{"subject": "NebulaStore", "attribute": "timeout", "value": "2 minutes", "context": "prod"}], "REJECT"),
        _msg("t2_m08", w2, tts(1, 14), "official_doc", "BorealWorker runs on Ubuntu 22.04 and exposes metrics on port 9400.", [{"subject": "BorealWorker", "attribute": "base_os", "value": "Ubuntu 22.04", "context": "global"}, {"subject": "BorealWorker", "attribute": "metrics_port", "value": "9400", "context": "global"}], "CREATE"),
        _msg("t2_m09", w2, tts(3, 19), "official_doc", "BorealWorker updated metrics port to 9500 and uses Ubuntu 24.04 LTS.", [{"subject": "BorealWorker", "attribute": "metrics_port", "value": "9500", "context": "global"}, {"subject": "BorealWorker", "attribute": "base_os", "value": "Ubuntu 24.04 LTS", "context": "global"}], "REPLACE"),
        _msg("t2_m10", w2, tts(2, 10), "official_doc", "HeliosQueue sdk dependency is py312-client relying on QuasarGateway Python version.", [{"subject": "HeliosQueue", "attribute": "sdk_dependency", "value": "py312-client", "context": "global"}], "CREATE"),
        _msg("t2_m11", w2, tts(2, 15), "official_doc", "NebulaStore uses AES-256 encryption.", [{"subject": "NebulaStore", "attribute": "encryption", "value": "AES-256", "context": "global"}], "CREATE"),
        _msg("t2_m12", w2, tts(3, 28), "runbook", "Official architecture doc confirms NebulaStore enables encryption AES-256.", [{"subject": "NebulaStore", "attribute": "encryption", "value": "AES-256", "context": "global"}], "MODIFY"),
        _msg("t2_m13", w2, tts(2, 18), "official_doc", "QuasarGateway endpoint region is us-east.", [{"subject": "QuasarGateway", "attribute": "region", "value": "us-east", "context": "us-east"}], "CREATE"),
        _msg("t2_m14", w2, tts(2, 19), "official_doc", "QuasarGateway endpoint region is eu-west.", [{"subject": "QuasarGateway", "attribute": "region", "value": "eu-west", "context": "eu-west"}], "COEXIST"),
        _msg("t2_m15", w2, tts(3, 10), "official_doc", "BorealWorker retention policy is 30 days and uses lz4 compression.", [{"subject": "BorealWorker", "attribute": "retention_policy", "value": "30 days", "context": "global"}, {"subject": "BorealWorker", "attribute": "compression", "value": "lz4", "context": "global"}], "CREATE"),
        _msg("t2_m16", w2, tts(4, 10), "official_doc", "BorealWorker updated retention policy to 90 days.", [{"subject": "BorealWorker", "attribute": "retention_policy", "value": "90 days", "context": "global"}], "REPLACE"),
    ]
    qs += [
        _q("test_q041", w2, "dependency_constraint", "Which Python release does QuasarGateway execute now?", ["Python 3.12"], ["Python 3.11"]),
        _q("test_q042", w2, "dependency_constraint", "Which Python versions are currently supported by HeliosQueue?", ["Python 3.12"], ["Python 3.11"]),
        _q("test_q043", w2, "time_travel", "Before March, what Python runtime did QuasarGateway use?", ["Python 3.11"], ["Python 3.12"], as_of="2026-02-20T10:00:00"),
        _q("test_q044", w2, "dependency_constraint", "Was HeliosQueue sdk dependency flagged for review after QuasarGateway upgraded?", ["HeliosQueue", "needs_review"], [], expect_needs_review=True),
        _q("test_q045", w2, "unit_format_variants", "What timeout is configured on NebulaStore in prod?", ["45 minutes"], ["2 minutes"], context="prod"),
        _q("test_q046", w2, "unit_format_variants", "Which reliable sources agree on NebulaStore prod timeout?", ["official_doc", "runbook"], ["slack_rumor"], context="prod"),
        _q("test_q047", w2, "unit_format_variants", "Does NebulaStore prod timeout equal 2700 seconds / 45 minutes?", ["45 minutes"], ["2 minutes"], context="prod"),
        _q("test_q048", w2, "multi_claim", "What base operating system does BorealWorker currently run?", ["Ubuntu 24.04"], ["Ubuntu 22.04"]),
        _q("test_q049", w2, "multi_claim", "Which metrics port is exposed by BorealWorker now?", ["9500"], ["9400"]),
        _q("test_q050", w2, "time_travel", "What metrics port did BorealWorker use back in February?", ["9400"], ["9500"], as_of="2026-02-20T10:00:00"),
        _q("test_q051", w2, "time_travel", "What base OS ran on BorealWorker on March 1?", ["Ubuntu 22.04"], ["Ubuntu 24.04"], as_of="2026-03-01T10:00:00"),
        _q("test_q052", w2, "reliability_conflict", "Which encryption standard does NebulaStore enforce?", ["AES-256"], []),
        _q("test_q053", w2, "context_coexist", "Which endpoint region does QuasarGateway serve in us-east?", ["us-east"], ["eu-west"], context="us-east"),
        _q("test_q054", w2, "context_coexist", "Which endpoint region does QuasarGateway serve in eu-west?", ["eu-west"], ["us-east"], context="eu-west"),
        _q("test_q055", w2, "multi_claim", "How long is BorealWorker current retention policy?", ["90 days"], ["30 days"]),
        _q("test_q056", w2, "multi_claim", "Which compression algorithm is active on BorealWorker?", ["lz4"], []),
        _q("test_q057", w2, "time_travel", "In mid-March, what retention policy applied to BorealWorker?", ["30 days"], ["90 days"], as_of="2026-03-20T10:00:00"),
        _q("test_q058", w2, "paraphrased_entities", "Which encryption protects Nebula Store?", ["AES-256"], []),
        _q("test_q059", w2, "paraphrased_entities", "What is the metrics port of the Boreal Worker node?", ["9500"], ["9400"]),
        _q("test_q060", w2, "unanswerable_disputed", "What port does HeliosQueue listen on?", [], [], gold_type="unknown"),
        _q("test_q061", w2, "unanswerable_disputed", "What database engine powers QuasarGateway?", [], [], gold_type="unknown"),
        _q("test_q062", w2, "unanswerable_disputed", "What TLS version did NebulaStore enforce in January?", [], [], as_of="2026-01-20T10:00:00", gold_type="unknown"),
        _q("test_q063", w2, "time_travel", "As of March 1, what Python version was supported by HeliosQueue?", ["Python 3.11"], ["Python 3.12"], as_of="2026-03-01T10:00:00"),
        _q("test_q064", w2, "dependency_constraint", "Which SDK dependency package does HeliosQueue use?", ["py312-client"], []),
        _q("test_q065", w2, "paraphrased_entities", "Which OS does Boreal-Worker execute on today?", ["Ubuntu 24.04"], ["Ubuntu 22.04"]),
        _q("test_q066", w2, "paraphrased_entities", "What timeout is applied to Nebula-Store in prod?", ["45 minutes"], ["2 minutes"], context="prod"),
        _q("test_q067", w2, "reliability_conflict", "Is NebulaStore AES-256 encryption corroborated by runbook?", ["official_doc", "runbook"], []),
        _q("test_q068", w2, "unit_format_variants", "Does NebulaStore use 2700 seconds (45 minutes) in prod ignoring Slack rumors?", ["45 minutes"], ["2 minutes"], context="prod"),
        _q("test_q069", w2, "simple_update", "Has BorealWorker retention policy increased from 30 days to 90 days?", ["90 days"], ["30 days"]),
        _q("test_q070", w2, "unanswerable_disputed", "Who owns BorealWorker right now?", [], [], gold_type="unknown"),
        _q("test_q071", w2, "context_coexist", "Is QuasarGateway active in us-east?", ["us-east"], ["eu-west"], context="us-east"),
        _q("test_q072", w2, "context_coexist", "Is QuasarGateway active in eu-west?", ["eu-west"], ["us-east"], context="eu-west"),
        _q("test_q073", w2, "simple_update", "What Ubuntu release is BorealWorker using today?", ["Ubuntu 24.04"], ["Ubuntu 22.04"]),
        _q("test_q074", w2, "time_travel", "On April 1, what Python version did HeliosQueue support?", ["Python 3.11"], ["Python 3.12"], as_of="2026-04-01T10:00:00"),
        _q("test_q075", w2, "unanswerable_disputed", "What instance type is configured on NebulaStore?", [], [], gold_type="unknown"),
        _q("test_q076", w2, "paraphrased_entities", "What retention policy does the Boreal Worker use?", ["90 days"], ["30 days"]),
        _q("test_q077", w2, "multi_claim", "Which compression codec does BorealWorker currently use?", ["lz4"], []),
        _q("test_q078", w2, "dependency_constraint", "Did QuasarGateway move off Python 3.11 to Python 3.12?", ["Python 3.12"], ["Python 3.11"]),
        _q("test_q079", w2, "unit_format_variants", "What value is stored for NebulaStore prod timeout?", ["45 minutes"], ["2 minutes"], context="prod"),
        _q("test_q080", w2, "unanswerable_disputed", "What owner maintains HeliosQueue?", [], [], gold_type="unknown"),
    ]

    # World T3 (t3_disputes): OrchidIndex, TitanBroker, SaffronVault, NimbusRouter (40 qs)
    w3 = "t3_disputes"
    msgs += [
        _msg("t3_m01", w3, tts(2, 5, 9), "engineering_email", "Vector Search Squad owns OrchidIndex.", [{"subject": "OrchidIndex", "attribute": "owner", "value": "Vector Search Squad", "context": "global"}], "CREATE"),
        _msg("t3_m02", w3, tts(2, 5, 16), "jira_ticket", "Retrieval Core owns OrchidIndex.", [{"subject": "OrchidIndex", "attribute": "owner", "value": "Retrieval Core", "context": "global"}], "DISPUTED"),
        _msg("t3_m03", w3, tts(2, 12, 8), "slack_lead", "TitanBroker SLA tier is enterprise.", [{"subject": "TitanBroker", "attribute": "sla_tier", "value": "enterprise", "context": "global"}], "CREATE"),
        _msg("t3_m04", w3, tts(2, 12, 18), "meeting_notes", "TitanBroker SLA tier is standard.", [{"subject": "TitanBroker", "attribute": "sla_tier", "value": "standard", "context": "global"}], "DISPUTED"),
        _msg("t3_m05", w3, tts(3, 2, 10), "engineering_email", "NimbusRouter eviction policy is LRU.", [{"subject": "NimbusRouter", "attribute": "eviction_policy", "value": "LRU", "context": "global"}], "CREATE"),
        _msg("t3_m06", w3, tts(3, 2, 14), "jira_ticket", "NimbusRouter eviction policy is LFU.", [{"subject": "NimbusRouter", "attribute": "eviction_policy", "value": "LFU", "context": "global"}], "DISPUTED"),
        _msg("t3_m07", w3, tts(3, 20), "official_doc", "NimbusRouter eviction policy is LFU.", [{"subject": "NimbusRouter", "attribute": "eviction_policy", "value": "LFU", "context": "global"}], "MODIFY"),
        _msg("t3_m08", w3, tts(4, 12), "official_doc", "SaffronVault cache backend is Redis 7.2.", [{"subject": "SaffronVault", "attribute": "cache_backend", "value": "Redis 7.2", "context": "global"}], "CREATE"),
        _msg("t3_m09", w3, tts(1, 14), "slack_message", "Old thread says SaffronVault cache backend is Memcached.", [{"subject": "SaffronVault", "attribute": "cache_backend", "value": "Memcached", "context": "global"}], "REJECT", arrival_order=1),
        _msg("t3_m10", w3, tts(4, 15), "slack_rumor", "Chat claims TitanBroker compression is gzip.", [{"subject": "TitanBroker", "attribute": "compression", "value": "gzip", "context": "global"}], "CREATE"),
        _msg("t3_m11", w3, tts(4, 16), "official_doc", "TitanBroker uses zstd compression.", [{"subject": "TitanBroker", "attribute": "compression", "value": "zstd", "context": "global"}], "REPLACE"),
        _msg("t3_m12", w3, tts(3, 11), "official_doc", "SaffronVault runs Python 3.9 for compatibility testing.", [{"subject": "SaffronVault", "attribute": "python_version", "value": "Python 3.9", "context": "global"}], "CREATE"),
        _msg("t3_m13", w3, tts(3, 12), "official_doc", "OrchidIndex runs Python 3.12.", [{"subject": "OrchidIndex", "attribute": "python_version", "value": "Python 3.12", "context": "global"}], "CREATE"),
        _msg("t3_m14", w3, tts(3, 13), "slack_message", "Hey team, remember to upload expense receipts before Friday!", [], "REJECT"),
        _msg("t3_m15", w3, tts(3, 14), "slack_message", "Anyone joining the coffee run after standup?", [], "REJECT"),
        _msg("t3_m16", w3, tts(4, 1), "official_doc", "TitanBroker uses port 9092 in prod.", [{"subject": "TitanBroker", "attribute": "port", "value": "9092", "context": "prod"}], "CREATE"),
        _msg("t3_m17", w3, tts(4, 2), "official_doc", "TitanBroker uses port 9094 in staging.", [{"subject": "TitanBroker", "attribute": "port", "value": "9094", "context": "staging"}], "COEXIST"),
        _msg("t3_m18", w3, tts(4, 5), "official_doc", "OrchidIndex uses PostgreSQL 15 in archive.", [{"subject": "OrchidIndex", "attribute": "database_engine", "value": "PostgreSQL 15", "context": "archive"}], "CREATE"),
        _msg("t3_m19", w3, tts(4, 6), "vendor_feed", "SaffronVault retention policy is 7 days.", [{"subject": "SaffronVault", "attribute": "retention_policy", "value": "7 days", "context": "global"}], "CREATE"),
        _msg("t3_m20", w3, tts(4, 9), "official_doc", "SaffronVault retention policy is 30 days.", [{"subject": "SaffronVault", "attribute": "retention_policy", "value": "30 days", "context": "global"}], "REPLACE"),
    ]
    qs += [
        _q("test_q081", w3, "equal_reliability_dispute", "Who owns OrchidIndex?", ["Vector Search Squad", "Retrieval Core"], [], gold_type="disputed"),
        _q("test_q082", w3, "equal_reliability_dispute", "Is OrchidIndex ownership settled or disputed?", ["Vector Search Squad", "Retrieval Core"], [], gold_type="disputed"),
        _q("test_q083", w3, "equal_reliability_dispute", "What is TitanBroker SLA tier?", ["enterprise", "standard"], [], gold_type="disputed"),
        _q("test_q084", w3, "equal_reliability_dispute", "Is TitanBroker SLA tier currently disputed?", ["enterprise", "standard"], [], gold_type="disputed"),
        _q("test_q085", w3, "reliability_conflict", "After official documentation arrived, what eviction policy does NimbusRouter use?", ["LFU"], ["LRU"]),
        _q("test_q086", w3, "out_of_order", "What cache backend does SaffronVault run today?", ["Redis 7.2"], ["Memcached"]),
        _q("test_q087", w3, "out_of_order", "Which source backed SaffronVault Redis 7.2?", ["official_doc"], ["slack_message"]),
        _q("test_q088", w3, "reliability_conflict", "Which compression method does TitanBroker use?", ["zstd"], ["gzip"]),
        _q("test_q089", w3, "distractors", "What Python runtime does SaffronVault use despite OrchidIndex running Python 3.12?", ["Python 3.9"], ["Python 3.12"]),
        _q("test_q090", w3, "distractors", "What Python runtime does OrchidIndex use ignoring SaffronVault compatibility tests?", ["Python 3.12"], ["Python 3.9"]),
        _q("test_q091", w3, "context_coexist", "What port is configured on TitanBroker in prod?", ["9092"], ["9094"], context="prod"),
        _q("test_q092", w3, "context_coexist", "What port is configured on TitanBroker in staging?", ["9094"], ["9092"], context="staging"),
        _q("test_q093", w3, "distractors", "What database engine does OrchidIndex run in archive?", ["PostgreSQL 15"], [], context="archive"),
        _q("test_q094", w3, "reliability_conflict", "What retention policy does SaffronVault currently use?", ["30 days"], ["7 days"]),
        _q("test_q095", w3, "unanswerable_disputed", "What was SaffronVault cache backend as of January 10?", [], [], as_of="2026-01-10T10:00:00", gold_type="unknown"),
        _q("test_q096", w3, "unanswerable_disputed", "What TLS version does TitanBroker enforce?", [], [], gold_type="unknown"),
        _q("test_q097", w3, "unanswerable_disputed", "What port does NimbusRouter bind?", [], [], gold_type="unknown"),
        _q("test_q098", w3, "unanswerable_disputed", "What encryption cipher protects OrchidIndex?", [], [], gold_type="unknown"),
        _q("test_q099", w3, "unanswerable_disputed", "Who owns TitanBroker?", [], [], gold_type="unknown"),
        _q("test_q100", w3, "unanswerable_disputed", "Who owns SaffronVault right now?", [], [], gold_type="unknown"),
        _q("test_q101", w3, "paraphrased_entities", "Which cache backend runs on Saffron Vault?", ["Redis 7.2"], ["Memcached"]),
        _q("test_q102", w3, "paraphrased_entities", "Which eviction policy applies to the Nimbus Router service?", ["LFU"], ["LRU"]),
        _q("test_q103", w3, "paraphrased_entities", "What compression does the Titan-Broker service enforce?", ["zstd"], ["gzip"]),
        _q("test_q104", w3, "paraphrased_entities", "Who is listed as owner for Orchid-Index?", ["Vector Search Squad", "Retrieval Core"], [], gold_type="disputed"),
        _q("test_q105", w3, "time_travel", "Before March 15, was NimbusRouter eviction policy disputed?", ["LFU", "LRU"], [], as_of="2026-03-05T10:00:00", gold_type="disputed"),
        _q("test_q106", w3, "distractors", "Does OrchidIndex run in archive with PostgreSQL 15?", ["PostgreSQL 15"], [], context="archive"),
        _q("test_q107", w3, "distractors", "Did Slack expense reminders change TitanBroker port in prod?", ["9092"], ["9094"], context="prod"),
        _q("test_q108", w3, "unanswerable_disputed", "What instance type does OrchidIndex use?", [], [], gold_type="unknown"),
        _q("test_q109", w3, "unanswerable_disputed", "What rate limit applies to SaffronVault?", [], [], gold_type="unknown"),
        _q("test_q110", w3, "unanswerable_disputed", "What backup window applies to NimbusRouter?", [], [], gold_type="unknown"),
        _q("test_q111", w3, "simple_update", "What is TitanBroker active compression codec?", ["zstd"], ["gzip"]),
        _q("test_q112", w3, "simple_update", "What is SaffronVault active retention period?", ["30 days"], ["7 days"]),
        _q("test_q113", w3, "context_coexist", "Does TitanBroker use 9092 in prod?", ["9092"], ["9094"], context="prod"),
        _q("test_q114", w3, "context_coexist", "Does TitanBroker use 9094 in staging?", ["9094"], ["9092"], context="staging"),
        _q("test_q115", w3, "distractors", "Despite Slack coffee chatter, what Python version runs on SaffronVault?", ["Python 3.9"], ["Python 3.12"]),
        _q("test_q116", w3, "distractors", "Ignoring SaffronVault, which Python runtime runs on OrchidIndex?", ["Python 3.12"], ["Python 3.9"]),
        _q("test_q117", w3, "reliability_conflict", "Did vendor_feed or official_doc set SaffronVault 30 days retention?", ["official_doc"], ["vendor_feed"]),
        _q("test_q118", w3, "unanswerable_disputed", "What port does TitanBroker use in dev?", [], [], context="dev", gold_type="unknown"),
        _q("test_q119", w3, "unanswerable_disputed", "What Python version did OrchidIndex run in February?", [], [], as_of="2026-02-20T10:00:00", gold_type="unknown"),
        _q("test_q120", w3, "out_of_order", "Did old Slack claims override SaffronVault Redis 7.2 backend?", ["Redis 7.2"], ["Memcached"]),
    ]

    # World T4 (t4_near_dup): RegionNorth/South, IngressPrime/Spare, NodeOne/Two, ShardAlpha/Beta, FalconSearch/OrionLedger (40 qs)
    w4 = "t4_near_dup"
    msgs += [
        _msg("t4_m01", w4, tts(1, 8), "official_doc", "RegionNorth uses port 4001.", [{"subject": "RegionNorth", "attribute": "port", "value": "4001", "context": "global"}], "CREATE"),
        _msg("t4_m02", w4, tts(1, 9), "official_doc", "RegionSouth uses port 4002.", [{"subject": "RegionSouth", "attribute": "port", "value": "4002", "context": "global"}], "CREATE"),
        _msg("t4_m03", w4, tts(3, 8), "terraform_config", "RegionNorth port updated to 4011.", [{"subject": "RegionNorth", "attribute": "port", "value": "4011", "context": "global"}], "REPLACE"),
        _msg("t4_m04", w4, tts(1, 10), "official_doc", "IngressPrime uses TLS 1.3.", [{"subject": "IngressPrime", "attribute": "tls_version", "value": "TLS 1.3", "context": "global"}], "CREATE"),
        _msg("t4_m05", w4, tts(1, 11), "official_doc", "IngressSpare uses TLS 1.2.", [{"subject": "IngressSpare", "attribute": "tls_version", "value": "TLS 1.2", "context": "global"}], "CREATE"),
        _msg("t4_m06", w4, tts(2, 1), "official_doc", "ShardAlpha runs Python 3.11.", [{"subject": "ShardAlpha", "attribute": "python_version", "value": "Python 3.11", "context": "global"}], "CREATE"),
        _msg("t4_m07", w4, tts(2, 2), "official_doc", "ShardBeta runs Python 3.10.", [{"subject": "ShardBeta", "attribute": "python_version", "value": "Python 3.10", "context": "global"}], "CREATE"),
        _msg("t4_m08", w4, tts(4, 1), "runbook", "ShardAlpha upgraded to Python 3.12.", [{"subject": "ShardAlpha", "attribute": "python_version", "value": "Python 3.12", "context": "global"}], "REPLACE"),
        _msg("t4_m09", w4, tts(2, 5), "official_doc", "NodeOne uses c6i.large instances.", [{"subject": "NodeOne", "attribute": "instance_type", "value": "c6i.large", "context": "global"}], "CREATE"),
        _msg("t4_m10", w4, tts(2, 6), "official_doc", "NodeTwo uses c6i.xlarge instances.", [{"subject": "NodeTwo", "attribute": "instance_type", "value": "c6i.xlarge", "context": "global"}], "CREATE"),
        _msg("t4_m11", w4, tts(2, 10), "official_doc", "FalconSearch uses PostgreSQL 15.", [{"subject": "FalconSearch", "attribute": "database_engine", "value": "PostgreSQL 15", "context": "global"}], "CREATE"),
        _msg("t4_m12", w4, tts(3, 14), "terraform_config", "FalconSearch upgraded to PostgreSQL 16.", [{"subject": "FalconSearch", "attribute": "database_engine", "value": "PostgreSQL 16", "context": "global"}], "REPLACE"),
        _msg("t4_m13", w4, tts(2, 12), "official_doc", "OrionLedger timeout is 20 minutes in prod.", [{"subject": "OrionLedger", "attribute": "timeout", "value": "20 minutes", "context": "prod"}], "CREATE"),
        _msg("t4_m14", w4, tts(3, 20), "runbook", "OrionLedger timeout is 1200 seconds in prod.", [{"subject": "OrionLedger", "attribute": "timeout", "value": "1200 seconds", "context": "prod"}], "MODIFY"),
        _msg("t4_m15", w4, tts(2, 20), "official_doc", "OrionLedger runs on Ubuntu 24.04 and enables encryption AES-256.", [{"subject": "OrionLedger", "attribute": "base_os", "value": "Ubuntu 24.04", "context": "global"}, {"subject": "OrionLedger", "attribute": "encryption", "value": "AES-256", "context": "global"}], "CREATE"),
        _msg("t4_m16", w4, tts(4, 10), "official_doc", "FalconSearch exposes metrics on port 9600 and uses snappy compression.", [{"subject": "FalconSearch", "attribute": "metrics_port", "value": "9600", "context": "global"}, {"subject": "FalconSearch", "attribute": "compression", "value": "snappy", "context": "global"}], "CREATE"),
    ]
    qs += [
        _q("test_q121", w4, "near_duplicate_entities", "What port does RegionNorth use now?", ["4011"], ["4002", "4001"]),
        _q("test_q122", w4, "near_duplicate_entities", "What port does RegionSouth use?", ["4002"], ["4011", "4001"]),
        _q("test_q123", w4, "time_travel", "What port did RegionNorth use in February?", ["4001"], ["4011", "4002"], as_of="2026-02-15T10:00:00"),
        _q("test_q124", w4, "near_duplicate_entities", "Which TLS version does IngressPrime run?", ["TLS 1.3"], ["TLS 1.2"]),
        _q("test_q125", w4, "near_duplicate_entities", "Which TLS version does IngressSpare run?", ["TLS 1.2"], ["TLS 1.3"]),
        _q("test_q126", w4, "near_duplicate_entities", "What Python version does ShardAlpha run now?", ["Python 3.12"], ["Python 3.10", "Python 3.11"]),
        _q("test_q127", w4, "near_duplicate_entities", "What Python version does ShardBeta run?", ["Python 3.10"], ["Python 3.12", "Python 3.11"]),
        _q("test_q128", w4, "time_travel", "As of March 1, what Python version did ShardAlpha run?", ["Python 3.11"], ["Python 3.12", "Python 3.10"], as_of="2026-03-01T10:00:00"),
        _q("test_q129", w4, "near_duplicate_entities", "Which instance type does NodeOne run?", ["c6i.large"], ["c6i.xlarge"]),
        _q("test_q130", w4, "near_duplicate_entities", "Which instance type does NodeTwo run?", ["c6i.xlarge"], ["c6i.large"]),
        _q("test_q131", w4, "simple_update", "What database engine does FalconSearch run right now?", ["PostgreSQL 16"], ["PostgreSQL 15"]),
        _q("test_q132", w4, "time_travel", "In late February, what database engine powered FalconSearch?", ["PostgreSQL 15"], ["PostgreSQL 16"], as_of="2026-02-25T10:00:00"),
        _q("test_q133", w4, "unit_format_variants", "What timeout is set on OrionLedger in prod?", ["20 minutes"], [], context="prod"),
        _q("test_q134", w4, "unit_format_variants", "Which sources corroborate OrionLedger 1200 seconds prod timeout?", ["official_doc", "runbook"], [], context="prod"),
        _q("test_q135", w4, "multi_claim", "What base OS runs on OrionLedger?", ["Ubuntu 24.04"], []),
        _q("test_q136", w4, "multi_claim", "What encryption cipher protects OrionLedger?", ["AES-256"], []),
        _q("test_q137", w4, "multi_claim", "Which metrics port is exposed by FalconSearch?", ["9600"], []),
        _q("test_q138", w4, "multi_claim", "Which compression algorithm is used by FalconSearch?", ["snappy"], []),
        _q("test_q139", w4, "paraphrased_entities", "What port is configured for the Region North node?", ["4011"], ["4002"]),
        _q("test_q140", w4, "paraphrased_entities", "What database powers the Falcon Search engine?", ["PostgreSQL 16"], ["PostgreSQL 15"]),
        _q("test_q141", w4, "paraphrased_entities", "What OS does the Orion Ledger service run on?", ["Ubuntu 24.04"], []),
        _q("test_q142", w4, "paraphrased_entities", "Which TLS standard runs on the Ingress Prime node?", ["TLS 1.3"], ["TLS 1.2"]),
        _q("test_q143", w4, "unanswerable_disputed", "What Python version does RegionNorth use?", [], [], gold_type="unknown"),
        _q("test_q144", w4, "unanswerable_disputed", "What port does ShardAlpha listen on?", [], [], gold_type="unknown"),
        _q("test_q145", w4, "unanswerable_disputed", "Who owns OrionLedger?", [], [], gold_type="unknown"),
        _q("test_q146", w4, "unanswerable_disputed", "What metrics port did FalconSearch expose in February?", [], [], as_of="2026-02-20T10:00:00", gold_type="unknown"),
        _q("test_q147", w4, "near_duplicate_entities", "Does ShardAlpha run Python 3.12 despite ShardBeta running Python 3.10?", ["Python 3.12"], ["Python 3.10"]),
        _q("test_q148", w4, "near_duplicate_entities", "Does NodeOne use c6i.large despite NodeTwo using c6i.xlarge?", ["c6i.large"], ["c6i.xlarge"]),
        _q("test_q149", w4, "near_duplicate_entities", "Does IngressSpare run TLS 1.2 despite IngressPrime running TLS 1.3?", ["TLS 1.2"], ["TLS 1.3"]),
        _q("test_q150", w4, "near_duplicate_entities", "Does RegionSouth still run port 4002 despite RegionNorth moving to 4011?", ["4002"], ["4011"]),
        _q("test_q151", w4, "paraphrased_entities", "What encryption protects Orion-Ledger?", ["AES-256"], []),
        _q("test_q152", w4, "paraphrased_entities", "Which compression does the Falcon-Search service use?", ["snappy"], []),
        _q("test_q153", w4, "time_travel", "What Python version did ShardBeta run as of March 15?", ["Python 3.10"], ["Python 3.12"], as_of="2026-03-15T10:00:00"),
        _q("test_q154", w4, "time_travel", "What base OS did OrionLedger run on March 1?", ["Ubuntu 24.04"], [], as_of="2026-03-01T10:00:00"),
        _q("test_q155", w4, "unanswerable_disputed", "What backup window applies to RegionSouth?", [], [], gold_type="unknown"),
        _q("test_q156", w4, "unanswerable_disputed", "What port does OrionLedger use in staging?", [], [], context="staging", gold_type="unknown"),
        _q("test_q157", w4, "simple_update", "What is the current metrics port of FalconSearch?", ["9600"], []),
        _q("test_q158", w4, "simple_update", "Is RegionNorth currently bound to port 4011?", ["4011"], ["4001"]),
        _q("test_q159", w4, "paraphrased_entities", "What timeout value is set for the Orion-Ledger service in prod?", ["20 minutes"], [], context="prod"),
        _q("test_q160", w4, "unanswerable_disputed", "What owner maintains IngressPrime?", [], [], gold_type="unknown"),
    ]

    # World T5 (t5_stress_500): 520 messages (core services + 505 noise/distractors) + 40 questions
    w5 = "t5_stress_500"
    core_w5 = [
        _msg("t5_m01", w5, "2026-01-04T10:00:00", "official_doc", "TitanBrokerCluster uses port 9101.", [{"subject": "TitanBrokerCluster", "attribute": "port", "value": "9101", "context": "global"}], "CREATE"),
        _msg("t5_m02", w5, "2026-02-18T10:00:00", "terraform_config", "TitanBrokerCluster port updated to 9102.", [{"subject": "TitanBrokerCluster", "attribute": "port", "value": "9102", "context": "global"}], "REPLACE"),
        _msg("t5_m03", w5, "2026-01-07T10:00:00", "official_doc", "AstraAPI runs Python 3.10 in prod.", [{"subject": "AstraAPI", "attribute": "python_version", "value": "Python 3.10", "context": "prod"}], "CREATE"),
        _msg("t5_m04", w5, "2026-03-14T10:00:00", "official_doc", "AstraAPI upgraded to Python 3.12 in prod.", [{"subject": "AstraAPI", "attribute": "python_version", "value": "Python 3.12", "context": "prod"}], "REPLACE"),
        _msg("t5_m05", w5, "2026-03-16T10:00:00", "slack_rumor", "Heard AstraAPI runs Python 3.8 in prod.", [{"subject": "AstraAPI", "attribute": "python_version", "value": "Python 3.8", "context": "prod"}], "REJECT"),
        _msg("t5_m06", w5, "2026-01-09T10:00:00", "official_doc", "AstraAPI runs Python 3.11 in staging.", [{"subject": "AstraAPI", "attribute": "python_version", "value": "Python 3.11", "context": "staging"}], "COEXIST"),
        _msg("t5_m07", w5, "2026-01-11T10:00:00", "official_doc", "NovaStorage uses PostgreSQL 14.", [{"subject": "NovaStorage", "attribute": "database_engine", "value": "PostgreSQL 14", "context": "global"}], "CREATE"),
        _msg("t5_m08", w5, "2026-04-06T10:00:00", "runbook", "NovaStorage migrated to PostgreSQL 16.", [{"subject": "NovaStorage", "attribute": "database_engine", "value": "PostgreSQL 16", "context": "global"}], "REPLACE"),
        _msg("t5_m09", w5, "2026-02-02T10:00:00", "engineering_email", "Mesh Team owns NovaStorage.", [{"subject": "NovaStorage", "attribute": "owner", "value": "Mesh Team", "context": "global"}], "CREATE"),
        _msg("t5_m10", w5, "2026-02-02T15:00:00", "jira_ticket", "Storage Core owns NovaStorage.", [{"subject": "NovaStorage", "attribute": "owner", "value": "Storage Core", "context": "global"}], "DISPUTED"),
        _msg("t5_m11", w5, "2026-02-12T10:00:00", "official_doc", "EdgeRelayNorth uses TLS 1.3.", [{"subject": "EdgeRelayNorth", "attribute": "tls_version", "value": "TLS 1.3", "context": "global"}], "CREATE"),
        _msg("t5_m12", w5, "2026-02-13T10:00:00", "official_doc", "EdgeRelaySouth uses TLS 1.2.", [{"subject": "EdgeRelaySouth", "attribute": "tls_version", "value": "TLS 1.2", "context": "global"}], "CREATE"),
        _msg("t5_m13", w5, "2026-03-03T10:00:00", "official_doc", "NovaStorage timeout is 25 minutes.", [{"subject": "NovaStorage", "attribute": "timeout", "value": "25 minutes", "context": "global"}], "CREATE"),
        _msg("t5_m14", w5, "2026-03-22T10:00:00", "runbook", "NovaStorage timeout is 1500 seconds.", [{"subject": "NovaStorage", "attribute": "timeout", "value": "1500 seconds", "context": "global"}], "MODIFY"),
        _msg("t5_m15", w5, "2026-04-08T10:00:00", "official_doc", "AstraAPI enables encryption AES-256 and uses zstd compression.", [{"subject": "AstraAPI", "attribute": "encryption", "value": "AES-256", "context": "global"}, {"subject": "AstraAPI", "attribute": "compression", "value": "zstd", "context": "global"}], "CREATE"),
    ]
    msgs.extend(core_w5)
    for idx in range(1, 506):
        day = 1 + (idx % 27)
        month = 1 + (idx % 4)
        ts_str = f"2026-{month:02d}-{day:02d}T14:{idx % 60:02d}:00"
        if idx % 5 == 0:
            msgs.append(_msg(f"t5_noise_{idx:03d}", w5, ts_str, "slack_message", f"All-hands reminder #{idx}: please verify wifi password update?", [], "REJECT"))
        else:
            unit = f"RelayUnit{idx:03d}"
            port_v = str(6000 + (idx % 800))
            msgs.append(_msg(f"t5_noise_{idx:03d}", w5, ts_str, "ci_cd_log", f"{unit} uses port {port_v}.", [{"subject": unit, "attribute": "port", "value": port_v, "context": "global"}], "CREATE"))

    qs += [
        _q("test_q161", w5, "stress_scale", "Which port is active on TitanBrokerCluster now?", ["9102"], ["9101"]),
        _q("test_q162", w5, "stress_scale", "In January, what port did TitanBrokerCluster use?", ["9101"], ["9102"], as_of="2026-01-20T10:00:00"),
        _q("test_q163", w5, "stress_scale", "What Python runtime does AstraAPI use in prod?", ["Python 3.12"], ["Python 3.10", "Python 3.8"], context="prod"),
        _q("test_q164", w5, "stress_scale", "What Python runtime did AstraAPI use in prod in February?", ["Python 3.10"], ["Python 3.12", "Python 3.8"], as_of="2026-02-20T10:00:00", context="prod"),
        _q("test_q165", w5, "stress_scale", "What Python runtime does AstraAPI run in staging?", ["Python 3.11"], ["Python 3.12", "Python 3.8"], context="staging"),
        _q("test_q166", w5, "stress_scale", "Which PostgreSQL version does NovaStorage run right now?", ["PostgreSQL 16"], ["PostgreSQL 14"]),
        _q("test_q167", w5, "stress_scale", "In February, what database engine ran on NovaStorage?", ["PostgreSQL 14"], ["PostgreSQL 16"], as_of="2026-02-20T10:00:00"),
        _q("test_q168", w5, "stress_scale", "Is NovaStorage ownership settled or disputed?", ["Mesh Team", "Storage Core"], [], gold_type="disputed"),
        _q("test_q169", w5, "stress_scale", "Which TLS standard does EdgeRelayNorth enforce?", ["TLS 1.3"], ["TLS 1.2"]),
        _q("test_q170", w5, "stress_scale", "Which TLS standard does EdgeRelaySouth enforce?", ["TLS 1.2"], ["TLS 1.3"]),
        _q("test_q171", w5, "stress_scale", "What timeout is configured for NovaStorage?", ["25 minutes"], []),
        _q("test_q172", w5, "stress_scale", "Which sources corroborate NovaStorage 1500 seconds timeout?", ["official_doc", "runbook"], []),
        _q("test_q173", w5, "stress_scale", "Which encryption scheme is enabled on AstraAPI?", ["AES-256"], []),
        _q("test_q174", w5, "stress_scale", "Which compression method does AstraAPI use?", ["zstd"], []),
        _q("test_q175", w5, "stress_scale", "What port does RelayUnit025 use?", ["6025"], []),
        _q("test_q176", w5, "stress_scale", "What port does RelayUnit151 use?", ["6151"], []),
        _q("test_q177", w5, "stress_scale", "What port does RelayUnit377 use?", ["6377"], []),
        _q("test_q178", w5, "stress_scale", "What port does RelayUnit499 use?", ["6499"], []),
        _q("test_q179", w5, "stress_scale", "What port does RelayUnit212 use?", ["6212"], []),
        _q("test_q180", w5, "stress_scale", "What port does RelayUnit404 use?", ["6404"], []),
        _q("test_q181", w5, "stress_scale", "What TLS version does TitanBrokerCluster use?", [], [], gold_type="unknown"),
        _q("test_q182", w5, "stress_scale", "What base OS does NovaStorage run on?", [], [], gold_type="unknown"),
        _q("test_q183", w5, "stress_scale", "Who owns AstraAPI right now?", [], [], gold_type="unknown"),
        _q("test_q184", w5, "stress_scale", "What port does EdgeRelayNorth use?", [], [], gold_type="unknown"),
        _q("test_q185", w5, "stress_scale", "What encryption protects TitanBrokerCluster?", [], [], gold_type="unknown"),
        _q("test_q186", w5, "stress_scale", "What port is active on the Titan Broker Cluster?", ["9102"], ["9101"]),
        _q("test_q187", w5, "stress_scale", "What compression is used on the Astra-API service?", ["zstd"], []),
        _q("test_q188", w5, "stress_scale", "Which team owns the Nova Storage service?", ["Mesh Team", "Storage Core"], [], gold_type="disputed"),
        _q("test_q189", w5, "stress_scale", "What Python runtime runs on AstraAPI in prod despite Slack rumors?", ["Python 3.12"], ["Python 3.8", "Python 3.10"], context="prod"),
        _q("test_q190", w5, "stress_scale", "Does EdgeRelayNorth enforce TLS 1.3 despite EdgeRelaySouth running TLS 1.2?", ["TLS 1.3"], ["TLS 1.2"]),
        _q("test_q191", w5, "stress_scale", "Does EdgeRelaySouth enforce TLS 1.2 despite EdgeRelayNorth running TLS 1.3?", ["TLS 1.2"], ["TLS 1.3"]),
        _q("test_q192", w5, "stress_scale", "What timeout applies to NovaStorage (25 minutes / 1500 seconds)?", ["25 minutes"], []),
        _q("test_q193", w5, "stress_scale", "What port does RelayUnit088 use?", ["6088"], []),
        _q("test_q194", w5, "stress_scale", "What port does RelayUnit266 use?", ["6266"], []),
        _q("test_q195", w5, "stress_scale", "What port does RelayUnit444 use?", ["6444"], []),
        _q("test_q196", w5, "stress_scale", "What port does RelayUnit007 use?", ["6007"], []),
        _q("test_q197", w5, "stress_scale", "What encryption cipher did AstraAPI use before April 1?", [], [], as_of="2026-03-15T10:00:00", gold_type="unknown"),
        _q("test_q198", w5, "stress_scale", "Did RelayUnit distractor telemetry change NovaStorage database engine?", ["PostgreSQL 16"], ["PostgreSQL 14"]),
        _q("test_q199", w5, "stress_scale", "Which encryption standard does AstraAPI enforce?", ["AES-256"], []),
        _q("test_q200", w5, "stress_scale", "Has TitanBrokerCluster updated from port 9101 to 9102?", ["9102"], ["9101"]),
    ]

    return msgs, qs, cons


def _assert_clean_splits(
    dev_msgs: list[dict],
    dev_qs: list[dict],
    test_msgs: list[dict],
    test_qs: list[dict],
) -> None:
    # 1. Zero duplicate questions within or across splits
    seen_q: set[str] = set()
    for q in dev_qs + test_qs:
        norm_q = re.sub(r"\s+", " ", q["question"].strip().lower())
        assert norm_q not in seen_q, f"Duplicate question detected: {q['id']} -> {q['question']}"
        seen_q.add(norm_q)

    # 2. Zero overlapping entity subjects across dev and test
    dev_subjects = {c["subject"] for m in dev_msgs for c in m.get("gold_claims", [])}
    test_subjects = {c["subject"] for m in test_msgs for c in m.get("gold_claims", [])}
    overlap = dev_subjects & test_subjects
    assert not overlap, f"Dev/Test entity overlap forbidden: {sorted(overlap)}"


def generate(out_dir: Path = OUT_DIR) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)

    # Build dev (~200 questions): v2 dev (70) + burned v2 test (70) + d3_ext (35) + d4_stress_500 (25) = 200
    m_v2d, q_v2d, c_v2d = _load_v2_world("dev", "d1_v2_dev", "d1")
    m_v2t, q_v2t, c_v2t = _load_v2_world("test", "d2_v2_burned_test", "d2")
    m_ext, q_ext, c_ext = _build_dev_extension_and_stress()
    dev_msgs = m_v2d + m_v2t + m_ext
    dev_qs = q_v2d + q_v2t + q_ext
    dev_cons = c_v2d + c_v2t + c_ext

    # Build locked test (200 questions): completely fresh entities & worlds
    test_msgs, test_qs, test_cons = _build_locked_test_worlds()

    _assert_clean_splits(dev_msgs, dev_qs, test_msgs, test_qs)

    for split_name, msgs, qs, cons in (
        ("dev", dev_msgs, dev_qs, dev_cons),
        ("test", test_msgs, test_qs, test_cons),
    ):
        sdir = out_dir / split_name
        sdir.mkdir(parents=True, exist_ok=True)
        (sdir / "messages.json").write_text(json.dumps(msgs, indent=2), encoding="utf-8")
        (sdir / "questions.json").write_text(json.dumps(qs, indent=2), encoding="utf-8")
        (sdir / "constraints.json").write_text(json.dumps(cons, indent=2), encoding="utf-8")

    manifest: dict[str, str] = {}
    for fname in ("messages.json", "questions.json", "constraints.json"):
        rel = f"test/{fname}"
        manifest[rel] = hashlib.sha256((out_dir / rel).read_bytes()).hexdigest()
    (out_dir / "test_manifest.sha256").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    summary = {
        "dev_messages": len(dev_msgs),
        "dev_questions": len(dev_qs),
        "test_messages": len(test_msgs),
        "test_questions": len(test_qs),
        "total_questions": len(dev_qs) + len(test_qs),
    }
    print("Generated benchmark_v3:", summary)
    return summary


if __name__ == "__main__":
    generate()
