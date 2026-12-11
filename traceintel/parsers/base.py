"""Shared structures for parsers."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional


@dataclass
class ParsedData:
    """Raw-but-structured output of a parser, grouped by category.

    Each list holds plain dicts in roughly their original shape. The normalizer
    is responsible for entity resolution and mapping into EvidenceRecords.
    """
    contacts: list[dict] = field(default_factory=list)
    messages: list[dict] = field(default_factory=list)
    calls: list[dict] = field(default_factory=list)
    locations: list[dict] = field(default_factory=list)
    wifi: list[dict] = field(default_factory=list)
    browser: list[dict] = field(default_factory=list)
    media: list[dict] = field(default_factory=list)
    events: list[dict] = field(default_factory=list)
    incidents: list[dict] = field(default_factory=list)

    warnings: list[str] = field(default_factory=list)
    manifest: dict = field(default_factory=dict)

    def categories_present(self) -> dict[str, int]:
        """Map of category -> record count, only for non-empty categories."""
        out = {}
        for name in ("contacts", "messages", "calls", "locations",
                     "wifi", "browser", "media", "events", "incidents"):
            items = getattr(self, name)
            if items:
                out[name] = len(items)
        return out

    def total_records(self) -> int:
        return sum(self.categories_present().values())


# --- timestamp parsing ------------------------------------------------------

_TS_FORMATS = (
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M:%S.%f",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%m/%d/%Y %H:%M:%S",
)


def parse_timestamp(value: Any) -> Optional[datetime]:
    """Best-effort parse of a timestamp into a naive datetime, or None."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value
    s = str(value).strip()
    # Normalize a trailing Z (UTC) — we store naive datetimes.
    if s.endswith("Z"):
        s = s[:-1]
    # Drop an explicit +HH:MM / -HH:MM offset for simplicity.
    for sign in ("+", ):
        if len(s) > 6 and s[-6] == sign and s[-3] == ":":
            s = s[:-6]
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        pass
    for fmt in _TS_FORMATS:
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None
