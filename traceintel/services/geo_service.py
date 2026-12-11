"""Location intelligence: the device's movement trail from GPS records."""
from __future__ import annotations

from sqlmodel import select

from ..db import get_session
from ..models import EvidenceRecord
from .anomaly_service import IMPLAUSIBLE_SPEED_KMH, _haversine_km


def movement_trail(case_id: int) -> dict:
    """Chronological GPS fixes plus per-leg distance/speed.

    Returns {"points": [...], "legs": [...], "total_km": float}. A leg is marked
    ``implausible`` with the same rule the anomaly engine uses, so the map and
    the findings never disagree.
    """
    with get_session() as s:
        recs = list(s.exec(select(EvidenceRecord).where(
            EvidenceRecord.case_id == case_id,
            EvidenceRecord.record_type == "location")).all())
    recs = sorted((r for r in recs if r.latitude is not None and r.longitude is not None
                   and r.timestamp is not None), key=lambda r: r.timestamp)

    points = [{"id": r.id, "seq": i + 1, "lat": r.latitude, "lon": r.longitude,
               "at": r.timestamp.strftime("%Y-%m-%d %H:%M"), "label": r.content or ""}
              for i, r in enumerate(recs)]

    legs, total = [], 0.0
    for a, b in zip(recs, recs[1:]):
        km = _haversine_km(a.latitude, a.longitude, b.latitude, b.longitude)
        hours = (b.timestamp - a.timestamp).total_seconds() / 3600.0
        speed = km / hours if hours > 0 else 0.0
        total += km
        legs.append({"from_id": a.id, "to_id": b.id,
                     "path": [[a.longitude, a.latitude], [b.longitude, b.latitude]],
                     "km": round(km, 3), "kmh": round(speed, 1),
                     "implausible": speed > IMPLAUSIBLE_SPEED_KMH and km > 5})
    return {"points": points, "legs": legs, "total_km": round(total, 2)}
