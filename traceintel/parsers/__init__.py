"""Pluggable parsers that turn raw forensic exports into a common ParsedData.

Supported inputs:
  * A folder-style UFDR extraction (the sample ``fake_ufdr`` layout).
  * A single JSON file (category-keyed dict, or a typed/flat list).
  * A single CSV file (category inferred from the header row).

Parsers never touch the database and never alter the source; they only read.
"""
from __future__ import annotations

from pathlib import Path

from .base import ParsedData
from .ufdr_folder import parse_ufdr_folder
from .json_parser import parse_json_file
from .csv_parser import parse_csv_file
from .xml_parser import parse_xml_file


def parse_path(path: str | Path) -> ParsedData:
    """Dispatch to the right parser based on what ``path`` is."""
    path = Path(path)
    if path.is_dir():
        return parse_ufdr_folder(path)
    suffix = path.suffix.lower()
    if suffix == ".json":
        return parse_json_file(path)
    if suffix in {".csv", ".tsv"}:
        return parse_csv_file(path)
    if suffix == ".xml":
        return parse_xml_file(path)
    raise ValueError(
        f"Unsupported evidence format: '{suffix or path.name}'. "
        "Supported: folder-style UFDR extraction, .json, .csv, .xml."
    )


__all__ = ["ParsedData", "parse_path", "parse_ufdr_folder",
           "parse_json_file", "parse_csv_file", "parse_xml_file"]
