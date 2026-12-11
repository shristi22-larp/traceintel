"""Tests for the grounded-retrieval query planner and record retrieval."""
from traceintel.services import retrieval
from .conftest import UNKNOWN


def test_time_window_plan_and_retrieve(seeded_case):
    r = retrieval.retrieve(seeded_case, "What happened between 10 PM and 4 AM?")
    assert r.plan.time.active()
    assert r.count > 0
    # Every returned record must fall in the night window.
    for rec in r.records:
        if rec["timestamp"]:
            hour = int(rec["timestamp"][11:13])
            assert hour >= 22 or hour <= 4


def test_unknown_numbers_intent(seeded_case):
    r = retrieval.retrieve(seeded_case, "Show all messages exchanged with unknown numbers")
    assert r.plan.only_unknown is True
    assert r.count > 0
    assert all(UNKNOWN in (str(rec["from"]), str(rec["to"])) for rec in r.records)


def test_keyword_retrieval(seeded_case):
    r = retrieval.retrieve(seeded_case, "Find messages that mention cash")
    assert r.count == 1
    assert "cash" in (r.records[0]["content"] or "").lower()


def test_no_evidence_returns_empty(seeded_case):
    r = retrieval.retrieve(seeded_case, "Find messages about unicorns on mars")
    assert r.count == 0


def test_type_filter(seeded_case):
    r = retrieval.retrieve(seeded_case, "show calls")
    assert "call" in r.plan.record_types
    assert all(rec["type"] == "call" for rec in r.records)
