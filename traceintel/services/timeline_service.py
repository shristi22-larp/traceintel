"""Timeline reconstruction: merge all time-stamped records chronologically."""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlmodel import select

from ..db import get_session
from ..models import EvidenceRecord, Entity

# Record types that carry a meaningful point in time.
TIMELINE_TYPES = ("message", "call", "location", "browser", "wifi", "event", "incident")


def entity_options(case_id: int) -> list[tuple[int, str]]:
    """(id, label) for entities that appear in communication, for filters."""
    with get_session() as s:
        ents = s.exec(select(Entity).where(Entity.case_id == case_id)).all()
        out = []
        for e in ents:
            if e.is_owner:
                continue
            out.append((e.id, e.display_name or e.phone_number or f"Entity {e.id}"))
        return sorted(out, key=lambda x: x[1].lower())


def timeline(
    case_id: int,
    types: Optional[list[str]] = None,
    entity_id: Optional[int] = None,
    start: Optional[date] = None,
    end: Optional[date] = None,
) -> list[dict]:
    """Return time-stamped records (chronological) with resolved entity labels."""
    with get_session() as s:
        entities = {e.id: e for e in s.exec(
            select(Entity).where(Entity.case_id == case_id)).all()}

        stmt = select(EvidenceRecord).where(
            EvidenceRecord.case_id == case_id,
            EvidenceRecord.timestamp.is_not(None),
        )
        allowed = types or list(TIMELINE_TYPES)
        stmt = stmt.where(EvidenceRecord.record_type.in_(allowed))
        records = list(s.exec(stmt).all())

    def label(eid):
        e = entities.get(eid)
        return (e.display_name or e.phone_number) if e else None

    rows = []
    for r in records:
        if entity_id is not None and entity_id not in (r.source_entity_id, r.target_entity_id):
            continue
        if start and r.timestamp.date() < start:
            continue
        if end and r.timestamp.date() > end:
            continue
        rows.append({
            "id": r.id,
            "timestamp": r.timestamp,
            "type": r.record_type,
            "from": label(r.source_entity_id),
            "to": label(r.target_entity_id),
            "direction": r.direction,
            "summary": _summarize(r, label),
            "content": r.content,
            "risk_level": r.risk_level,
        })
    rows.sort(key=lambda x: x["timestamp"])
    return rows


def _summarize(r: EvidenceRecord, label) -> str:
    """One-line human description of a record for the timeline."""
    src = label(r.source_entity_id) or "?"
    dst = label(r.target_entity_id) or "device owner"
    if r.record_type == "message":
        body = (r.content or "").strip()
        body = body[:80] + "…" if len(body) > 80 else body
        return f"{r.app_name or 'message'}: {src} → {dst} — “{body}”"
    if r.record_type == "call":
        d = f"{r.duration}s" if r.duration else "no answer"
        return f"call ({r.direction or '?'}, {d}): {src} → {dst}"
    if r.record_type == "location":
        return f"location @ ({r.latitude:.4f}, {r.longitude:.4f})" if r.latitude is not None \
            else "location recorded"
    if r.record_type == "browser":
        return f"browsed: {r.content}"
    if r.record_type == "wifi":
        return f"wifi: {r.content}"
    if r.record_type == "incident":
        c = (r.content or "").strip()
        return f"⚠️ incident: {c[:90]}"
    return r.content or r.record_type
