"""Normalize ParsedData into Entity + EvidenceRecord rows for one case/file.

Entity resolution: phone numbers are canonicalized and de-duplicated into
Entity rows. Contacts create "known" entities; numbers seen only in traffic are
"unknown". The device owner is flagged ``is_owner``.
"""
from __future__ import annotations

import json
import re
from typing import Optional

from sqlmodel import Session, select

from ..models import Entity, EvidenceRecord
from .base import ParsedData, parse_timestamp


def canon_phone(value) -> Optional[str]:
    """Canonicalize a phone/identifier: keep a leading + and digits only."""
    if value is None:
        return None
    s = str(value).strip()
    if not s:
        return None
    plus = s.startswith("+")
    digits = re.sub(r"\D", "", s)
    if not digits:
        return s  # non-numeric identifier (e.g. an app handle) — keep as-is
    return ("+" if plus else "") + digits


class _EntityResolver:
    """Get-or-create Entity rows, cached by canonical phone within a case."""

    def __init__(self, session: Session, case_id: int, owner_number: Optional[str]):
        self.session = session
        self.case_id = case_id
        self.owner = canon_phone(owner_number)
        self.by_phone: dict[str, Entity] = {}
        self._new: list[Entity] = []

    def get(self, raw_value, display_name: Optional[str] = None,
            known: bool = False) -> Optional[Entity]:
        phone = canon_phone(raw_value)
        if phone is None:
            return None
        ent = self.by_phone.get(phone)
        if ent is None:
            ent = Entity(
                case_id=self.case_id,
                entity_type="contact" if known else "phone",
                display_name=display_name,
                phone_number=phone,
                is_known=known,
                is_owner=(self.owner is not None and phone == self.owner),
            )
            self.session.add(ent)
            self.by_phone[phone] = ent
            self._new.append(ent)
        else:
            # Enrich an existing entity if we now have better info.
            if known:
                ent.is_known = True
                ent.entity_type = "contact"
            if display_name and not ent.display_name:
                ent.display_name = display_name
        return ent

    def flush(self) -> None:
        """Assign primary keys so records can reference entity ids."""
        if self._new:
            self.session.flush()
            self._new.clear()


def normalize(
    data: ParsedData,
    session: Session,
    case_id: int,
    evidence_file_id: Optional[int] = None,
    owner_number: Optional[str] = None,
) -> dict[str, int]:
    """Create Entity + EvidenceRecord rows. Returns a per-type count summary.

    The caller is responsible for committing the session.
    """
    resolver = _EntityResolver(session, case_id, owner_number)
    counts: dict[str, int] = {}

    def add_record(**kwargs) -> None:
        rec = EvidenceRecord(case_id=case_id, evidence_file_id=evidence_file_id, **kwargs)
        session.add(rec)
        counts[kwargs["record_type"]] = counts.get(kwargs["record_type"], 0) + 1

    # 1) Contacts first so later traffic resolves to "known" entities.
    for c in data.contacts:
        ent = resolver.get(c.get("phone") or c.get("number"),
                           display_name=c.get("name"), known=True)
        if ent is not None:
            if c.get("email") and not ent.email:
                ent.email = c.get("email")
    resolver.flush()

    for c in data.contacts:
        ent = resolver.get(c.get("phone") or c.get("number"),
                           display_name=c.get("name"), known=True)
        add_record(
            record_type="contact",
            source_entity_id=ent.id if ent else None,
            content=c.get("name"),
            app_name="address_book",
            raw_json=json.dumps(c, ensure_ascii=False),
        )

    # 2) Messages
    for m in data.messages:
        src = resolver.get(m.get("sender") or m.get("from"))
        dst = resolver.get(m.get("receiver") or m.get("to"))
        resolver.flush()
        attachments = m.get("attachments")
        media_path = None
        if isinstance(attachments, list) and attachments:
            media_path = str(attachments[0])
        add_record(
            record_type="message",
            timestamp=parse_timestamp(m.get("timestamp") or m.get("date")),
            source_entity_id=src.id if src else None,
            target_entity_id=dst.id if dst else None,
            content=m.get("body") or m.get("message") or m.get("text"),
            app_name=(m.get("source") or m.get("app") or "sms"),
            media_path=media_path,
            raw_json=json.dumps(m, ensure_ascii=False),
        )

    # 3) Calls
    for c in data.calls:
        src = resolver.get(c.get("caller") or c.get("from"))
        dst = resolver.get(c.get("callee") or c.get("to"))
        resolver.flush()
        try:
            duration = int(c.get("duration") or 0)
        except (TypeError, ValueError):
            duration = 0
        add_record(
            record_type="call",
            timestamp=parse_timestamp(c.get("timestamp") or c.get("date")),
            source_entity_id=src.id if src else None,
            target_entity_id=dst.id if dst else None,
            direction=c.get("type") or c.get("direction"),
            duration=duration,
            app_name="phone",
            raw_json=json.dumps(c, ensure_ascii=False),
        )

    # 4) Locations
    for loc in data.locations:
        lat = loc.get("latitude", loc.get("lat"))
        lon = loc.get("longitude", loc.get("lon", loc.get("lng")))
        try:
            lat = float(lat) if lat is not None else None
            lon = float(lon) if lon is not None else None
        except (TypeError, ValueError):
            lat = lon = None
        add_record(
            record_type="location",
            timestamp=parse_timestamp(loc.get("timestamp") or loc.get("date")),
            latitude=lat, longitude=lon,
            content=loc.get("label") or loc.get("place"),
            app_name="gps",
            raw_json=json.dumps(loc, ensure_ascii=False),
        )

    # 5) Wifi
    for wf in data.wifi:
        add_record(
            record_type="wifi",
            timestamp=parse_timestamp(wf.get("timestamp") or wf.get("date")),
            content=wf.get("ssid"),
            app_name="wifi",
            raw_json=json.dumps(wf, ensure_ascii=False),
        )

    # 6) Browser history
    for b in data.browser:
        add_record(
            record_type="browser",
            timestamp=parse_timestamp(b.get("timestamp") or b.get("date") or b.get("visit_time")),
            content=b.get("url") or b.get("visited_url") or b.get("title"),
            app_name="browser",
            raw_json=json.dumps(b, ensure_ascii=False),
        )

    # 7) Media
    for md in data.media:
        add_record(
            record_type="media",
            content=md.get("filename"),
            app_name=md.get("file_type") or "media",
            media_path=md.get("file_path"),
            file_size=md.get("size") or 0,
            raw_json=json.dumps(md, ensure_ascii=False),
        )

    # 8) Events
    for ev in data.events:
        add_record(
            record_type="event",
            timestamp=parse_timestamp(ev.get("timestamp") or ev.get("date")),
            content=ev.get("detail") or ev.get("description") or json.dumps(ev, ensure_ascii=False),
            app_name=ev.get("type") or "event",
            raw_json=json.dumps(ev, ensure_ascii=False),
        )

    # 9) Incidents — labeled leads already present in the extraction. Stored as
    #    evidence records (type=incident); the anomaly engine can corroborate
    #    them later. These are source-provided labels, not our conclusions.
    for inc in data.incidents:
        related = inc.get("related_phones") or []
        ent = resolver.get(related[0]) if related else None
        resolver.flush()
        add_record(
            record_type="incident",
            timestamp=parse_timestamp(inc.get("timestamp") or inc.get("date")),
            source_entity_id=ent.id if ent else None,
            content=inc.get("detail") or inc.get("description"),
            app_name=inc.get("type") or "incident",
            raw_json=json.dumps(inc, ensure_ascii=False),
        )

    return counts
