"""Parser for a single XML evidence file.

Supports two common shapes:
  1. Category containers:  <messages><message>...</message>...</messages>
     (tags matched flexibly: message/messages/sms, call/calls/call_log, etc.)
  2. A flat list of record elements under the root, each classified by its tag
     name or its fields.

Each record element is flattened to a dict: attributes and child-element texts
become fields (keys lower-cased to match the normalizer). A repeated child tag,
or a nested container such as <attachments><attachment/>…</attachments>, becomes
a list.

Security: forensic XML is untrusted input. We reject documents containing a DTD
(<!DOCTYPE) or entity declarations (<!ENTITY) to avoid entity-expansion
("billion laughs") attacks, and ElementTree does not resolve external entities.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

from .base import ParsedData
from .json_parser import _KEY_ALIASES, _classify_record


def _localname(tag: str) -> str:
    """Strip an XML namespace, e.g. '{urn:x}message' -> 'message'."""
    if isinstance(tag, str) and tag.startswith("{"):
        return tag.split("}", 1)[1]
    return tag or ""


def _is_container(child: ET.Element) -> bool:
    """A container holds homogeneous record elements (same tag) whose tag names a
    known category (e.g. <messages><message/>…). A record instead holds mixed
    field elements (e.g. <message><sender/><body/>), so it is not a container.
    """
    kids = list(child)
    if not kids:
        return False
    tags = {_localname(k.tag).lower() for k in kids}
    return len(tags) == 1 and next(iter(tags)) in _KEY_ALIASES


def _el_to_record(el: ET.Element) -> dict:
    rec: dict = {}
    for k, v in el.attrib.items():
        rec[_localname(k).lower()] = v
    for child in el:
        key = _localname(child.tag).lower()
        if len(child):  # nested container -> list of inner texts
            rec[key] = [(c.text or "").strip() for c in child]
        else:
            text = (child.text or "").strip()
            if key in rec:
                if isinstance(rec[key], list):
                    rec[key].append(text)
                else:
                    rec[key] = [rec[key], text]
            else:
                rec[key] = text
    return rec


def parse_xml_file(path: str | Path) -> ParsedData:
    path = Path(path)
    data = ParsedData()

    raw = path.read_text(encoding="utf-8", errors="replace")
    lowered = raw.lower()
    if "<!doctype" in lowered or "<!entity" in lowered:
        data.warnings.append(
            "XML contains a DTD or entity declaration; rejected for safety "
            "(possible entity-expansion attack). Remove the DOCTYPE/ENTITY and retry.")
        return data

    try:
        root = ET.fromstring(raw)
    except ET.ParseError as e:
        data.warnings.append(f"Malformed XML: {e}")
        return data

    matched = False
    for child in root:
        canon = _KEY_ALIASES.get(_localname(child.tag).lower())
        if canon and _is_container(child):
            # A category container: its children are homogeneous record elements
            # (e.g. <calls><call/><call/></calls>), attribute- or element-style.
            for rec_el in child:
                getattr(data, canon).append(_el_to_record(rec_el))
            matched = True
        elif canon:
            # A single record element whose own tag names its category
            # (the flat form: <message>…</message> directly under the root).
            getattr(data, canon).append(_el_to_record(child))
            matched = True
        else:
            # Unknown tag: classify the flattened record by its fields.
            rec = _el_to_record(child)
            if rec:
                target = _classify_record(rec)
                getattr(data, target).append(rec)
                matched = True

    if not matched:
        data.warnings.append(
            "No recognizable records found in XML (expected message/call/contact/"
            "location/… elements).")
    return data
