"""Evidence ingestion: validate, hash, preserve original, parse, normalize.

This is the heart of the forensic pipeline. The original upload is always hashed
(SHA-256) and preserved untouched before any parsing happens.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from sqlmodel import select

from ..config import CASES_DIR, settings
from ..db import get_session
from ..audit import log_action
from ..integrity import sha256_file, sha256_folder, preserve_original, write_original, verify_readonly
from ..models import EvidenceFile, EvidenceRecord, Entity
from ..parsers import parse_path
from ..parsers.normalizer import normalize

SUPPORTED_SUFFIXES = {".json", ".csv", ".tsv", ".xml"}


class IngestError(Exception):
    pass


def case_evidence_dir(case_id: int) -> Path:
    d = CASES_DIR / f"case_{case_id}" / "originals"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _owner_for(data_manifest: dict) -> Optional[str]:
    """Pick the device-owner identifier from a manifest if present."""
    for key in ("owner_number", "device_owner_number", "owner_phone"):
        if data_manifest.get(key):
            return str(data_manifest[key])
    # Fall back to the sample dataset's known owner number.
    return settings.sample_owner_number


def ingest_bytes(
    case_id: int,
    filename: str,
    data: bytes,
    actor: Optional[str] = None,
) -> EvidenceFile:
    """Ingest an uploaded file (bytes). Returns the EvidenceFile row."""
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise IngestError(
            f"Unsupported file type '{suffix or filename}'. "
            "Supported: .json, .csv, .tsv, .xml, or a folder-style UFDR extraction "
            "(use 'Load sample dataset')."
        )
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise IngestError(
            f"File is {len(data)/1_048_576:.1f} MB, over the "
            f"{settings.max_upload_mb} MB limit."
        )

    sha = __import__("hashlib").sha256(data).hexdigest()
    stored = write_original(data, case_evidence_dir(case_id), filename)
    return _finish_ingest(case_id, filename, suffix.lstrip("."), sha,
                          len(data), stored, actor)


def ingest_path(
    case_id: int,
    path: str | Path,
    actor: Optional[str] = None,
    copy_original: bool = True,
) -> EvidenceFile:
    """Ingest a file or folder already on disk (e.g. the sample dataset)."""
    path = Path(path)
    if path.is_dir():
        sha = sha256_folder(path)
        file_type = "ufdr_folder"
        size = sum(p.stat().st_size for p in path.rglob("*") if p.is_file())
        stored = str(path)  # sample folder is treated as the preserved original
    else:
        if path.suffix.lower() not in SUPPORTED_SUFFIXES:
            raise IngestError(f"Unsupported file type '{path.suffix}'.")
        sha = sha256_file(path)
        file_type = path.suffix.lower().lstrip(".")
        size = path.stat().st_size
        if copy_original:
            stored = str(preserve_original(path, case_evidence_dir(case_id), path.name))
        else:
            stored = str(path)
    return _finish_ingest(case_id, path.name, file_type, sha, size, Path(stored), actor,
                          parse_source=path)


def _finish_ingest(
    case_id: int,
    filename: str,
    file_type: str,
    sha: str,
    size: int,
    stored_path: Path,
    actor: Optional[str],
    parse_source: Optional[Path] = None,
) -> EvidenceFile:
    with get_session() as s:
        ev = EvidenceFile(
            case_id=case_id, filename=filename, file_type=file_type,
            sha256_hash=sha, file_size=size, storage_path=str(stored_path),
            parse_status="pending",
        )
        s.add(ev)
        s.commit()
        s.refresh(ev)

        source = parse_source if parse_source is not None else stored_path
        try:
            parsed = parse_path(source)
            owner = _owner_for(parsed.manifest)
            counts = normalize(parsed, s, case_id, evidence_file_id=ev.id,
                               owner_number=owner)
            ev.record_count = sum(counts.values())
            ev.parse_status = "partial" if parsed.warnings else "parsed"
            ev.notes = json.dumps({
                "categories": parsed.categories_present(),
                "warnings": parsed.warnings,
            }, ensure_ascii=False)
            s.add(ev)
            s.commit()
            s.refresh(ev)
            log_action(s, "evidence_ingested",
                       detail=f"{filename} ({ev.record_count} records, sha256={sha[:12]}…)",
                       case_id=case_id, actor=actor)
        except Exception as e:  # noqa: BLE001 — record failure, don't fake success
            ev.parse_status = "failed"
            ev.notes = f"Parse error: {e}"
            s.add(ev)
            s.commit()
            s.refresh(ev)
            log_action(s, "evidence_ingest_failed", detail=f"{filename}: {e}",
                       case_id=case_id, actor=actor)
            raise IngestError(f"Parsing failed for {filename}: {e}") from e
        return ev


def verify_integrity(case_id: int, actor: Optional[str] = None) -> list[dict]:
    """Re-hash every preserved original and compare with the recorded SHA-256.

    Status per file: "verified" (hash matches), "mismatch" (contents changed
    since ingestion) or "missing" (the preserved original can't be found).
    Also verifies OS-level write protection (read-only enforcement).
    The check itself is written to the audit trail.
    """
    results = []
    for ev in list_evidence_files(case_id):
        path = Path(ev.storage_path) if ev.storage_path else None
        if path is None or not path.exists():
            status, current = "missing", None
            ro_check = {"all_readonly": False, "violations": ["missing"]}
        else:
            current = sha256_folder(path) if path.is_dir() else sha256_file(path)
            hash_ok = current == ev.sha256_hash
            ro_check = verify_readonly(path)
            if hash_ok and ro_check["all_readonly"]:
                status = "verified"
            elif not hash_ok:
                status = "mismatch"
            else:
                status = "writable"  # hash OK but not write-protected
        results.append({
            "file": ev.filename,
            "recorded": ev.sha256_hash,
            "current": current,
            "status": status,
            "readonly": ro_check["all_readonly"],
            "violations": ro_check["violations"],
        })
    ok = sum(1 for r in results if r["status"] == "verified")
    with get_session() as s:
        log_action(s, "integrity_verified",
                   detail=f"{ok}/{len(results)} file(s) verified", case_id=case_id,
                   actor=actor)
    return results


def list_evidence_files(case_id: int) -> list[EvidenceFile]:
    with get_session() as s:
        stmt = select(EvidenceFile).where(EvidenceFile.case_id == case_id)
        return list(s.exec(stmt.order_by(EvidenceFile.upload_time.desc())).all())


def load_sample_dataset(case_id: int, actor: Optional[str] = None) -> EvidenceFile:
    """Convenience: ingest the bundled fake_ufdr sample extraction."""
    sample = settings_sample_path()
    if not sample.exists():
        raise IngestError(f"Sample dataset not found at {sample}")
    return ingest_path(case_id, sample, actor=actor, copy_original=False)


def settings_sample_path() -> Path:
    from ..config import SAMPLE_DIR
    return SAMPLE_DIR / "fake_ufdr"
