"""Session-state helpers for the active case and navigation."""
from __future__ import annotations

import streamlit as st

from ..services import case_service


def active_case_id() -> int | None:
    return st.session_state.get("active_case_id")


def set_active_case(case_id: int | None) -> None:
    st.session_state["active_case_id"] = case_id


def active_case():
    cid = active_case_id()
    return case_service.get_case(cid) if cid else None


def require_case() -> int | None:
    """Return active case id, or render a prompt and return None."""
    cid = active_case_id()
    if cid is None:
        st.info("Select or create a case first (see **Investigations** in the sidebar).")
        return None
    return cid
