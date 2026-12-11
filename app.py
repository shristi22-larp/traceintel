"""TRACEINTEL — AI-Powered Digital Forensics Intelligence Platform.

Streamlit entry point: theme (dark/light), sidebar navigation, case selector,
routing. Run with:  streamlit run app.py
"""
from __future__ import annotations

import streamlit as st

from traceintel import APP_TAGLINE
from traceintel.db import init_db
from traceintel.services import case_service
from traceintel.ui import theme, state
from traceintel.ui.background3d import render_background
from traceintel.ui.pages import (
    dashboard, cases, upload, explorer, settings as settings_page,
    ai as ai_page, timeline as timeline_page, anomaly as anomaly_page,
    graph as graph_page, reports as reports_page, geo as geo_page,
    audit as audit_page,
)

st.set_page_config(
    page_title="TRACEINTEL — Forensic Intelligence",
    page_icon=":material/radar:",
    layout="wide",
    initial_sidebar_state="expanded",
)

# One-time DB init per process.
if not st.session_state.get("_db_ready"):
    init_db()
    st.session_state["_db_ready"] = True

# Deep links: ?page=<route>&theme=dark|light open a page directly (handy for
# demos and documentation). Applied once per browser session, so they never
# override where the investigator navigates afterwards.
if not st.session_state.get("_deeplink_applied"):
    st.session_state["_deeplink_applied"] = True
    _page = st.query_params.get("page")
    if _page:
        st.session_state["nav"] = _page          # unknown keys fall back to Overview
    _mode = st.query_params.get("theme")
    if _mode in ("dark", "light") and _mode != theme.get_mode():
        theme.set_mode(_mode)
        st.rerun()   # the browser only receives the new native theme on the next run

# Keep Streamlit's own widgets in step with the chosen mode. If the config had
# to change, rerun once so the browser receives the new native theme.
if theme.sync_native_theme():
    st.rerun()
theme.inject_css()
render_background()  # full-page 3D layer, mounted once per browser tab

# (group, label, material icon, route key)
NAV = [
    ("Investigate", "Overview", "radar", "dashboard"),
    ("Investigate", "Investigations", "folder_open", "cases"),
    ("Investigate", "Evidence upload", "upload_file", "upload"),
    ("Investigate", "Evidence explorer", "manage_search", "explorer"),
    ("Analyse", "AI assistant", "forum", "ai"),
    ("Analyse", "Timeline", "timeline", "timeline"),
    ("Analyse", "Suspicious activity", "crisis_alert", "anomaly"),
    ("Analyse", "Entity network", "hub", "graph"),
    ("Analyse", "Geo intelligence", "map", "geo"),
    ("Report", "Reports", "description", "reports"),
    ("Report", "Chain of custody", "receipt_long", "audit"),
    ("Report", "Settings", "tune", "settings"),
]

ROUTES = {
    "dashboard": dashboard.render, "cases": cases.render, "upload": upload.render,
    "explorer": explorer.render, "ai": ai_page.render, "timeline": timeline_page.render,
    "anomaly": anomaly_page.render, "graph": graph_page.render, "geo": geo_page.render,
    "reports": reports_page.render, "audit": audit_page.render,
    "settings": settings_page.render,
}


def _sidebar() -> str:
    with st.sidebar:
        theme.brand()
        st.markdown(f'<p class="ti-tagline">{APP_TAGLINE}</p>', unsafe_allow_html=True)

        # Theme toggle.
        current = "Dark" if theme.get_mode() == "dark" else "Light"
        picked = st.segmented_control(
            "Appearance", ["Dark", "Light"], default=current, key="theme_picker",
            format_func=lambda m: f":material/{'dark_mode' if m == 'Dark' else 'light_mode'}: {m}",
            label_visibility="collapsed")
        if picked and picked != current:
            theme.set_mode(picked.lower())
            st.rerun()

        # Active case.
        all_cases = case_service.list_cases()
        if all_cases:
            options = [c.id for c in all_cases]
            labels = {c.id: f"{c.case_number}  {c.name}" for c in all_cases}
            active = state.active_case_id()
            if active not in options:
                active = options[0]
                state.set_active_case(active)
            chosen = st.selectbox("Active case", options, index=options.index(active),
                                  format_func=lambda i: labels[i])
            if chosen != state.active_case_id():
                state.set_active_case(chosen)
                st.rerun()
        else:
            st.info("No cases yet. Open Investigations to create one.")

        nav = st.session_state.setdefault("nav", "dashboard")
        group = None
        for g, label, icon, key in NAV:
            if g != group:
                st.markdown(f'<div class="ti-navgroup">{g}</div>', unsafe_allow_html=True)
                group = g
            if st.button(label, key=f"nav_{key}", icon=f":material/{icon}:",
                         width="stretch",
                         type="primary" if nav == key else "secondary"):
                st.session_state["nav"] = key
                st.rerun()

        st.markdown("<hr style='margin:14px 0 8px;opacity:.4'>", unsafe_allow_html=True)
        st.caption("Findings are investigative leads, not proof of criminal conduct. "
                   "AI output is interpretation, kept separate from source evidence.")
    return st.session_state["nav"]


def main() -> None:
    nav = _sidebar()
    ROUTES.get(nav, dashboard.render)()


if __name__ == "__main__":
    main()
