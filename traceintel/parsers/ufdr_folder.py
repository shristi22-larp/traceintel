"""Parser for the folder-style UFDR extraction (the sample ``fake_ufdr`` layout).

Reads each known JSON file into the ParsedData categories. Unlike the original
reference code, this also ingests locations, wifi, incidents, message source and
attachments, and media — none of which the original pipeline used.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from .base import ParsedData

_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp")
_VIDEO_EXTS = (".mp4", ".avi", ".mov", ".mkv", ".wmv")


def _load_json(path: Path, warnings: list[str]):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None
    except Exception as e:  # noqa: BLE001
        warnings.append(f"Could not read {path.name}: {e}")
        return None


def parse_ufdr_folder(folder: str | Path) -> ParsedData:
    folder = Path(folder)
    data = ParsedData()
    w = data.warnings

    manifest = _load_json(folder / "ufdr_manifest.json", w)
    if isinstance(manifest, dict):
        data.manifest = manifest

    contacts = _load_json(folder / "contacts" / "contacts.json", w)
    if isinstance(contacts, list):
        data.contacts = contacts

    messages = _load_json(folder / "messages" / "messages.json", w)
    if isinstance(messages, list):
        data.messages = messages

    calls = _load_json(folder / "calls" / "call_log.json", w)
    if isinstance(calls, list):
        data.calls = calls

    locations = _load_json(folder / "system" / "location_log.json", w)
    if isinstance(locations, list):
        data.locations = locations

    wifi = _load_json(folder / "system" / "wifi_log.json", w)
    if isinstance(wifi, list):
        data.wifi = wifi

    browser = _load_json(folder / "system" / "browser_history.json", w)
    if isinstance(browser, list):
        data.browser = browser

    incidents = _load_json(folder / "incidents.json", w)
    if isinstance(incidents, list):
        data.incidents = incidents

    # Media: enumerate files on disk (do not rely on a manifest).
    media_dir = folder / "media"
    if media_dir.is_dir():
        for sub, kind, exts in (
            ("images", "image", _IMAGE_EXTS),
            ("videos", "video", _VIDEO_EXTS + (".txt",)),  # sample uses .txt stubs
        ):
            d = media_dir / sub
            if d.is_dir():
                for name in sorted(os.listdir(d)):
                    if name.lower().endswith(exts):
                        fp = d / name
                        data.media.append({
                            "filename": name,
                            "file_type": kind,
                            "file_path": str(fp),
                            "size": fp.stat().st_size if fp.exists() else 0,
                        })
    return data
