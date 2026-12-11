"""Tests for the rule-based suspicious-activity engine."""
from traceintel.services import anomaly_service
from .conftest import UNKNOWN


def _titles(findings):
    return " || ".join(f.title for f in findings)


def test_detection_produces_expected_findings(seeded_case):
    findings = anomaly_service.run_detection(seeded_case)
    titles = _titles(findings)
    # Night-activity rule (>=5 night comms) must fire.
    assert "late-night" in titles.lower()
    # Unknown-contact frequency rule must flag the UNKNOWN number.
    assert UNKNOWN in titles
    # The source incident must be surfaced.
    assert "incident" in titles.lower()


def test_findings_have_evidence_and_risk(seeded_case):
    findings = anomaly_service.run_detection(seeded_case)
    assert findings
    for f in findings:
        assert f.risk_level in ("low", "medium", "high")
        assert f.detection_method
        # Every finding cites at least one supporting record.
        assert anomaly_service.finding_evidence_ids(f)


def test_detection_is_idempotent(seeded_case):
    first = anomaly_service.run_detection(seeded_case)
    second = anomaly_service.run_detection(seeded_case)
    # Re-running clears and recomputes — count stays stable, not doubled.
    assert len(first) == len(second)
    assert len(anomaly_service.list_findings(seeded_case)) == len(second)
