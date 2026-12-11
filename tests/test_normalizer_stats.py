"""Tests for normalization, entity resolution and dashboard statistics."""
from traceintel.services import stats_service
from .conftest import OWNER, UNKNOWN


def test_counts_and_entities(seeded_case):
    ov = stats_service.overview(seeded_case)
    assert ov["messages"] == 13          # 10 night + 3 day
    assert ov["calls"] == 2
    assert ov["contacts"] == 1
    assert ov["locations"] == 2
    assert ov["incidents"] == 1
    # entities: owner + Alice (known) + unknown number
    assert ov["entities"] == 3
    assert ov["unknown_entities"] == 1   # only the unknown number


def test_frequent_contacts_surfaces_unknown(seeded_case):
    freq = stats_service.frequent_contacts(seeded_case, limit=5)
    top = freq[0]
    # The unknown number has the most interactions (10 msgs + 1 call).
    assert top["phone"] == UNKNOWN
    assert top["known"] is False
    assert top["interactions"] >= 10


def test_owner_excluded_from_frequent(seeded_case):
    freq = stats_service.frequent_contacts(seeded_case, limit=10)
    assert all(f["phone"] != OWNER for f in freq)


def test_activity_by_hour(seeded_case):
    hours = stats_service.activity_by_hour(seeded_case)
    assert sum(hours.values()) > 0
    # Night hours should carry the bulk of the crafted traffic.
    night = sum(hours[h] for h in (22, 23, 0, 1, 2, 3))
    assert night >= 10
