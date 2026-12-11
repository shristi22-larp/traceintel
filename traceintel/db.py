"""Database engine and session management.

A single SQLite database (``data/traceintel.db``) holds every case. All records
are scoped by ``case_id`` so cases stay isolated while sharing one store.
"""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlmodel import SQLModel, Session, create_engine

from .config import DATA_DIR, ensure_dirs

_engine = None
DB_PATH: Path = DATA_DIR / "traceintel.db"


def configure(db_path: str | Path) -> None:
    """Point the database at a different file and reset the engine.

    Used by the test suite to run against an isolated temporary database so it
    never touches the real ``data/traceintel.db``.
    """
    global _engine, DB_PATH
    _engine = None
    DB_PATH = Path(db_path)


def get_engine():
    global _engine
    if _engine is None:
        ensure_dirs()
        _engine = create_engine(
            f"sqlite:///{DB_PATH}",
            echo=False,
            connect_args={"check_same_thread": False},
        )
    return _engine


def init_db() -> None:
    """Create all tables. Safe to call repeatedly."""
    # Import models so they register on SQLModel.metadata before create_all.
    from . import models  # noqa: F401

    engine = get_engine()
    SQLModel.metadata.create_all(engine)


@contextmanager
def get_session() -> Iterator[Session]:
    engine = get_engine()
    # expire_on_commit=False lets callers keep using returned ORM objects after
    # the session closes (the UI reads their attributes outside this context).
    with Session(engine, expire_on_commit=False) as session:
        yield session
