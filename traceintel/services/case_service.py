"""Case management: create, list, fetch, update status."""
from __future__ import annotations

from datetime import date
from typing import Optional

from sqlmodel import select

from ..db import get_session
from ..audit import log_action
from ..models import Case, EvidenceFile, EvidenceRecord, Entity, AnomalyFinding


def create_case(
    case_number: str,
    name: str,
    description: Optional[str] = None,
    investigator_name: Optional[str] = None,
    investigator_id: Optional[str] = None,
    investigation_date: Optional[date] = None,
) -> Case:
    with get_session() as s:
        case = Case(
            case_number=case_number.strip(),
            name=name.strip(),
            description=(description or "").strip() or None,
            investigator_name=(investigator_name or "").strip() or None,
            investigator_id=(investigator_id or "").strip() or None,
            investigation_date=investigation_date,
        )
        s.add(case)
        s.commit()
        s.refresh(case)
        log_action(s, "case_created",
                   detail=f"Case {case.case_number}: {case.name}", case_id=case.id,
                   actor=investigator_name)
        return case


def list_cases() -> list[Case]:
    with get_session() as s:
        return list(s.exec(select(Case).order_by(Case.created_at.desc())).all())


def get_case(case_id: int) -> Optional[Case]:
    with get_session() as s:
        return s.get(Case, case_id)


def case_number_exists(case_number: str) -> bool:
    with get_session() as s:
        stmt = select(Case).where(Case.case_number == case_number.strip())
        return s.exec(stmt).first() is not None


def set_status(case_id: int, status: str) -> None:
    with get_session() as s:
        case = s.get(Case, case_id)
        if case:
            case.status = status
            s.add(case)
            s.commit()
            log_action(s, "case_status_changed", detail=status, case_id=case_id)


def case_summary(case_id: int) -> dict:
    """Lightweight counts for case cards/lists."""
    with get_session() as s:
        def count(model, *where):
            stmt = select(model).where(model.case_id == case_id, *where)
            return len(s.exec(stmt).all())

        return {
            "evidence_files": count(EvidenceFile),
            "records": count(EvidenceRecord),
            "entities": count(Entity),
            "findings": count(AnomalyFinding),
        }
