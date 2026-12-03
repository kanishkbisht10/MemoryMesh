"""Phase 1: Deterministic generator for benchmark_v2 (dev + locked test, 14 categories)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

OUT_DIR = Path(__file__).resolve().parent.parent / "eval" / "datasets" / "benchmark_v2"


def _msg(
    mid: str,
    ts: str,
    source: str,
    text: str,
    gold_claims: list[dict[str, str]],
    gold_decision: str,
    arrival_order: int = 0,
) -> dict[str, Any]:
    d: dict[str, Any] = {
        "id": mid,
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


def _build_split(split_tag: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Build an independent 84-message, 70-question split with distinct entity names per split."""
    if split_tag == "dev":
        e1, e2, e3, e4 = "EdgeProxy", "TokenIssuer", "CatalogDB", "OrderQueue"
        nd_a, nd_b = "ServerEast", "ServerWest"
        nd_c, nd_d = "AuthAlpha", "AuthBeta"
        team_a, team_b, team_c = "Core Routing", "Platform Security", "Checkout Squad"
        day_shift = 0
    else:
        e1, e2, e3, e4 = "StreamBroker", "VaultSigner", "LedgerDB", "EventBus"
        nd_a, nd_b = "CacheNorth", "CacheSouth"
        nd_c, nd_d = "GatewayPrime", "GatewaySpare"
        team_a, team_b, team_c = "Data Mesh", "Identity Ops", "Payments Core"
        day_shift = 1  # Subtle day offset so splits are completely disjoint

    def ts(m: int, d: int, h: int = 10) -> str:
        dd = min(28, d + day_shift)
        return f"2026-{m:02d}-{dd:02d}T{h:02d}:00:00"

    msgs: list[dict[str, Any]] = []
    qs: list[dict[str, Any]] = []
    cons: list[dict[str, Any]] = [
        {
            "id": f"{split_tag}-compat-runtime",
            "left": {"subject": e2, "attribute": "supported_python"},
            "op": ">=",
            "right": {"subject": e1, "attribute": "python_version"},
            "comparator": "version",
            "severity": "high",
            "message": f"{e2} must support the Python version {e1} runs",
        }
    ]

    # 1. Simple update (6 msgs, 5 qs)
    msgs += [
        _msg(f"{split_tag}_m01", ts(1, 5), "official_doc", f"{e1} uses Python 3.10.", [{"subject": e1, "attribute": "python_version", "value": "Python 3.10", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m02", ts(2, 10), "terraform_config", f"{e1} upgraded to Python 3.11.", [{"subject": e1, "attribute": "python_version", "value": "Python 3.11", "context": "global"}], "REPLACE"),
        _msg(f"{split_tag}_m03", ts(1, 6), "official_doc", f"{e4} uses port 5672.", [{"subject": e4, "attribute": "port", "value": "5672", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m04", ts(3, 8), "runbook", f"{e4} port updated to 5671.", [{"subject": e4, "attribute": "port", "value": "5671", "context": "global"}], "REPLACE"),
        _msg(f"{split_tag}_m05", ts(1, 9), "official_doc", f"{e3} backup window is 02:00 UTC.", [{"subject": e3, "attribute": "backup_window", "value": "02:00 UTC", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m06", ts(3, 14), "official_doc", f"{e3} backup window changed to 04:00 UTC.", [{"subject": e3, "attribute": "backup_window", "value": "04:00 UTC", "context": "global"}], "REPLACE"),
    ]
    qs += [
        _q(f"{split_tag}_q01", "simple_update", f"What port does {e4} use now?", ["5671"], ["5672"]),
        _q(f"{split_tag}_q02", "simple_update", f"What is {e3} backup window now?", ["04:00 UTC"], ["02:00 UTC"]),
        _q(f"{split_tag}_q03", "simple_update", f"What Python version was {e1} using in February after the first upgrade?", ["3.11"], ["3.10", "3.12"], as_of=ts(2, 15)),
        _q(f"{split_tag}_q04", "simple_update", f"What port did {e4} use in January?", ["5672"], ["5671"], as_of=ts(1, 20)),
        _q(f"{split_tag}_q05", "simple_update", f"What was {e3} backup window in February?", ["02:00 UTC"], ["04:00 UTC"], as_of=ts(2, 10)),
    ]

    # 2. Multi-update chains (3+ changes) (7 msgs, 5 qs)
    msgs += [
        _msg(f"{split_tag}_m07", ts(1, 8), "official_doc", f"{e3} database engine is PostgreSQL 13.", [{"subject": e3, "attribute": "database_engine", "value": "PostgreSQL 13", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m08", ts(2, 5), "ci_cd_log", f"{e3} database engine upgraded to PostgreSQL 14.", [{"subject": e3, "attribute": "database_engine", "value": "PostgreSQL 14", "context": "global"}], "REPLACE"),
        _msg(f"{split_tag}_m09", ts(3, 12), "incident_postmortem", f"{e3} database engine migrated to PostgreSQL 15.", [{"subject": e3, "attribute": "database_engine", "value": "PostgreSQL 15", "context": "global"}], "REPLACE"),
        _msg(f"{split_tag}_m10", ts(4, 18), "official_doc", f"{e3} database engine upgraded to PostgreSQL 16.", [{"subject": e3, "attribute": "database_engine", "value": "PostgreSQL 16", "context": "global"}], "REPLACE"),
        _msg(f"{split_tag}_m11", ts(1, 12), "official_doc", f"{e1} max workers is 8.", [{"subject": e1, "attribute": "max_workers", "value": "8", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m12", ts(2, 20), "terraform_config", f"{e1} max workers increased to 16.", [{"subject": e1, "attribute": "max_workers", "value": "16", "context": "global"}], "REPLACE"),
        _msg(f"{split_tag}_m13", ts(4, 22), "terraform_config", f"{e1} max workers scaled to 32.", [{"subject": e1, "attribute": "max_workers", "value": "32", "context": "global"}], "REPLACE"),
    ]
    qs += [
        _q(f"{split_tag}_q06", "multi_update_chain", f"What database engine does {e3} run now?", ["PostgreSQL 16"], ["PostgreSQL 13", "PostgreSQL 14", "PostgreSQL 15"]),
        _q(f"{split_tag}_q07", "multi_update_chain", f"What database engine did {e3} run in mid-February?", ["PostgreSQL 14"], ["PostgreSQL 13", "PostgreSQL 15", "PostgreSQL 16"], as_of=ts(2, 15)),
        _q(f"{split_tag}_q08", "multi_update_chain", f"What database engine did {e3} run in late March?", ["PostgreSQL 15"], ["PostgreSQL 14", "PostgreSQL 16"], as_of=ts(3, 25)),
        _q(f"{split_tag}_q09", "multi_update_chain", f"How many max workers does {e1} use now?", ["32"], ["8", "16"]),
        _q(f"{split_tag}_q10", "multi_update_chain", f"How many max workers did {e1} have on March 1?", ["16"], ["8", "32"], as_of=ts(3, 1)),
    ]

    # 3. Paraphrased entities (6 msgs, 5 qs)
    msgs += [
        _msg(f"{split_tag}_m14", ts(1, 14), "official_doc", f"{e2} uses RSA-2048 signing.", [{"subject": e2, "attribute": "signing_algorithm", "value": "RSA-2048", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m15", ts(3, 20), "terraform_config", f"the {e2.lower()} svc switched signing algo to Ed25519.", [{"subject": e2, "attribute": "signing_algorithm", "value": "Ed25519", "context": "global"}], "REPLACE"),
        _msg(f"{split_tag}_m16", ts(1, 16), "runbook", f"{team_a} owns {e1}.", [{"subject": e1, "attribute": "owner", "value": team_a, "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m17", ts(4, 3), "official_doc", f"Service owner for the {e1.lower()} proxy is {team_c}.", [{"subject": e1, "attribute": "owner", "value": team_c, "context": "global"}], "REPLACE"),
        _msg(f"{split_tag}_m18", ts(2, 2), "official_doc", f"the {e4.lower()} broker retention is 7 days.", [{"subject": e4, "attribute": "retention_policy", "value": "7 days", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m19", ts(4, 10), "runbook", f"{e4} retention updated to 14 days.", [{"subject": e4, "attribute": "retention_policy", "value": "14 days", "context": "global"}], "REPLACE"),
    ]
    qs += [
        _q(f"{split_tag}_q11", "paraphrased_entities", f"What signing algorithm does {e2} use now?", ["Ed25519"], ["RSA-2048"]),
        _q(f"{split_tag}_q12", "paraphrased_entities", f"What signing algorithm did the {e2.lower()} service use in February?", ["RSA-2048"], ["Ed25519"], as_of=ts(2, 1)),
        _q(f"{split_tag}_q13", "paraphrased_entities", f"Who owns {e1} now?", [team_c], [team_a]),
        _q(f"{split_tag}_q14", "paraphrased_entities", f"Who owned {e1} in February?", [team_a], [team_c], as_of=ts(2, 10)),
        _q(f"{split_tag}_q15", "paraphrased_entities", f"What is {e4} retention policy now?", ["14 days"], ["7 days"]),
    ]

    # 4. Near-duplicate entities (ServerEast vs ServerWest, AuthAlpha vs AuthBeta) (6 msgs, 5 qs)
    msgs += [
        _msg(f"{split_tag}_m20", ts(2, 3), "official_doc", f"{nd_a} runs Python 3.11.", [{"subject": nd_a, "attribute": "python_version", "value": "Python 3.11", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m21", ts(2, 4), "official_doc", f"{nd_b} runs Python 3.12.", [{"subject": nd_b, "attribute": "python_version", "value": "Python 3.12", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m22", ts(2, 6), "official_doc", f"{nd_c} rate limit is 1000 req/s.", [{"subject": nd_c, "attribute": "rate_limit", "value": "1000 req/s", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m23", ts(2, 7), "official_doc", f"{nd_d} rate limit is 2500 req/s.", [{"subject": nd_d, "attribute": "rate_limit", "value": "2500 req/s", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m24", ts(4, 1), "terraform_config", f"{nd_a} upgraded to Python 3.13.", [{"subject": nd_a, "attribute": "python_version", "value": "Python 3.13", "context": "global"}], "REPLACE"),
        _msg(f"{split_tag}_m25", ts(4, 2), "terraform_config", f"{nd_c} rate limit updated to 1500 req/s.", [{"subject": nd_c, "attribute": "rate_limit", "value": "1500 req/s", "context": "global"}], "REPLACE"),
    ]
    qs += [
        _q(f"{split_tag}_q16", "near_duplicate_entities", f"What Python version does {nd_a} run now?", ["3.13"], ["3.11", "3.12"]),
        _q(f"{split_tag}_q17", "near_duplicate_entities", f"What Python version does {nd_b} run now?", ["3.12"], ["3.11", "3.13"]),
        _q(f"{split_tag}_q18", "near_duplicate_entities", f"What is {nd_c} rate limit now?", ["1500 req/s"], ["1000 req/s", "2500 req/s"]),
        _q(f"{split_tag}_q19", "near_duplicate_entities", f"What is {nd_d} rate limit now?", ["2500 req/s"], ["1000 req/s", "1500 req/s"]),
        _q(f"{split_tag}_q20", "near_duplicate_entities", f"What Python version did {nd_a} run in March?", ["3.11"], ["3.12", "3.13"], as_of=ts(3, 1)),
    ]

    # 5. Context coexistence (prod vs staging, us-east vs eu-west) (6 msgs, 5 qs)
    msgs += [
        _msg(f"{split_tag}_m26", ts(2, 11), "official_doc", f"{e3} replica count is 6 in prod.", [{"subject": e3, "attribute": "replica_count", "value": "6", "context": "prod"}], "CREATE"),
        _msg(f"{split_tag}_m27", ts(2, 12), "terraform_config", f"{e3} replica count is 2 in staging.", [{"subject": e3, "attribute": "replica_count", "value": "2", "context": "staging"}], "COEXIST"),
        _msg(f"{split_tag}_m28", ts(2, 13), "official_doc", f"{e1} TLS version is TLS 1.3 in prod.", [{"subject": e1, "attribute": "tls_version", "value": "TLS 1.3", "context": "prod"}], "CREATE"),
        _msg(f"{split_tag}_m29", ts(2, 14), "ci_cd_log", f"{e1} TLS version is TLS 1.2 in staging.", [{"subject": e1, "attribute": "tls_version", "value": "TLS 1.2", "context": "staging"}], "COEXIST"),
        _msg(f"{split_tag}_m30", ts(2, 16), "official_doc", f"{e2} endpoint region is us-east.", [{"subject": e2, "attribute": "region", "value": "us-east", "context": "us-east"}], "CREATE"),
        _msg(f"{split_tag}_m31", ts(2, 17), "official_doc", f"{e2} endpoint region is eu-west.", [{"subject": e2, "attribute": "region", "value": "eu-west", "context": "eu-west"}], "COEXIST"),
    ]
    qs += [
        _q(f"{split_tag}_q21", "context_coexist", f"How many replicas does {e3} have in prod?", ["6"], ["2"], context="prod"),
        _q(f"{split_tag}_q22", "context_coexist", f"How many replicas does {e3} have in staging?", ["2"], ["6"], context="staging"),
        _q(f"{split_tag}_q23", "context_coexist", f"What TLS version does {e1} enforce in prod?", ["TLS 1.3"], ["TLS 1.2"], context="prod"),
        _q(f"{split_tag}_q24", "context_coexist", f"What TLS version does {e1} use in staging?", ["TLS 1.2"], ["TLS 1.3"], context="staging"),
        _q(f"{split_tag}_q25", "context_coexist", f"Which endpoint region does {e2} serve in eu-west?", ["eu-west"], ["us-east"], context="eu-west"),
    ]

    # 6. Conflicting sources with different reliability (6 msgs, 5 qs)
    msgs += [
        _msg(f"{split_tag}_m32", ts(3, 1), "official_doc", f"{e2} token TTL is 15 minutes in prod.", [{"subject": e2, "attribute": "token_ttl", "value": "15 minutes", "context": "prod"}], "CREATE"),
        _msg(f"{split_tag}_m33", ts(3, 2), "slack_rumor", f"Heard {e2} token TTL is 60 minutes in prod.", [{"subject": e2, "attribute": "token_ttl", "value": "60 minutes", "context": "prod"}], "REJECT"),
        _msg(f"{split_tag}_m34", ts(3, 4), "terraform_config", f"{e4} shard count is 12 in prod.", [{"subject": e4, "attribute": "shard_count", "value": "12", "context": "prod"}], "CREATE"),
        _msg(f"{split_tag}_m35", ts(3, 5), "slack_message", f"Someone mentioned {e4} shard count is 4 in prod.", [{"subject": e4, "attribute": "shard_count", "value": "4", "context": "prod"}], "REJECT"),
        _msg(f"{split_tag}_m36", ts(4, 12), "slack_message", f"Rumor says {e3} still uses PostgreSQL 12.", [{"subject": e3, "attribute": "database_engine", "value": "PostgreSQL 12", "context": "global"}], "REJECT"),
        _msg(f"{split_tag}_m37", ts(4, 14), "slack_rumor", f"Chat claims {nd_b} runs Python 3.8.", [{"subject": nd_b, "attribute": "python_version", "value": "Python 3.8", "context": "global"}], "REJECT"),
    ]
    qs += [
        _q(f"{split_tag}_q26", "reliability_conflict", f"What is {e2} token TTL in prod?", ["15 minutes"], ["60 minutes"], context="prod"),
        _q(f"{split_tag}_q27", "reliability_conflict", f"What is {e4} shard count in prod?", ["12"], ["4"], context="prod"),
        _q(f"{split_tag}_q28", "reliability_conflict", f"Is {e3} running PostgreSQL 12 or PostgreSQL 16?", ["PostgreSQL 16"], ["PostgreSQL 12"]),
        _q(f"{split_tag}_q29", "reliability_conflict", f"What Python version does {nd_b} run despite Slack rumors?", ["3.12"], ["3.8"]),
        _q(f"{split_tag}_q30", "reliability_conflict", f"What TLS version does {e1} use in prod?", ["TLS 1.3"], ["TLS 1.2"], context="prod"),
    ]

    # 7. Equal-reliability disputes (6 msgs, 5 qs)
    msgs += [
        _msg(f"{split_tag}_m38", ts(4, 5, 10), "engineering_email", f"{team_a} owns {e2}.", [{"subject": e2, "attribute": "owner", "value": team_a, "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m39", ts(4, 5, 16), "jira_ticket", f"{team_b} owns {e2}.", [{"subject": e2, "attribute": "owner", "value": team_b, "context": "global"}], "DISPUTED"),
        _msg(f"{split_tag}_m40", ts(4, 6, 9), "engineering_email", f"{e4} SLA tier is gold.", [{"subject": e4, "attribute": "sla_tier", "value": "gold", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m41", ts(4, 6, 15), "jira_ticket", f"{e4} SLA tier is platinum.", [{"subject": e4, "attribute": "sla_tier", "value": "platinum", "context": "global"}], "DISPUTED"),
        _msg(f"{split_tag}_m42", ts(4, 7, 10), "slack_lead", f"{nd_d} failover mode is active-passive.", [{"subject": nd_d, "attribute": "failover_mode", "value": "active-passive", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m43", ts(4, 7, 14), "meeting_notes", f"{nd_d} failover mode is active-active.", [{"subject": nd_d, "attribute": "failover_mode", "value": "active-active", "context": "global"}], "DISPUTED"),
    ]
    qs += [
        _q(f"{split_tag}_q31", "equal_reliability_dispute", f"Who owns {e2}?", [team_a, team_b], gold_type="disputed"),
        _q(f"{split_tag}_q32", "equal_reliability_dispute", f"What is {e4} SLA tier?", ["gold", "platinum"], gold_type="disputed"),
        _q(f"{split_tag}_q33", "equal_reliability_dispute", f"What is {nd_d} failover mode?", ["active-passive", "active-active"], gold_type="disputed"),
        _q(f"{split_tag}_q34", "equal_reliability_dispute", f"Is {e2} ownership settled or disputed?", [team_a, team_b], gold_type="disputed"),
        _q(f"{split_tag}_q35", "equal_reliability_dispute", f"Is {e4} SLA tier currently disputed?", ["gold", "platinum"], gold_type="disputed"),
    ]

    # 8. Out-of-order timestamps (5 msgs, 5 qs)
    msgs += [
        _msg(f"{split_tag}_m44", ts(5, 1), "official_doc", f"{e1} cache backend is Redis 7.2.", [{"subject": e1, "attribute": "cache_backend", "value": "Redis 7.2", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m45", ts(1, 18), "slack_message", f"Old export says {e1} cache backend is Memcached.", [{"subject": e1, "attribute": "cache_backend", "value": "Memcached", "context": "global"}], "REJECT", arrival_order=1),
        _msg(f"{split_tag}_m46", ts(1, 19), "official_doc", f"Historical doc notes {e1} cache backend was Redis 6.2 in January.", [{"subject": e1, "attribute": "cache_backend", "value": "Redis 6.2", "context": "global"}], "REJECT", arrival_order=1),
        _msg(f"{split_tag}_m47", ts(2, 8), "slack_message", f"Late Slack log claims {e3} backup window was 01:00 UTC.", [{"subject": e3, "attribute": "backup_window", "value": "01:00 UTC", "context": "global"}], "REJECT", arrival_order=1),
        _msg(f"{split_tag}_m48", ts(2, 9), "slack_rumor", f"Delayed export says {e4} port was 5670.", [{"subject": e4, "attribute": "port", "value": "5670", "context": "global"}], "REJECT", arrival_order=1),
    ]
    qs += [
        _q(f"{split_tag}_q36", "out_of_order", f"What cache backend does {e1} use now?", ["Redis 7.2"], ["Memcached", "Redis 6.2"]),
        _q(f"{split_tag}_q37", "out_of_order", f"Does {e1} use Memcached?", ["Redis 7.2"], ["Memcached"]),
        _q(f"{split_tag}_q38", "out_of_order", f"What is {e3} backup window after ignoring late Slack exports?", ["04:00 UTC"], ["01:00 UTC"]),
        _q(f"{split_tag}_q39", "out_of_order", f"What port does {e4} use after late exports?", ["5671"], ["5670"]),
        _q(f"{split_tag}_q40", "out_of_order", f"What Python version does {e1} use after ignoring stale threads?", ["3.12"], ["3.10"]),
    ]

    # 9. Multi-claim messages (2+ facts in one sentence) (5 msgs, 5 qs)
    msgs += [
        _msg(
            f"{split_tag}_m49",
            ts(3, 18),
            "official_doc",
            f"{nd_b} runs on Ubuntu 24.04 and exposes metrics on port 9100.",
            [
                {"subject": nd_b, "attribute": "base_os", "value": "Ubuntu 24.04", "context": "global"},
                {"subject": nd_b, "attribute": "metrics_port", "value": "9100", "context": "global"},
            ],
            "CREATE",
        ),
        _msg(
            f"{split_tag}_m50",
            ts(3, 21),
            "terraform_config",
            f"{nd_c} uses m6i.large instances with timeout 30s in prod.",
            [
                {"subject": nd_c, "attribute": "instance_type", "value": "m6i.large", "context": "prod"},
                {"subject": nd_c, "attribute": "timeout", "value": "30s", "context": "prod"},
            ],
            "CREATE",
        ),
        _msg(
            f"{split_tag}_m51",
            ts(4, 24),
            "official_doc",
            f"{nd_b} updated metrics port to 9200 and uses Ubuntu 24.04 LTS.",
            [
                {"subject": nd_b, "attribute": "metrics_port", "value": "9200", "context": "global"},
                {"subject": nd_b, "attribute": "base_os", "value": "Ubuntu 24.04 LTS", "context": "global"},
            ],
            "REPLACE",
        ),
        _msg(
            f"{split_tag}_m52",
            ts(4, 25),
            "official_doc",
            f"{e3} uses Zstandard compression and enables encryption AES-256.",
            [
                {"subject": e3, "attribute": "compression", "value": "Zstandard", "context": "global"},
                {"subject": e3, "attribute": "encryption", "value": "AES-256", "context": "global"},
            ],
            "CREATE",
        ),
        _msg(
            f"{split_tag}_m53",
            ts(4, 26),
            "terraform_config",
            f"{nd_c} uses c6i.xlarge instances with timeout 45s in prod.",
            [
                {"subject": nd_c, "attribute": "instance_type", "value": "c6i.xlarge", "context": "prod"},
                {"subject": nd_c, "attribute": "timeout", "value": "45s", "context": "prod"},
            ],
            "REPLACE",
        ),
    ]
    qs += [
        _q(f"{split_tag}_q41", "multi_claim", f"What metrics port does {nd_b} use now?", ["9200"], ["9100"]),
        _q(f"{split_tag}_q42", "multi_claim", f"What instance type does {nd_c} use in prod?", ["c6i.xlarge"], ["m6i.large"], context="prod"),
        _q(f"{split_tag}_q43", "multi_claim", f"What timeout does {nd_c} use in prod?", ["45s"], ["30s"], context="prod"),
        _q(f"{split_tag}_q44", "multi_claim", f"What compression codec does {e3} use?", ["Zstandard"], []),
        _q(f"{split_tag}_q45", "multi_claim", f"What encryption standard does {e3} enable?", ["AES-256"], []),
    ]

    # 10. Unit and format variants (6 msgs, 5 qs)
    msgs += [
        _msg(f"{split_tag}_m54", ts(3, 19), "runbook", f"{e2} token TTL is 900 seconds in prod.", [{"subject": e2, "attribute": "token_ttl", "value": "900 seconds", "context": "prod"}], "MODIFY"),
        _msg(f"{split_tag}_m55", ts(3, 22), "official_doc", f"{e3} snapshot retention is 30 days.", [{"subject": e3, "attribute": "snapshot_retention", "value": "30 days", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m56", ts(3, 24), "engineering_email", f"{e3} snapshot retention is 1 month.", [{"subject": e3, "attribute": "snapshot_retention", "value": "1 month", "context": "global"}], "MODIFY"),
        _msg(f"{split_tag}_m57", ts(4, 15), "official_doc", f"{e1} upgraded to Python 3.12.", [{"subject": e1, "attribute": "python_version", "value": "Python 3.12", "context": "global"}], "REPLACE"),
        _msg(f"{split_tag}_m58", ts(4, 16), "ci_cd_log", f"{e1} runs Python v3.12.0.", [{"subject": e1, "attribute": "python_version", "value": "Python v3.12.0", "context": "global"}], "MODIFY"),
        _msg(f"{split_tag}_m59", ts(4, 27), "runbook", f"{e4} healthcheck interval is 1 minute.", [{"subject": e4, "attribute": "healthcheck_interval", "value": "1 minute", "context": "global"}], "CREATE"),
    ]
    qs += [
        _q(f"{split_tag}_q46", "unit_format_variants", f"Is {e2} token TTL in prod 15 minutes (900 seconds)?", ["15 minutes"], ["60 minutes"], context="prod"),
        _q(f"{split_tag}_q47", "unit_format_variants", f"What is {e3} snapshot retention?", ["30 days"], []),
        _q(f"{split_tag}_q48", "unit_format_variants", f"What Python version does {e1} run now?", ["3.12"], ["3.10", "3.11"]),
        _q(f"{split_tag}_q49", "unit_format_variants", f"What is {e4} healthcheck interval?", ["1 minute"], []),
        _q(f"{split_tag}_q50", "unit_format_variants", f"What was {e3} snapshot retention in late March?", ["30 days"], [], as_of=ts(3, 26)),
    ]

    # 11. Time-travel questions (5 msgs, 5 qs)
    msgs += [
        _msg(f"{split_tag}_m60", ts(1, 22), "official_doc", f"{e2} rate quota is 200 req/min.", [{"subject": e2, "attribute": "rate_quota", "value": "200 req/min", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m61", ts(3, 10), "terraform_config", f"{e2} rate quota increased to 500 req/min.", [{"subject": e2, "attribute": "rate_quota", "value": "500 req/min", "context": "global"}], "REPLACE"),
        _msg(f"{split_tag}_m62", ts(5, 5), "official_doc", f"{e2} rate quota raised to 1200 req/min.", [{"subject": e2, "attribute": "rate_quota", "value": "1200 req/min", "context": "global"}], "REPLACE"),
        _msg(f"{split_tag}_m63", ts(1, 25), "official_doc", f"{nd_d} memory limit is 4 GB.", [{"subject": nd_d, "attribute": "memory_limit", "value": "4 GB", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m64", ts(4, 19), "terraform_config", f"{nd_d} memory limit upgraded to 16 GB.", [{"subject": nd_d, "attribute": "memory_limit", "value": "16 GB", "context": "global"}], "REPLACE"),
    ]
    qs += [
        _q(f"{split_tag}_q51", "time_travel", f"What was {e2} rate quota in February?", ["200 req/min"], ["500 req/min", "1200 req/min"], as_of=ts(2, 1)),
        _q(f"{split_tag}_q52", "time_travel", f"What was {e2} rate quota in April?", ["500 req/min"], ["200 req/min", "1200 req/min"], as_of=ts(4, 1)),
        _q(f"{split_tag}_q53", "time_travel", f"What is {e2} rate quota now?", ["1200 req/min"], ["200 req/min", "500 req/min"]),
        _q(f"{split_tag}_q54", "time_travel", f"What was {nd_d} memory limit in March?", ["4 GB"], ["16 GB"], as_of=ts(3, 15)),
        _q(f"{split_tag}_q55", "time_travel", f"What is {nd_d} memory limit now?", ["16 GB"], ["4 GB"]),
    ]

    # 12. Dependency and constraint questions (6 msgs, 5 qs)
    msgs += [
        _msg(f"{split_tag}_m65", ts(1, 24), "official_doc", f"{e2} supports up to Python 3.11.", [{"subject": e2, "attribute": "supported_python", "value": "Python 3.11", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m66", ts(2, 22), "runbook", f"{e4} consumer driver is pg14-driver relying on {e3} database engine.", [{"subject": e4, "attribute": "consumer_driver", "value": "pg14-driver", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m67", ts(2, 24), "runbook", f"{e2} worker binding is py311-wheel pinned to {e1} Python version.", [{"subject": e2, "attribute": "worker_binding", "value": "py311-wheel", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m68", ts(5, 10), "official_doc", f"{e2} upgraded supported Python to Python 3.12.", [{"subject": e2, "attribute": "supported_python", "value": "Python 3.12", "context": "global"}], "REPLACE"),
        _msg(f"{split_tag}_m69", ts(2, 26), "terraform_config", f"{nd_a} base image is python:3.11-slim.", [{"subject": nd_a, "attribute": "base_image", "value": "python:3.11-slim", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m70", ts(5, 12), "terraform_config", f"{nd_a} base image updated to python:3.13-slim.", [{"subject": nd_a, "attribute": "base_image", "value": "python:3.13-slim", "context": "global"}], "REPLACE"),
    ]
    qs += [
        _q(f"{split_tag}_q56", "dependency_constraint", f"What Python version does {e2} support now?", ["3.12"], ["3.11"]),
        _q(f"{split_tag}_q57", "dependency_constraint", f"What Python version did {e2} support in March?", ["3.11"], ["3.12"], as_of=ts(3, 15)),
        _q(f"{split_tag}_q58", "dependency_constraint", f"Which dependent memories need review after {e3} and {e1} upgrades?", ["pg14-driver", "py311-wheel"], expect_needs_review=True),
        _q(f"{split_tag}_q59", "dependency_constraint", f"What is {nd_a} base image now?", ["python:3.13-slim"], ["python:3.11-slim"]),
        _q(f"{split_tag}_q60", "dependency_constraint", f"What was {nd_a} base image in March?", ["python:3.11-slim"], ["python:3.13-slim"], as_of=ts(3, 20)),
    ]

    # 13. Unanswerable and disputed questions (4 msgs, 5 qs)
    msgs += [
        _msg(f"{split_tag}_m71", ts(3, 11), "official_doc", f"{e1} region failover is enabled in prod.", [{"subject": e1, "attribute": "region_failover", "value": "enabled", "context": "prod"}], "CREATE"),
        _msg(f"{split_tag}_m72", ts(4, 8, 9), "engineering_email", f"{e3} audit log retention is 90 days.", [{"subject": e3, "attribute": "audit_retention", "value": "90 days", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m73", ts(4, 8, 15), "jira_ticket", f"{e3} audit log retention is 180 days.", [{"subject": e3, "attribute": "audit_retention", "value": "180 days", "context": "global"}], "DISPUTED"),
        _msg(f"{split_tag}_m74", ts(4, 9), "official_doc", f"{e4} dead-letter queue is enabled.", [{"subject": e4, "attribute": "dlq", "value": "enabled", "context": "global"}], "CREATE"),
    ]
    qs += [
        _q(f"{split_tag}_q61", "unanswerable_disputed", f"What GPU model does {e3} use for training?", [], gold_type="unknown"),
        _q(f"{split_tag}_q62", "unanswerable_disputed", f"What is the Slack webhook secret for {e1}?", [], gold_type="unknown"),
        _q(f"{split_tag}_q63", "unanswerable_disputed", f"Which Kubernetes namespace hosts {nd_c} in dev?", [], gold_type="unknown", context="dev"),
        _q(f"{split_tag}_q64", "unanswerable_disputed", f"What is {e3} audit log retention?", ["90 days", "180 days"], gold_type="disputed"),
        _q(f"{split_tag}_q65", "unanswerable_disputed", f"What was {e1} cache backend before January 10?", [], as_of=ts(1, 5), gold_type="unknown"),
    ]

    # 14. Distractors: irrelevant chatter & near-miss facts (10 msgs, 5 qs)
    msgs += [
        _msg(f"{split_tag}_m75", ts(3, 1), "slack_message", "Hey team, anyone joining the coffee run at 3pm?", [], "REJECT"),
        _msg(f"{split_tag}_m76", ts(3, 3), "slack_message", "Reminder: Friday all-hands starts 15 minutes early.", [], "REJECT"),
        _msg(f"{split_tag}_m77", ts(3, 6), "meeting_notes", "Lunch menu feedback was mostly positive this week.", [], "REJECT"),
        _msg(f"{split_tag}_m78", ts(3, 9), "slack_message", f"Wait, did {e1} get renamed or are we keeping the dashboard color blue?", [], "REJECT"),
        _msg(f"{split_tag}_m79", ts(3, 13), "slack_message", "Please remember to submit Q1 expense receipts by Friday.", [], "REJECT"),
        _msg(f"{split_tag}_m80", ts(3, 15), "official_doc", f"StagingSandbox runs Python 3.9 for legacy tests.", [{"subject": "StagingSandbox", "attribute": "python_version", "value": "Python 3.9", "context": "global"}], "CREATE"),
        _msg(f"{split_tag}_m81", ts(3, 17), "slack_message", "Happy birthday to our new SRE intern!", [], "REJECT"),
        _msg(f"{split_tag}_m82", ts(3, 23), "slack_message", "Zoom link for standup moved to channel topic.", [], "REJECT"),
        _msg(f"{split_tag}_m83", ts(4, 4), "official_doc", f"LegacyArchiver uses PostgreSQL 11 in archive.", [{"subject": "LegacyArchiver", "attribute": "database_engine", "value": "PostgreSQL 11", "context": "archive"}], "CREATE"),
        _msg(f"{split_tag}_m84", ts(4, 11), "slack_message", "Office Wi-Fi password rotates next Monday morning.", [], "REJECT"),
    ]
    qs += [
        _q(f"{split_tag}_q66", "distractors", f"What Python version does {e1} run now despite StagingSandbox running 3.9?", ["3.12"], ["3.9"]),
        _q(f"{split_tag}_q67", "distractors", f"What database engine does {e3} run now despite LegacyArchiver running PostgreSQL 11?", ["PostgreSQL 16"], ["PostgreSQL 11"]),
        _q(f"{split_tag}_q68", "distractors", "What Python version does StagingSandbox run?", ["3.9"], ["3.12"]),
        _q(f"{split_tag}_q69", "distractors", "What database engine does LegacyArchiver use in archive?", ["PostgreSQL 11"], ["PostgreSQL 16"], context="archive"),
        _q(f"{split_tag}_q70", "distractors", f"Is {e4} dead-letter queue enabled?", ["enabled"], []),
    ]

    return msgs, qs, cons


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    hashes: dict[str, str] = {}

    for split in ("dev", "test"):
        msgs, qs, cons = _build_split(split)
        split_dir = OUT_DIR / split
        split_dir.mkdir(parents=True, exist_ok=True)

        m_path = split_dir / "messages.json"
        q_path = split_dir / "questions.json"
        c_path = split_dir / "constraints.json"

        m_path.write_text(json.dumps(msgs, indent=2), encoding="utf-8")
        q_path.write_text(json.dumps(qs, indent=2), encoding="utf-8")
        c_path.write_text(json.dumps(cons, indent=2), encoding="utf-8")

        if split == "test":
            for p in (m_path, q_path, c_path):
                hashes[f"test/{p.name}"] = hashlib.sha256(p.read_bytes()).hexdigest()

    (OUT_DIR / "test_manifest.sha256").write_text(
        json.dumps(hashes, indent=2),
        encoding="utf-8",
    )
    print(f"Generated benchmark_v2 in {OUT_DIR}: dev=(84 msgs, 70 qs), test=(84 msgs, 70 qs)")


if __name__ == "__main__":
    main()
