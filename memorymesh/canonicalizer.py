"""Phase 4: Value canonicalization for units, versions, booleans, and dates before relation checks."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Optional

_TIME_UNIT_SECONDS = {
    "s": 1.0,
    "sec": 1.0,
    "secs": 1.0,
    "second": 1.0,
    "seconds": 1.0,
    "m": 60.0,
    "min": 60.0,
    "mins": 60.0,
    "minute": 60.0,
    "minutes": 60.0,
    "h": 3600.0,
    "hr": 3600.0,
    "hrs": 3600.0,
    "hour": 3600.0,
    "hours": 3600.0,
    "d": 86400.0,
    "day": 86400.0,
    "days": 86400.0,
    "wk": 7 * 86400.0,
    "week": 7 * 86400.0,
    "weeks": 7 * 86400.0,
    "mo": 30 * 86400.0,
    "month": 30 * 86400.0,
    "months": 30 * 86400.0,
    "yr": 365 * 86400.0,
    "year": 365 * 86400.0,
    "years": 365 * 86400.0,
}

_BOOLEAN_MAP = {
    "true": "true",
    "yes": "true",
    "enabled": "true",
    "on": "true",
    "false": "false",
    "no": "false",
    "disabled": "false",
    "off": "false",
}


def canonicalize_duration(val: str) -> Optional[str]:
    """Convert duration strings like '15 minutes', '900 seconds', '30s', '1 month' to canonical seconds."""
    m = re.fullmatch(
        r"\s*(\d+(?:\.\d+)?)\s*(seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|weeks?|months?|years?|s|m|h|d)\s*",
        val.strip().lower(),
    )
    if not m:
        return None
    qty = float(m.group(1))
    unit = m.group(2)
    mult = _TIME_UNIT_SECONDS.get(unit)
    if mult is None:
        return None
    total_sec = qty * mult
    if abs(total_sec - round(total_sec)) < 1e-6:
        return f"duration:{int(round(total_sec))}s"
    return f"duration:{total_sec:.2f}s"


def canonicalize_version(val: str) -> Optional[str]:
    """Normalize versions like 'Python v3.12.0' / 'Python 3.12' / 'v3.12.0' to comparable canonical form."""
    s = val.strip().lower()
    # Skip if it contains rate/unit/OS qualifier that distinguishes e.g. 'on ubuntu 24.04'
    if " on " in s or "req/" in s:
        return None
    m = re.fullmatch(r"(?:([a-z][a-z0-9_-]*)\s+)?v?(\d+)\.(\d+)(?:\.(\d+))?", s)
    if not m:
        return None
    prefix = m.group(1) or ""
    major, minor, patch = int(m.group(2)), int(m.group(3)), int(m.group(4) or 0)
    ver = f"{major}.{minor}" if patch == 0 else f"{major}.{minor}.{patch}"
    return f"ver:{prefix}:{ver}"


def canonicalize_date(val: str) -> Optional[str]:
    s = val.strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d-%m-%Y", "%b %d, %Y", "%B %d, %Y"):
        try:
            return f"date:{datetime.strptime(s, fmt).date().isoformat()}"
        except ValueError:
            continue
    return None


def canonicalize_value(val: str) -> str:
    """Return a canonical representation for unit, version, boolean, and date equivalents."""
    cleaned = re.sub(r"\s+", " ", val.strip())
    lowered = cleaned.lower()

    if lowered in _BOOLEAN_MAP:
        return f"bool:{_BOOLEAN_MAP[lowered]}"

    dur = canonicalize_duration(cleaned)
    if dur is not None:
        return dur

    ver = canonicalize_version(cleaned)
    if ver is not None:
        return ver

    dt = canonicalize_date(cleaned)
    if dt is not None:
        return dt

    return lowered
