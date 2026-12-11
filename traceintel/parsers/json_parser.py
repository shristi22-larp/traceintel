"""Parser for a single JSON evidence file.

Accepts two common shapes:
  1. A category-keyed dict, e.g. {"messages": [...], "calls": [...]}. Keys are
     matched flexibly (message/messages/sms, call/calls/call_log, etc.).
  2. A flat list of records, where each record is classified by its fields
     (presence of body/sender -> message, caller/duration -> call, lat/lon ->
     location, name/phone -> contact, url -> browser).
"""
from __future__ import annotations

import json
from pathlib import Path

from .base import ParsedData

# Map many possible top-level keys to our canonical categories.
_KEY_ALIASES = {
    "contacts": "contacts", "contact": "contacts", "address_book": "contacts",
    "messages": "messages", "message": "messages", "sms": "messages", "chats": "messages",
    "calls": "calls", "call": "calls", "call_log": "calls", "call_logs": "calls",
    "locations": "locations", "location": "locations", "location_log": "locations",
    "gps": "locations",
    "wifi": "wifi", "wifi_log": "wifi", "networks": "wifi",
    "browser": "browser", "browser_history": "browser", "history": "browser",
    "urls": "browser",
    "media": "media", "media_files": "media", "files": "media",
    "events": "events", "device_events": "events", "system_events": "events",
    "incidents": "incidents",
}


def _classify_record(rec: dict) -> str:
    keys = {k.lower() for k in rec.keys()}
    if {"latitude", "longitude"} <= keys or {"lat", "lon"} <= keys or {"lat", "lng"} <= keys:
        return "locations"
    if "caller" in keys or "callee" in keys or ("duration" in keys and "body" not in keys):
        return "calls"
    if "body" in keys or "message" in keys or "sender" in keys or "text" in keys:
        return "messages"
    if "url" in keys or "visited_url" in keys:
        return "browser"
    if "ssid" in keys or "bssid" in keys:
        return "wifi"
    if ("name" in keys and "phone" in keys) or "address_book_id" in keys:
        return "contacts"
    return "events"


def parse_json_file(path: str | Path) -> ParsedData:
    path = Path(path)
    data = ParsedData()
    with open(path, "r", encoding="utf-8") as f:
        payload = json.load(f)

    if isinstance(payload, dict):
        matched = False
        for key, value in payload.items():
            canon = _KEY_ALIASES.get(str(key).lower())
            if canon and isinstance(value, list):
                getattr(data, canon).extend(value)
                matched = True
            elif str(key).lower() in {"manifest", "device", "metadata"} and isinstance(value, dict):
                data.manifest.update(value)
        if not matched:
            data.warnings.append(
                "JSON object had no recognized category keys "
                "(messages, calls, contacts, locations, ...)."
            )
    elif isinstance(payload, list):
        for rec in payload:
            if not isinstance(rec, dict):
                continue
            # Honor an explicit type field if present.
            rtype = str(rec.get("type", rec.get("record_type", ""))).lower()
            canon = _KEY_ALIASES.get(rtype) or _classify_record(rec)
            getattr(data, canon).append(rec)
    else:
        data.warnings.append("JSON root was neither an object nor a list.")

    return data
