"""Terraform connector: parses .tfstate JSON and .tf HCL2 files into pre-structured claims (zero LLM calls)."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from memorymesh.connectors.base import IngestItem


def _unquote(val: Any) -> str:
    s = str(val).strip()
    if len(s) >= 2 and ((s[0] == '"' and s[-1] == '"') or (s[0] == "'" and s[-1] == "'")):
        return s[1:-1]
    return s


def _infer_context(attrs: dict[str, Any], default_ctx: str = "global") -> str:
    tags = attrs.get("tags") or {}
    env = _unquote(
        tags.get("Environment")
        or tags.get("env")
        or attrs.get("environment")
        or attrs.get("workspace")
        or ""
    ).lower()
    if env in {"global", "all", "default"}:
        return "global"
    if env in {"prod", "production", "live"}:
        return "prod"
    if env in {"staging", "stage", "preprod"}:
        return "staging"
    if env in {"dev", "development"}:
        return "dev"
    return default_ctx


class TerraformConnector:
    name = "terraform"

    def _claims_from_attrs(
        self,
        subject: str,
        attrs: dict[str, Any],
        ts_iso: str,
        context: str,
    ) -> list[dict[str, Any]]:
        claims: list[dict[str, Any]] = []
        mapping = {
            "python_version": "python_version",
            "runtime": "python_version",
            "instance_type": "instance_type",
            "engine_version": "database_engine",
            "database_engine": "database_engine",
            "replica_count": "replica_count",
            "replicas": "replica_count",
            "rate_limit": "rate_limit",
            "tls_version": "tls_version",
            "retention_days": "retention_policy",
        }
        for key, attr_name in mapping.items():
            if key in attrs and attrs[key] not in (None, ""):
                val = _unquote(attrs[key])
                if key == "retention_days" and "day" not in val.lower():
                    val = f"{val} days"
                claims.append(
                    {
                        "subject": _unquote(subject),
                        "attribute": attr_name,
                        "value": val,
                        "time": ts_iso,
                        "context": context,
                        "certainty": 0.95,
                        "depends_on": [],
                    }
                )
        return claims

    def parse(self, raw: str | Path | dict[str, Any]) -> list[IngestItem]:
        source_ref = "terraform_payload"
        ts = datetime.utcnow().replace(microsecond=0)

        if isinstance(raw, Path):
            source_ref = str(raw)
            text = raw.read_text(encoding="utf-8")
            if raw.suffix.lower() == ".tf":
                return self._parse_hcl(text, source_ref, ts)
            data = json.loads(text)
        elif isinstance(raw, str):
            stripped = raw.strip()
            if stripped.startswith("{"):
                data = json.loads(stripped)
            else:
                return self._parse_hcl(stripped, source_ref, ts)
        else:
            data = raw

        if isinstance(data, dict) and data.get("timestamp"):
            ts = datetime.fromisoformat(str(data["timestamp"]).rstrip("Z"))

        items: list[IngestItem] = []
        resources = data.get("resources", []) if isinstance(data, dict) else []
        workspace_ctx = str(data.get("workspace", "global")) if isinstance(data, dict) else "global"

        for res in resources:
            res_name = str(res.get("name") or res.get("type") or "Resource")
            for idx, inst in enumerate(res.get("instances", [])):
                attrs = inst.get("attributes", {})
                subject = str(attrs.get("service_name") or attrs.get("name") or res_name)
                ctx = _infer_context(attrs, workspace_ctx)
                inst_ts_raw = attrs.get("updated_at") or data.get("timestamp")
                inst_ts = datetime.fromisoformat(str(inst_ts_raw).rstrip("Z")) if inst_ts_raw else ts
                claims = self._claims_from_attrs(subject, attrs, inst_ts.isoformat(), ctx)
                if claims:
                    items.append(
                        IngestItem(
                            text=None,
                            claims=claims,
                            source="terraform_config",
                            source_ref=f"{source_ref}#{res_name}[{idx}]",
                            timestamp=inst_ts,
                            context_hint=ctx,
                        )
                    )
        return items

    def _parse_hcl(self, hcl_text: str, source_ref: str, ts: datetime) -> list[IngestItem]:
        import hcl2

        parsed = hcl2.loads(hcl_text)
        items: list[IngestItem] = []
        for res_block in parsed.get("resource", []):
            for res_type, bodies in res_block.items():
                for res_name, attrs in bodies.items():
                    subject = _unquote(attrs.get("service_name") or attrs.get("name") or res_name)
                    ctx = _infer_context(attrs, "global")
                    claims = self._claims_from_attrs(subject, attrs, ts.isoformat(), ctx)
                    if claims:
                        items.append(
                            IngestItem(
                                text=None,
                                claims=claims,
                                source="terraform_config",
                                source_ref=f"{source_ref}#{res_type}.{res_name}",
                                timestamp=ts,
                                context_hint=ctx,
                            )
                        )
        return items
