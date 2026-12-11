"""Rule-based suspicious-activity detection.

Each rule produces AnomalyFinding rows with a risk level, a plain-language
reason, the detection method, a confidence note, and the supporting evidence
record IDs. These are investigative LEADS — not proof of criminal conduct — and
are kept separate from any AI interpretation.

Running detection is idempotent: it clears this case's previous findings and
recomputes from the current records.
"""
from __future__ import annotations

import json
import math
import statistics
from collections import Counter, defaultdict
from typing import Optional

from sqlmodel import select, delete

from ..db import get_session
from ..models import EvidenceRecord, Entity, AnomalyFinding
from ..audit import log_action

# Tunable thresholds (documented so the team can adjust per dataset).
NIGHT_HOURS = {22, 23, 0, 1, 2, 3}          # 22:00–04:00
NIGHT_MIN_RECORDS = 5
UNKNOWN_FREQ_MEDIUM = 8
UNKNOWN_FREQ_HIGH = 20
SPIKE_SIGMA = 2.0
SPIKE_MIN_COUNT = 8
IMPLAUSIBLE_SPEED_KMH = 300.0               # faster than this between fixes = odd
EVIDENCE_CAP = 60


def _haversine_km(lat1, lon1, lat2, lon2) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def run_detection(case_id: int, actor: Optional[str] = None) -> list[AnomalyFinding]:
    """Clear and recompute findings for a case. Returns the saved findings."""
    with get_session() as s:
        records = list(s.exec(select(EvidenceRecord).where(
            EvidenceRecord.case_id == case_id)).all())
        entities = {e.id: e for e in s.exec(select(Entity).where(
            Entity.case_id == case_id)).all()}

        findings: list[AnomalyFinding] = []
        findings += _rule_night_activity(case_id, records)
        findings += _rule_unknown_frequency(case_id, records, entities)
        findings += _rule_comm_spikes(case_id, records)
        findings += _rule_incidents(case_id, records)
        findings += _rule_location_jumps(case_id, records)

        # Replace prior findings for this case.
        s.exec(delete(AnomalyFinding).where(AnomalyFinding.case_id == case_id))
        for f in findings:
            s.add(f)
        s.commit()
        for f in findings:
            s.refresh(f)
        log_action(s, "anomaly_detection_run",
                   detail=f"{len(findings)} finding(s)", case_id=case_id, actor=actor)
        # Sort by severity for display.
        order = {"high": 0, "medium": 1, "low": 2}
        findings.sort(key=lambda f: order.get(f.risk_level, 3))
        return findings


def list_findings(case_id: int) -> list[AnomalyFinding]:
    with get_session() as s:
        items = list(s.exec(select(AnomalyFinding).where(
            AnomalyFinding.case_id == case_id)).all())
    order = {"high": 0, "medium": 1, "low": 2}
    items.sort(key=lambda f: order.get(f.risk_level, 3))
    return items


def _label(entities, eid):
    e = entities.get(eid)
    return (e.display_name or e.phone_number) if e else None


# --- Rules ------------------------------------------------------------------

def _rule_night_activity(case_id, records) -> list[AnomalyFinding]:
    comm = [r for r in records if r.record_type in ("message", "call")
            and r.timestamp is not None and r.timestamp.hour in NIGHT_HOURS]
    if len(comm) < NIGHT_MIN_RECORDS:
        return []
    ids = [r.id for r in sorted(comm, key=lambda r: r.timestamp)][:EVIDENCE_CAP]
    total = len(comm)
    return [AnomalyFinding(
        case_id=case_id,
        title="Unusual late-night communication activity",
        risk_level="high" if total >= 25 else "medium",
        reason=f"{total} calls/messages occurred during 22:00–04:00, an unusual "
               "window for routine communication.",
        detection_method="Odd-hours rule (22:00–04:00)",
        confidence=f"{total} records in the night window",
        evidence_record_ids=json.dumps(ids),
    )]


def _rule_unknown_frequency(case_id, records, entities) -> list[AnomalyFinding]:
    unknown_ids = {e.id for e in entities.values()
                   if not e.is_known and not e.is_owner}
    traffic = defaultdict(list)
    for r in records:
        if r.record_type not in ("message", "call"):
            continue
        for eid in (r.source_entity_id, r.target_entity_id):
            if eid in unknown_ids:
                traffic[eid].append(r)
    out = []
    for eid, recs in traffic.items():
        n = len(recs)
        if n < UNKNOWN_FREQ_MEDIUM:
            continue
        phone = _label(entities, eid) or f"Entity {eid}"
        ids = [r.id for r in sorted(recs, key=lambda r: (r.timestamp is None,
                                                         r.timestamp))][:EVIDENCE_CAP]
        out.append(AnomalyFinding(
            case_id=case_id,
            title=f"Frequent contact with unknown number {phone}",
            risk_level="high" if n >= UNKNOWN_FREQ_HIGH else "medium",
            reason=f"{n} calls/messages involve {phone}, which is not in the device "
                   "contact list. Repeated contact with an unsaved number can indicate "
                   "a deliberately unlogged relationship.",
            detection_method="Unknown-contact frequency rule",
            confidence=f"{n} interactions",
            evidence_record_ids=json.dumps(ids),
        ))
    return out


def _rule_comm_spikes(case_id, records) -> list[AnomalyFinding]:
    comm = [r for r in records if r.record_type in ("message", "call")
            and r.timestamp is not None]
    by_day = Counter(r.timestamp.date() for r in comm)
    if len(by_day) < 4:
        return []
    counts = list(by_day.values())
    mean = statistics.mean(counts)
    sd = statistics.pstdev(counts) or 0.0
    threshold = mean + SPIKE_SIGMA * sd
    out = []
    for day, n in sorted(by_day.items()):
        if n >= SPIKE_MIN_COUNT and n > threshold and sd > 0:
            ids = [r.id for r in comm if r.timestamp.date() == day][:EVIDENCE_CAP]
            out.append(AnomalyFinding(
                case_id=case_id,
                title=f"Communication spike on {day}",
                risk_level="medium",
                reason=f"{n} calls/messages on {day}, well above the case average of "
                       f"{mean:.1f}/day (±{sd:.1f}). Sudden spikes can mark a coordinated "
                       "event.",
                detection_method=f"Statistical spike rule (>{SPIKE_SIGMA}σ)",
                confidence=f"{n} vs mean {mean:.1f}",
                evidence_record_ids=json.dumps(ids),
            ))
    return out


def _rule_incidents(case_id, records) -> list[AnomalyFinding]:
    out = []
    for r in records:
        if r.record_type != "incident":
            continue
        detail = (r.content or "flagged incident").strip()
        out.append(AnomalyFinding(
            case_id=case_id,
            title=f"Source-flagged incident: {detail[:60]}" + ("…" if len(detail) > 60 else ""),
            risk_level="high",
            reason=f"The extraction contains a pre-labeled incident: “{detail[:200]}”. "
                   "Corroborate against the related communications.",
            detection_method="Source incident label (from extraction)",
            confidence="present in source manifest",
            evidence_record_ids=json.dumps([r.id]),
        ))
    return out


def _rule_location_jumps(case_id, records) -> list[AnomalyFinding]:
    locs = sorted([r for r in records if r.record_type == "location"
                   and r.timestamp is not None and r.latitude is not None],
                  key=lambda r: r.timestamp)
    out = []
    for a, b in zip(locs, locs[1:]):
        dt_h = (b.timestamp - a.timestamp).total_seconds() / 3600.0
        if dt_h <= 0:
            continue
        dist = _haversine_km(a.latitude, a.longitude, b.latitude, b.longitude)
        speed = dist / dt_h
        if speed > IMPLAUSIBLE_SPEED_KMH and dist > 5:
            out.append(AnomalyFinding(
                case_id=case_id,
                title=f"Rapid location change (~{dist:.0f} km in {dt_h*60:.0f} min)",
                risk_level="medium",
                reason=f"Device moved ~{dist:.0f} km between {a.timestamp} and "
                       f"{b.timestamp} (~{speed:.0f} km/h), faster than normal ground "
                       "travel — possible spoofing or a data gap.",
                detection_method="Implausible-speed location rule",
                confidence=f"~{speed:.0f} km/h",
                evidence_record_ids=json.dumps([a.id, b.id]),
            ))
    return out


def finding_evidence_ids(finding: AnomalyFinding) -> list[int]:
    try:
        return json.loads(finding.evidence_record_ids) if finding.evidence_record_ids else []
    except (ValueError, TypeError):
        return []
