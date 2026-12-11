"""Settings page — configuration status and integrity info (read-only)."""
from __future__ import annotations

import streamlit as st

from ... import __version__
from ...config import settings
from ...db import DB_PATH
from .. import theme


def render() -> None:
    theme.page_header("Settings", "AI configuration, storage and integrity details.")

    theme.section("AI configuration")
    if settings.ai_configured:
        st.success("Gemini API key detected and AI is enabled.")
    elif not settings.ai_enabled:
        st.warning("AI is disabled (TRACEINTEL_AI_ENABLED=false). The AI Assistant is off; "
                   "all local features still work.")
    else:
        st.warning("No Gemini API key found. Set `GEMINI_API_KEY` in a `.env` file at the "
                   "project root to enable the AI Investigation Assistant.")
    st.markdown(
        f"""
        <div class='ti-panel'>
        <b>Model:</b> <code>{settings.model}</code><br>
        <b>AI enabled:</b> {settings.ai_enabled}<br>
        <b>Max upload size:</b> {settings.max_upload_mb} MB<br>
        <b>Key source:</b> environment / <code>.env</code> (never committed)
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.caption("Keys are read from the environment or a `.env` file and are never written "
               "to the database, logs, or sent anywhere except the Gemini API.")

    theme.section("Storage & integrity")
    st.markdown(
        f"""
        <div class='ti-panel'>
        <b>Database:</b> <code>{DB_PATH}</code><br>
        <b>Original evidence:</b> preserved per-case under <code>data/cases/case_&lt;id&gt;/originals/</code><br>
        <b>Integrity:</b> SHA-256 computed on every upload before parsing<br>
        <b>App version:</b> {__version__}
        </div>
        """,
        unsafe_allow_html=True,
    )
