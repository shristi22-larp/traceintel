"""Tests for integrity verification, heatmap, geo trail, viewport data, audit
trail and 3D-graph label escaping."""
import json
from pathlib import Path

import pytest

from traceintel import db
from traceintel.audit import list_actions
from traceintel.parsers.base import ParsedData
from traceintel.parsers.normalizer import normalize
from traceintel.services import (case_service, evidence_service, geo_service,
                                  graph_service, stats_service)
from .conftest import OWNER, UNKNOWN


@pytest.fixture
def ingested(tmp_path, monkeypatch):
    """A case with one ingested JSON file, originals stored under tmp_path."""
    monkeypatch.setattr(evidence_service, "CASES_DIR", tmp_path / "cases")
    case = case_service.create_case("TC-INT", "Integrity case")
    payload = json.dumps({"messages": [
        {"timestamp": "2025-10-06T10:00:00", "sender": "+911", "receiver": OWNER,
         "body": "hello"}]}).encode()
    ev = evidence_service.ingest_bytes(case.id, "ev.json", payload)
    return case.id, Path(ev.storage_path)


def test_integrity_verified(ingested):
    cid, _ = ingested
    res = evidence_service.verify_integrity(cid)
    assert [r["status"] for r in res] == ["verified"]
    assert res[0]["current"] == res[0]["recorded"]


def test_integrity_detects_tampering(ingested):
    cid, stored = ingested
    stored.write_bytes(stored.read_bytes() + b" ")   # one byte changed
    assert evidence_service.verify_integrity(cid)[0]["status"] == "mismatch"


def test_integrity_detects_missing_original(ingested):
    cid, stored = ingested
    stored.unlink()
    assert evidence_service.verify_integrity(cid)[0]["status"] == "missing"


def test_audit_trail_records_actions(ingested):
    cid, _ = ingested
    evidence_service.verify_integrity(cid)
    with db.get_session() as s:
        actions = [a.action for a in list_actions(s, cid)]
    assert actions[0] == "case_created"
    assert "evidence_ingested" in actions and actions[-1] == "integrity_verified"


def test_activity_heatmap(seeded_case):
    grid = stats_service.activity_heatmap(seeded_case)
    assert len(grid) == 7 and all(len(row) == 24 for row in grid)
    assert sum(map(sum, grid)) == 15            # 13 messages + 2 calls
    night = sum(row[h] for row in grid for h in (22, 23, 0, 1, 2, 3))
    assert night >= 10


def test_viewport_data_flags_unknown_and_intercepts(seeded_case):
    vd = stats_service.viewport_data(seeded_case)
    assert vd["owner"] == OWNER
    flagged = [o for o in vd["orbit"] if o["flagged"]]
    assert [o["phone"] for o in flagged] == [UNKNOWN]
    assert any("bring cash" in m["text"] for m in vd["intercepts"])


def test_geo_trail_normal_movement(seeded_case):
    trail = geo_service.movement_trail(seeded_case)
    assert [p["seq"] for p in trail["points"]] == [1, 2]
    assert len(trail["legs"]) == 1 and not trail["legs"][0]["implausible"]
    assert trail["total_km"] > 0


def test_geo_trail_flags_impossible_jump():
    case = case_service.create_case("TC-GEO", "Geo case")
    d = ParsedData()
    d.locations = [  # Bengaluru -> Delhi (~1,700 km) in 30 minutes
        {"timestamp": "2025-10-06T05:00:00", "latitude": 12.97, "longitude": 77.59},
        {"timestamp": "2025-10-06T05:30:00", "latitude": 28.61, "longitude": 77.21},
    ]
    with db.get_session() as s:
        normalize(d, s, case.id, owner_number=OWNER)
        s.commit()
    leg = geo_service.movement_trail(case.id)["legs"][0]
    assert leg["implausible"] and leg["kmh"] > 1000


def test_force_graph_escapes_labels():
    case = case_service.create_case("TC-XSS", "Escaping case")
    d = ParsedData()
    d.contacts = [{"name": "<img src=x onerror=alert(1)>", "phone": "+912"}]
    d.messages = [{"timestamp": "2025-10-06T10:00:00", "sender": "+912",
                   "receiver": OWNER, "body": "hi"}]
    with db.get_session() as s:
        normalize(d, s, case.id, owner_number=OWNER)
        s.commit()
    G, _ = graph_service.build_graph(case.id)
    labels = [n["label"] for n in graph_service.to_force_graph_data(G)["nodes"]]
    assert any("&lt;img" in l for l in labels)
    assert not any("<img" in l for l in labels)
