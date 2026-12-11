"""Lightweight audit trail for important investigation actions.

Chain of custody: each entry stores a SHA-256 hash of the previous entry
(case-scoped), creating a tamper-evident linked list. Verify with
verify_chain(case_id).
"""
from __future__ import annotations

import hashlib
import json
from typing import Optional

from sqlmodel import Session, select

from .models import AuditLog


def _hash_entry(entry: AuditLog) -> str:
    """Deterministic hash of an audit entry's immutable fields."""
    payload = {
        "id": entry.id,
        "case_id": entry.case_id,
        "action": entry.action,
        "detail": entry.detail,
        "actor": entry.actor,
        "timestamp": entry.timestamp.isoformat() if entry.timestamp else None,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def list_actions(session: Session, case_id: int) -> list[AuditLog]:
    """Every recorded action for a case, oldest first (the chain of custody)."""
    stmt = (select(AuditLog).where(AuditLog.case_id == case_id)
            .order_by(AuditLog.timestamp, AuditLog.id))
    return list(session.exec(stmt).all())


def verify_chain(session: Session, case_id: int) -> dict:
    """Verify the audit chain integrity for a case.

    Returns {"valid": bool, "broken_at": entry_id | None, "details": str}.
    """
    entries = list_actions(session, case_id)
    if not entries:
        return {"valid": True, "broken_at": None, "details": "Empty chain"}

    prev_hash = None
    for entry in entries:
        if entry.prev_hash != prev_hash:
            return {
                "valid": False,
                "broken_at": entry.id,
                "details": f"Hash mismatch at entry {entry.id}: expected {prev_hash}, got {entry.prev_hash}",
            }
        prev_hash = _hash_entry(entry)

    return {"valid": True, "broken_at": None, "details": f"Chain intact ({len(entries)} entries)"}


def log_action(
    session: Session,
    action: str,
    detail: Optional[str] = None,
    case_id: Optional[int] = None,
    actor: Optional[str] = None,
    commit: bool = True,
) -> AuditLog:
    """Record an action in the audit log. Caller controls commit.

    The entry's prev_hash links to the previous entry for this case,
    forming a tamper-evident chain of custody.
    """
    # Fetch the latest entry for this case to chain from
    prev_hash = None
    if case_id is not None:
        latest = session.exec(
            select(AuditLog)
            .where(AuditLog.case_id == case_id)
            .order_by(AuditLog.timestamp.desc(), AuditLog.id.desc())
        ).first()
        if latest:
            prev_hash = _hash_entry(latest)

    entry = AuditLog(
        case_id=case_id,
        action=action,
        detail=detail,
        actor=actor,
        prev_hash=prev_hash,
    )
    session.add(entry)
    if commit:
        session.commit()
        session.refresh(entry)
    return entry
