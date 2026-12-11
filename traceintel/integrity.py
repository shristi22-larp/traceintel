"""Forensic integrity helpers: hashing and immutable original-evidence storage."""
from __future__ import annotations

import hashlib
import os
import platform
import shutil
import stat
from pathlib import Path


def sha256_bytes(data: bytes) -> str:
    """Return the hex SHA-256 of a bytes buffer."""
    h = hashlib.sha256()
    h.update(data)
    return h.hexdigest()


def sha256_file(path: str | Path, chunk_size: int = 1 << 20) -> str:
    """Return the hex SHA-256 of a file, read in chunks."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_folder(folder: str | Path) -> str:
    """Deterministic hash of a folder's contents (sorted relative paths + bytes).

    Used to fingerprint folder-style UFDR extractions. The hash is stable across
    machines because it sorts paths and uses POSIX separators.
    """
    folder = Path(folder)
    h = hashlib.sha256()
    files = sorted(
        (p for p in folder.rglob("*") if p.is_file()),
        key=lambda p: p.relative_to(folder).as_posix(),
    )
    for p in files:
        rel = p.relative_to(folder).as_posix()
        h.update(rel.encode("utf-8"))
        h.update(b"\0")
        h.update(sha256_file(p).encode("ascii"))
        h.update(b"\0")
    return h.hexdigest()


def make_readonly(path: str | Path) -> None:
    """Make a file or directory read-only (OS-level write protection).

    On Windows: sets the read-only attribute.
    On POSIX: removes write bits for user/group/other.
    Recurses into directories.
    """
    path = Path(path)
    if platform.system() == "Windows":
        # Windows: use attrib +R
        if path.is_dir():
            for p in path.rglob("*"):
                if p.is_file():
                    os.system(f'attrib +R "{p}"')
        else:
            os.system(f'attrib +R "{path}"')
    else:
        # POSIX: remove write permissions
        if path.is_dir():
            for p in path.rglob("*"):
                if p.is_file():
                    p.chmod(p.stat().st_mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))
        else:
            path.chmod(path.stat().st_mode & ~(stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))


def is_readonly(path: str | Path) -> bool:
    """Check if a file or directory is read-only."""
    path = Path(path)
    if platform.system() == "Windows":
        # On Windows, check the read-only attribute
        import subprocess
        result = subprocess.run(["attrib", str(path)], capture_output=True, text=True)
        return "R" in result.stdout
    else:
        # POSIX: check if any write bit is set
        mode = path.stat().st_mode
        return not (mode & (stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH))


def verify_readonly(path: str | Path) -> dict:
    """Verify read-only status of a file or directory tree.

    Returns dict with "all_readonly": bool, "violations": list of paths that are writable.
    """
    path = Path(path)
    violations = []
    if path.is_dir():
        for p in path.rglob("*"):
            if p.is_file() and not is_readonly(p):
                violations.append(str(p))
    else:
        if not is_readonly(path):
            violations.append(str(path))
    return {"all_readonly": len(violations) == 0, "violations": violations}


def preserve_original(src: str | Path, dest_dir: str | Path, filename: str) -> Path:
    """Copy an uploaded file into the case's immutable evidence store.

    Never modifies the source. Returns the stored path.
    """
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / filename
    shutil.copy2(src, dest)
    make_readonly(dest)
    return dest


def write_original(data: bytes, dest_dir: str | Path, filename: str) -> Path:
    """Write an uploaded byte buffer into the case's immutable evidence store."""
    dest_dir = Path(dest_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / filename
    with open(dest, "wb") as f:
        f.write(data)
    make_readonly(dest)
    return dest
