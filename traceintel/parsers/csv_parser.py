"""Parser for a single CSV/TSV evidence file.

The category is inferred from the header row. Rows become plain dicts keyed by
the (lower-cased, stripped) column names, so the normalizer can treat them like
JSON records.
"""
from __future__ import annotations

import csv
from pathlib import Path

from .base import ParsedData

_SIGNATURES = [
    ("calls", {"caller", "callee"}),
    ("calls", {"caller", "duration"}),
    ("locations", {"latitude", "longitude"}),
    ("locations", {"lat", "lon"}),
    ("messages", {"sender", "body"}),
    ("messages", {"sender", "receiver"}),
    ("browser", {"url"}),
    ("wifi", {"ssid"}),
    ("contacts", {"name", "phone"}),
]


def _infer_category(headers: set[str]) -> str:
    for category, signature in _SIGNATURES:
        if signature <= headers:
            return category
    return "events"


def parse_csv_file(path: str | Path) -> ParsedData:
    path = Path(path)
    data = ParsedData()
    delimiter = "\t" if path.suffix.lower() == ".tsv" else ","

    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=delimiter)
        if not reader.fieldnames:
            data.warnings.append("CSV had no header row; nothing imported.")
            return data
        norm_fields = {(h or "").strip().lower() for h in reader.fieldnames}
        category = _infer_category(norm_fields)
        rows = []
        for row in reader:
            rows.append({(k or "").strip().lower(): v for k, v in row.items()})
    getattr(data, category).extend(rows)
    if category == "events":
        data.warnings.append(
            f"CSV columns {sorted(norm_fields)} did not match a known category; "
            "imported as generic events."
        )
    return data
