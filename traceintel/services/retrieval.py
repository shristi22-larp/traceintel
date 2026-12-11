"""Structured evidence retrieval for the AI assistant.

The assistant never sends the whole database to the LLM. Instead, a natural-
language question is parsed into deterministic filters (entities, time window,
record types, keywords), records matching those filters are fetched from the
case, and only those records are passed to the LLM for synthesis.

This module is pure/testable and needs no API key.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, time
from typing import Optional

from sqlmodel import select

from ..db import get_session
from ..models import EvidenceRecord, Entity
from ..parsers.normalizer import canon_phone

# Keyword → record_type hints.
_TYPE_HINTS = {
    "message": "message", "messages": "message", "sms": "message", "text": "message",
    "texts": "message", "chat": "message", "chats": "message", "whatsapp": "message",
    "telegram": "message", "conversation": "message", "conversations": "message",
    "call": "call", "calls": "call", "called": "call", "phone call": "call",
    "dialed": "call",
    "location": "location", "locations": "location", "gps": "location",
    "where": "location", "place": "location", "moved": "location", "movement": "location",
    "contact": "contact", "contacts": "contact",
    "browser": "browser", "website": "browser", "url": "browser", "web": "browser",
    "media": "media", "image": "media", "images": "media", "photo": "media",
    "photos": "media", "picture": "media",
    "wifi": "wifi", "network": "wifi",
    "incident": "incident", "incidents": "incident",
}

# Named time-of-day periods → (start_hour, end_hour) inclusive-ish, may wrap.
_PERIODS = {
    "late night": (0, 4), "midnight": (23, 1), "night": (22, 4),
    "morning": (5, 11), "noon": (11, 13), "afternoon": (12, 16),
    "evening": (17, 21),
}

_STOPWORDS = {
    "show", "find", "all", "the", "a", "an", "with", "me", "of", "to", "and",
    "or", "what", "who", "which", "when", "where", "how", "is", "are", "was",
    "were", "between", "during", "on", "at", "from", "any", "most", "list",
    "give", "please", "about", "that", "this", "these", "those", "for", "in",
    "did", "do", "does", "has", "have", "had", "you", "could", "can", "there",
    "summarize", "summary", "identify", "unusual", "suspicious", "frequent",
    "frequently", "communication", "communications", "activity", "activities",
    "number", "numbers", "contact", "contacts", "message", "messages", "call",
    "calls", "day", "date", "time", "owner", "device",
    # Generic verbs/nouns that describe the ask, not evidence content:
    "communicated", "communicate", "exchanged", "exchange", "mention",
    "mentioned", "mentions", "happened", "happen", "happening", "history",
    "talk", "talked", "spoke", "speak", "sent", "send", "received", "receive",
    "made", "make", "involved", "involve", "related", "relation", "relationship",
    "relationships", "connection", "connections", "connected", "pattern",
    "patterns", "around", "near", "possible", "possibly", "entity", "entities",
    "records", "record", "evidence", "data", "logs", "log", "report",
    "unknown", "known",
}

_PHONE_RE = re.compile(r"\+?\d[\d\-\s]{6,}\d")
_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
# "10 PM", "4am", "22:00"
_CLOCK_RE = re.compile(r"\b(\d{1,2})\s*(?::(\d{2}))?\s*([ap]\.?m\.?)?\b", re.IGNORECASE)
_BETWEEN_RE = re.compile(
    r"between\s+(.+?)\s+and\s+(.+?)(?:\s+on\b|\s+for\b|[.?!]|$)", re.IGNORECASE)


@dataclass
class TimeFilter:
    date_only: Optional[datetime] = None     # a specific calendar day
    start_hour: Optional[int] = None
    end_hour: Optional[int] = None
    label: Optional[str] = None

    def matches(self, ts: Optional[datetime]) -> bool:
        if ts is None:
            return False
        if self.date_only is not None and ts.date() != self.date_only.date():
            return False
        if self.start_hour is not None and self.end_hour is not None:
            h = ts.hour
            if self.start_hour <= self.end_hour:
                return self.start_hour <= h <= self.end_hour
            # wraps past midnight, e.g. 22 → 04
            return h >= self.start_hour or h <= self.end_hour
        return True

    def active(self) -> bool:
        return self.date_only is not None or self.start_hour is not None


@dataclass
class QueryPlan:
    record_types: list[str] = field(default_factory=list)
    entity_ids: list[int] = field(default_factory=list)
    entity_labels: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    time: TimeFilter = field(default_factory=TimeFilter)
    only_unknown: bool = False  # restrict to traffic with non-contact numbers

    def has_mandatory(self) -> bool:
        return bool(self.entity_ids or self.time.active()
                    or self.record_types or self.only_unknown)

    def describe(self) -> str:
        parts = []
        if self.record_types:
            parts.append("types=" + ",".join(self.record_types))
        if self.entity_labels:
            parts.append("entities=" + ", ".join(dict.fromkeys(self.entity_labels)))
        if self.only_unknown:
            parts.append("unknown-numbers only")
        if self.time.active():
            parts.append("time=" + (self.time.label or "set"))
        if self.keywords:
            parts.append("keywords=" + ",".join(self.keywords))
        return "; ".join(parts) or "broad scan (no strong filters)"


@dataclass
class RetrievalResult:
    plan: QueryPlan
    records: list[dict]
    total_matched: int

    @property
    def count(self) -> int:
        return len(self.records)


def _parse_clock(text: str) -> Optional[int]:
    m = _CLOCK_RE.search(text.strip())
    if not m:
        return None
    hour = int(m.group(1))
    ampm = (m.group(3) or "").replace(".", "").lower()
    if ampm == "pm" and hour < 12:
        hour += 12
    elif ampm == "am" and hour == 12:
        hour = 0
    return hour % 24


def _build_time_filter(q: str) -> TimeFilter:
    tf = TimeFilter()
    labels = []

    dm = _DATE_RE.search(q)
    if dm:
        try:
            tf.date_only = datetime.fromisoformat(dm.group(1))
            labels.append(dm.group(1))
        except ValueError:
            pass

    ql = q.lower()
    bm = _BETWEEN_RE.search(ql)
    if bm:
        h1 = _parse_clock(bm.group(1))
        h2 = _parse_clock(bm.group(2))
        if h1 is not None and h2 is not None:
            tf.start_hour, tf.end_hour = h1, h2
            labels.append(f"{h1:02d}:00–{h2:02d}:00")
    if tf.start_hour is None:
        for name, (s, e) in _PERIODS.items():
            if name in ql:
                tf.start_hour, tf.end_hour = s, e
                labels.append(name)
                break

    tf.label = " ".join(labels) if labels else None
    return tf


def build_plan(case_id: int, question: str) -> QueryPlan:
    plan = QueryPlan()
    q = question.strip()
    ql = q.lower()

    # Record types
    for kw, rtype in _TYPE_HINTS.items():
        if re.search(rf"\b{re.escape(kw)}\b", ql) and rtype not in plan.record_types:
            plan.record_types.append(rtype)

    # Time
    plan.time = _build_time_filter(q)

    # "unknown number/contact" intent.
    if re.search(r"\bunknown\b", ql):
        plan.only_unknown = True

    # Entities: phones + names matched against this case's entities.
    with get_session() as s:
        entities = list(s.exec(select(Entity).where(Entity.case_id == case_id)).all())

    phones = {canon_phone(p) for p in _PHONE_RE.findall(q)}
    phones.discard(None)
    for e in entities:
        matched = False
        if e.phone_number and e.phone_number in phones:
            matched = True
        if e.display_name and len(e.display_name) > 2:
            if re.search(rf"\b{re.escape(e.display_name.lower())}\b", ql):
                matched = True
        if matched and not e.is_owner:
            plan.entity_ids.append(e.id)
            plan.entity_labels.append(e.display_name or e.phone_number)

    # Keywords (content search) — significant words not already consumed.
    tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9]{2,}", ql)
    for t in tokens:
        if t in _STOPWORDS or t in _TYPE_HINTS or t in _PERIODS:
            continue
        if any(t in (lbl or "").lower() for lbl in plan.entity_labels):
            continue
        if t not in plan.keywords:
            plan.keywords.append(t)
    plan.keywords = plan.keywords[:6]
    return plan


def retrieve(case_id: int, question: str, limit: int = 60) -> RetrievalResult:
    """Parse the question into a plan and fetch matching records."""
    plan = build_plan(case_id, question)

    with get_session() as s:
        entities = {e.id: e for e in s.exec(
            select(Entity).where(Entity.case_id == case_id)).all()}

        stmt = select(EvidenceRecord).where(EvidenceRecord.case_id == case_id)
        if plan.record_types:
            stmt = stmt.where(EvidenceRecord.record_type.in_(plan.record_types))
        records = list(s.exec(stmt).all())

    def label(eid):
        e = entities.get(eid)
        return (e.display_name or e.phone_number) if e else None

    entity_set = set(plan.entity_ids)
    unknown_ids = {e.id for e in entities.values()
                   if not e.is_known and not e.is_owner}

    def passes_structural(r) -> bool:
        """Mandatory filters: entity, unknown-only, and time."""
        if entity_set and (r.source_entity_id not in entity_set
                           and r.target_entity_id not in entity_set):
            return False
        if plan.only_unknown and (r.source_entity_id not in unknown_ids
                                  and r.target_entity_id not in unknown_ids):
            return False
        if plan.time.active() and not plan.time.matches(r.timestamp):
            return False
        return True

    def matches_keywords(r) -> bool:
        hay = " ".join(str(x or "") for x in
                       (r.content, label(r.source_entity_id), label(r.target_entity_id),
                        r.app_name)).lower()
        return any(k in hay for k in plan.keywords)

    # A structural filter is a strong signal (specific entity, time window, or
    # unknown-numbers). Record-type alone is not — "messages about X" with no X
    # found should return nothing, not every message.
    has_structural = bool(entity_set or plan.only_unknown or plan.time.active())

    base = [r for r in records if passes_structural(r)]
    if plan.keywords:
        kw = [r for r in base if matches_keywords(r)]
        # Fall back to the structural matches only when a structural filter is
        # present but the (likely descriptive) keywords matched nothing.
        matched = kw if (kw or not has_structural) else base
    else:
        matched = base

    matched.sort(key=lambda r: (r.timestamp is None, r.timestamp or datetime.min))
    total = len(matched)
    trimmed = matched[:limit]

    rows = [{
        "id": r.id,
        "type": r.record_type,
        "timestamp": r.timestamp.isoformat(sep=" ") if r.timestamp else None,
        "from": label(r.source_entity_id),
        "to": label(r.target_entity_id),
        "direction": r.direction,
        "content": r.content,
        "app": r.app_name,
        "duration": r.duration,
        "latitude": r.latitude,
        "longitude": r.longitude,
    } for r in trimmed]

    return RetrievalResult(plan=plan, records=rows, total_matched=total)
