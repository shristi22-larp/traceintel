"""Tests for the JSON, CSV and XML parsers and timestamp parsing."""
import json

from traceintel.parsers import parse_path
from traceintel.parsers.base import parse_timestamp


# ---- timestamps ----
def test_parse_timestamp_iso_and_z():
    assert parse_timestamp("2025-10-06T23:10:00").hour == 23
    assert parse_timestamp("2025-10-06T05:00:00Z").hour == 5
    assert parse_timestamp("not-a-date") is None
    assert parse_timestamp(None) is None


# ---- JSON ----
def test_json_category_dict(tmp_path):
    p = tmp_path / "e.json"
    p.write_text(json.dumps({
        "messages": [{"sender": "a", "receiver": "b", "body": "hi"}],
        "calls": [{"caller": "a", "callee": "b", "duration": 5}],
    }))
    d = parse_path(p)
    assert len(d.messages) == 1 and len(d.calls) == 1


def test_json_flat_list_classified(tmp_path):
    p = tmp_path / "e.json"
    p.write_text(json.dumps([
        {"sender": "a", "body": "hi"},               # -> message
        {"caller": "a", "callee": "b", "duration": 1},  # -> call
        {"latitude": 1.0, "longitude": 2.0},          # -> location
    ]))
    d = parse_path(p)
    assert len(d.messages) == 1
    assert len(d.calls) == 1
    assert len(d.locations) == 1


# ---- CSV ----
def test_csv_infers_calls(tmp_path):
    p = tmp_path / "c.csv"
    p.write_text("caller,callee,duration,timestamp\n+91,+92,30,2025-10-06T10:00:00\n")
    d = parse_path(p)
    assert len(d.calls) == 1
    assert d.calls[0]["caller"] == "+91"


# ---- XML ----
def test_xml_category_containers(tmp_path):
    p = tmp_path / "e.xml"
    p.write_text(
        "<ufdr>"
        "<messages><message><sender>a</sender><receiver>b</receiver>"
        "<body>hi there</body></message></messages>"
        "<calls><call caller='a' callee='b' duration='7'/></calls>"
        "</ufdr>")
    d = parse_path(p)
    assert len(d.messages) == 1
    assert d.messages[0]["body"] == "hi there"
    assert len(d.calls) == 1
    assert d.calls[0]["duration"] == "7"


def test_xml_rejects_doctype(tmp_path):
    p = tmp_path / "bad.xml"
    p.write_text('<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "boom">]><root/>')
    d = parse_path(p)
    assert d.total_records() == 0
    assert any("DTD" in w or "entity" in w.lower() for w in d.warnings)


def test_unsupported_extension_raises(tmp_path):
    p = tmp_path / "e.pdf"
    p.write_text("x")
    try:
        parse_path(p)
        assert False, "should have raised"
    except ValueError:
        pass
