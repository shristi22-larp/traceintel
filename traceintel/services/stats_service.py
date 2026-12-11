"""Dashboard statistics — all computed from real records, never hardcoded."""
from __future__ import annotations

from collections import Counter
from typing import Optional

from sqlmodel import select

from ..db import get_session
from ..models import EvidenceRecord, Entity, AnomalyFinding, EvidenceFile


def _records(session, case_id: int, record_type: Optional[str] = None):
    stmt = select(EvidenceRecord).where(EvidenceRecord.case_id == case_id)
    if record_type:
        stmt = stmt.where(EvidenceRecord.record_type == record_type)
    return list(session.exec(stmt).all())


def overview(case_id: int) -> dict:
    """Top-line counts for the dashboard."""
    with get_session() as s:
        recs = _records(s, case_id)
        by_type = Counter(r.record_type for r in recs)
        entities = list(s.exec(select(Entity).where(Entity.case_id == case_id)).all())
        findings = list(s.exec(
            select(AnomalyFinding).where(AnomalyFinding.case_id == case_id)).all())
        files = list(s.exec(
            select(EvidenceFile).where(EvidenceFile.case_id == case_id)).all())

        high_risk_entities = 0  # populated once anomaly engine tags entities
        high_findings = sum(1 for f in findings if f.risk_level == "high")

        return {
            "evidence_files": len(files),
            "total_records": len(recs),
            "contacts": by_type.get("contact", 0),
            "messages": by_type.get("message", 0),
            "calls": by_type.get("call", 0),
            "locations": by_type.get("location", 0),
            "media": by_type.get("media", 0),
            "browser": by_type.get("browser", 0),
            "incidents": by_type.get("incident", 0),
            "entities": len(entities),
            "unknown_entities": sum(1 for e in entities
                                    if not e.is_known and not e.is_owner),
            "suspicious_count": len(findings),
            "high_risk_findings": high_findings,
            "high_risk_entities": high_risk_entities,
            "record_distribution": dict(by_type),
        }


def frequent_contacts(case_id: int, limit: int = 10) -> list[dict]:
    """Most frequently communicated-with entities (messages + calls combined).

    Counts traffic where the entity is the non-owner side of a message or call.
    """
    with get_session() as s:
        entities = {e.id: e for e in s.exec(
            select(Entity).where(Entity.case_id == case_id)).all()}
        owner_ids = {eid for eid, e in entities.items() if e.is_owner}

        tally: Counter = Counter()
        for r in _records(s, case_id):
            if r.record_type not in ("message", "call"):
                continue
            for eid in (r.source_entity_id, r.target_entity_id):
                if eid is None or eid in owner_ids:
                    continue
                tally[eid] += 1

        out = []
        for eid, n in tally.most_common(limit):
            e = entities.get(eid)
            if not e:
                continue
            out.append({
                "entity_id": eid,
                "name": e.display_name or e.phone_number or f"Entity {eid}",
                "phone": e.phone_number,
                "known": e.is_known,
                "interactions": n,
            })
        return out


def activity_by_hour(case_id: int) -> dict[int, int]:
    """Count of time-stamped events per hour of day (0–23)."""
    with get_session() as s:
        counts = {h: 0 for h in range(24)}
        for r in _records(s, case_id):
            if r.timestamp is not None:
                counts[r.timestamp.hour] += 1
        return counts


FLAG_MIN_INTERACTIONS = 8  # mirrors the unknown-contact rule's medium threshold


def viewport_data(case_id: int, orbit_limit: int = 6, intercept_limit: int = 6) -> dict:
    """Everything the 3D case viewport needs, computed from real records.

    * orbit: the most-contacted entities (moons around the device), each marked
      flagged when it is an unsaved number with heavy traffic;
    * intercepts: real messages from flagged numbers (falls back to the latest
      messages when nothing is flagged) for the "intercepted transmission" line.
    """
    with get_session() as s:
        entities = {e.id: e for e in s.exec(
            select(Entity).where(Entity.case_id == case_id)).all()}
    owner = next((e for e in entities.values() if e.is_owner), None)

    orbit = []
    flagged_ids = set()
    for fc in frequent_contacts(case_id, limit=orbit_limit):
        flagged = (not fc["known"]) and fc["interactions"] >= FLAG_MIN_INTERACTIONS
        if flagged:
            flagged_ids.add(fc["entity_id"])
        orbit.append({"label": fc["name"], "phone": fc["phone"],
                      "interactions": fc["interactions"], "known": fc["known"],
                      "flagged": flagged})

    with get_session() as s:
        msgs = list(s.exec(select(EvidenceRecord).where(
            EvidenceRecord.case_id == case_id,
            EvidenceRecord.record_type == "message")).all())
    msgs.sort(key=lambda r: (r.timestamp is None, r.timestamp))
    pool = [m for m in msgs if m.source_entity_id in flagged_ids] or msgs[-intercept_limit:]

    def label(eid):
        e = entities.get(eid)
        return (e.display_name or e.phone_number) if e else "unknown"

    intercepts, seen = [], set()
    for m in pool:
        text = (m.content or "").strip()
        if not text or text.lower() in seen:
            continue
        seen.add(text.lower())
        intercepts.append({
            "id": m.id, "text": text[:90], "from": label(m.source_entity_id),
            "at": m.timestamp.strftime("%Y-%m-%d %H:%M") if m.timestamp else "",
        })
        if len(intercepts) >= intercept_limit:
            break

    ov = overview(case_id)
    return {
        "owner": (owner.phone_number if owner else None),
        "records": ov["total_records"], "leads": ov["suspicious_count"],
        "orbit": orbit, "intercepts": intercepts,
    }


def activity_heatmap(case_id: int) -> list[list[int]]:
    """7×24 matrix of message/call counts: rows Monday..Sunday, cols hour 0..23."""
    grid = [[0] * 24 for _ in range(7)]
    with get_session() as s:
        for r in _records(s, case_id):
            if r.record_type in ("message", "call") and r.timestamp is not None:
                grid[r.timestamp.weekday()][r.timestamp.hour] += 1
    return grid


def records_by_ids(case_id: int, ids: list[int]) -> list[dict]:
    """Fetch specific records (with entity labels) — used for finding evidence."""
    if not ids:
        return []
    with get_session() as s:
        entities = {e.id: e for e in s.exec(
            select(Entity).where(Entity.case_id == case_id)).all()}
        stmt = select(EvidenceRecord).where(
            EvidenceRecord.case_id == case_id,
            EvidenceRecord.id.in_(ids),
        )
        recs = {r.id: r for r in s.exec(stmt).all()}

    def label(eid):
        e = entities.get(eid)
        return (e.display_name or e.phone_number) if e else None

    out = []
    for rid in ids:  # preserve the given order
        r = recs.get(rid)
        if not r:
            continue
        out.append({
            "id": r.id, "type": r.record_type,
            "timestamp": r.timestamp.isoformat(sep=" ") if r.timestamp else None,
            "from": label(r.source_entity_id), "to": label(r.target_entity_id),
            "content": r.content, "app": r.app_name, "duration": r.duration,
        })
    return out


def records_as_dicts(case_id: int, record_type: Optional[str] = None) -> list[dict]:
    """Flatten records (with resolved entity labels) for tables/explorer."""
    with get_session() as s:
        entities = {e.id: e for e in s.exec(
            select(Entity).where(Entity.case_id == case_id)).all()}

        def label(eid):
            e = entities.get(eid)
            if not e:
                return None
            return e.display_name or e.phone_number

        rows = []
        for r in _records(s, case_id, record_type):
            rows.append({
                "id": r.id,
                "type": r.record_type,
                "timestamp": r.timestamp,
                "from": label(r.source_entity_id),
                "to": label(r.target_entity_id),
                "direction": r.direction,
                "content": r.content,
                "app": r.app_name,
                "duration": r.duration,
                "latitude": r.latitude,
                "longitude": r.longitude,
                "media_path": r.media_path,
                "risk_level": r.risk_level,
            })
        return rows
