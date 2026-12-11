"""Normalized, case-scoped data model for TRACEINTEL.

Design goals:
  * Every record belongs to exactly one Case (isolation).
  * A single EvidenceRecord table with a ``record_type`` discriminator makes the
    timeline, graph and anomaly engine trivial to build over one query.
  * Each record keeps ``raw_json`` (the original record) so we never lose or
    silently alter source evidence, and can always "show the source".
  * People/numbers are de-duplicated into Entity rows so the graph and
    "frequent contacts" stats work.
"""
from __future__ import annotations

import warnings
from datetime import datetime, date, timezone
from typing import Optional

from pydantic import NaiveDatetime
from sqlmodel import SQLModel, Field


_TABLES = ("case", "evidencefile", "entity", "evidencerecord", "anomalyfinding",
           "auditlog")

# Streamlit re-executes this module when source files change. SQLModel keeps one
# shared table registry, so drop our earlier definitions first; otherwise the
# redefinition raises "Table 'case' is already defined" (or, with
# extend_existing, piles up duplicate indexes that break create_all).
for _name in _TABLES:
    if _name in SQLModel.metadata.tables:
        SQLModel.metadata.remove(SQLModel.metadata.tables[_name])
warnings.filterwarnings(
    "ignore", message=r".*declarative base already contains a class with the same class name.*")


def _utcnow() -> datetime:
    """Current UTC time as a naive datetime (matches NaiveDatetime storage)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# --- Controlled vocabularies (kept as plain strings for SQLite simplicity) ---

RECORD_TYPES = (
    "message", "call", "contact", "location",
    "browser", "wifi", "media", "event", "incident",
)
RISK_LEVELS = ("low", "medium", "high", "unknown")
ENTITY_TYPES = ("contact", "phone", "app", "device", "location")


class Case(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    case_number: str = Field(index=True)
    name: str
    description: Optional[str] = None
    investigator_name: Optional[str] = None
    investigator_id: Optional[str] = None
    investigation_date: Optional[date] = None
    status: str = Field(default="open")  # open / closed / archived
    created_at: NaiveDatetime = Field(default_factory=_utcnow)


class EvidenceFile(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    case_id: int = Field(foreign_key="case.id", index=True)
    filename: str
    file_type: Optional[str] = None          # json / csv / xml / ufdr_folder / zip
    sha256_hash: str = Field(index=True)
    file_size: int = 0
    storage_path: Optional[str] = None       # preserved original (immutable)
    parse_status: str = Field(default="pending")  # pending/parsed/failed/partial
    record_count: int = 0
    notes: Optional[str] = None
    upload_time: NaiveDatetime = Field(default_factory=_utcnow)


class Entity(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    case_id: int = Field(foreign_key="case.id", index=True)
    entity_type: str = Field(default="phone")
    display_name: Optional[str] = None
    phone_number: Optional[str] = Field(default=None, index=True)
    email: Optional[str] = None
    is_known: bool = Field(default=False)    # True when matched to a saved contact
    is_owner: bool = Field(default=False)    # the device owner
    meta_json: Optional[str] = None
    created_at: NaiveDatetime = Field(default_factory=_utcnow)


class EvidenceRecord(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    case_id: int = Field(foreign_key="case.id", index=True)
    evidence_file_id: Optional[int] = Field(default=None, foreign_key="evidencefile.id")
    record_type: str = Field(index=True)

    timestamp: Optional[NaiveDatetime] = Field(default=None, index=True)
    source_entity_id: Optional[int] = Field(default=None, foreign_key="entity.id")
    target_entity_id: Optional[int] = Field(default=None, foreign_key="entity.id")

    direction: Optional[str] = None          # incoming / outgoing / missed / None
    content: Optional[str] = None            # message body, URL, event detail, etc.
    app_name: Optional[str] = None           # telegram, whatsapp, sms, browser...
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    duration: Optional[int] = None           # seconds (calls)
    media_path: Optional[str] = None
    file_size: int = 0                       # size in bytes (for media, attachments)

    risk_level: str = Field(default="unknown")
    raw_json: Optional[str] = None           # original source record, verbatim
    created_at: NaiveDatetime = Field(default_factory=_utcnow)


class AnomalyFinding(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    case_id: int = Field(foreign_key="case.id", index=True)
    title: str
    risk_level: str = Field(default="low")
    reason: Optional[str] = None
    detection_method: Optional[str] = None
    confidence: Optional[str] = None         # human-readable severity/confidence
    evidence_record_ids: Optional[str] = None  # JSON list of EvidenceRecord ids
    created_at: NaiveDatetime = Field(default_factory=_utcnow)


class AuditLog(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    case_id: Optional[int] = Field(default=None, foreign_key="case.id", index=True)
    action: str
    detail: Optional[str] = None
    actor: Optional[str] = None
    timestamp: NaiveDatetime = Field(default_factory=_utcnow)
    prev_hash: Optional[str] = None          # SHA-256 of previous log entry (chain of custody)
