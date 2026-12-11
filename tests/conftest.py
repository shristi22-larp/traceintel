"""Shared pytest fixtures: isolated database and a seeded sample dataset."""
from __future__ import annotations

import pytest

from traceintel import db
from traceintel.parsers.base import ParsedData
from traceintel.parsers.normalizer import normalize
from traceintel.services import case_service

OWNER = "+919999999999"
UNKNOWN = "+919700000000"


@pytest.fixture(autouse=True)
def isolated_db(tmp_path):
    """Point the DB at a fresh temporary file for every test."""
    db.configure(tmp_path / "test.db")
    db.init_db()
    yield


def build_parsed() -> ParsedData:
    """A small crafted dataset that exercises entities, time, and anomaly rules."""
    d = ParsedData()
    d.contacts = [{"name": "Alice", "phone": "+911111111111", "email": "a@x.com"}]

    msgs = []
    # 10 night-time messages from an UNKNOWN number across two days.
    night_times = [
        "2025-10-06T22:10:00", "2025-10-06T23:30:00", "2025-10-07T00:15:00",
        "2025-10-07T01:00:00", "2025-10-07T02:20:00", "2025-10-07T03:05:00",
        "2025-10-06T22:45:00", "2025-10-07T01:40:00", "2025-10-07T00:50:00",
        "2025-10-07T03:30:00",
    ]
    for i, ts in enumerate(night_times):
        body = "bring cash, no bank transfer" if i == 0 else f"night message {i}"
        msgs.append({"timestamp": ts, "sender": UNKNOWN, "receiver": OWNER,
                     "body": body, "source": "telegram"})
    # 3 daytime messages from a KNOWN contact.
    for i, ts in enumerate(["2025-10-06T10:00:00", "2025-10-06T12:30:00",
                            "2025-10-07T14:00:00"]):
        msgs.append({"timestamp": ts, "sender": "+911111111111", "receiver": OWNER,
                     "body": f"lunch plan {i}", "source": "sms"})
    d.messages = msgs

    d.calls = [
        {"timestamp": "2025-10-06T09:00:00", "caller": "+911111111111",
         "callee": OWNER, "duration": 60, "type": "incoming"},
        {"timestamp": "2025-10-07T23:50:00", "caller": UNKNOWN,
         "callee": OWNER, "duration": 30, "type": "outgoing"},
    ]
    d.locations = [
        {"timestamp": "2025-10-06T05:00:00", "latitude": 12.97, "longitude": 77.59},
        {"timestamp": "2025-10-06T06:00:00", "latitude": 12.98, "longitude": 77.60},
    ]
    d.incidents = [
        {"timestamp": "2025-10-06T03:20:00", "type": "suspicious_message",
         "detail": "flagged narcotics discussion", "related_phones": [UNKNOWN]},
    ]
    return d


@pytest.fixture
def seeded_case():
    """Create a case, normalize the crafted dataset into it, return its id."""
    case = case_service.create_case("TC-001", "Test Case")
    with db.get_session() as s:
        normalize(build_parsed(), s, case.id, owner_number=OWNER)
        s.commit()
    return case.id
