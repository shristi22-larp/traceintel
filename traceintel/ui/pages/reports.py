"""Investigation Report page — generate a downloadable PDF."""
from __future__ import annotations

from datetime import datetime

import streamlit as st

from ...services import report_service, anomaly_service, ai_service
from .. import state, theme


def render() -> None:
    theme.page_header("Reports", "Generate a court-ready PDF with integrity details, findings and methodology.")
    cid = state.require_case()
    if cid is None:
        return

    case = state.active_case()
    st.caption(f"Active case: **{case.case_number} — {case.name}**")

    st.markdown(
        "<div class='ti-panel ti-muted'>Generates a professional PDF containing case "
        "details, SHA-256 integrity, statistics, frequent contacts, timeline highlights, "
        "suspicious-activity findings, entity relationships, an optional AI summary, and "
        "methodology. Facts are kept separate from AI interpretation.</div>",
        unsafe_allow_html=True)
    st.write("")

    findings = anomaly_service.list_findings(cid)
    if not findings:
        st.warning("No suspicious-activity findings yet. The report will note this — "
                   "run detection on the **Suspicious Activity** page to include findings.")

    c1, c2 = st.columns([2, 1])
    with c1:
        ai_ok = ai_service.ai_available()
        include_ai = st.checkbox(
            "Include AI investigation summary", value=ai_ok, disabled=not ai_ok,
            help=None if ai_ok else "Requires a Gemini API key in .env.")
        if not ai_ok:
            st.caption("AI summary unavailable (no API key) — the report notes this and "
                       "remains fully factual.")
    with c2:
        st.write("")

    if st.button("Generate PDF report", type="primary", icon=":material/picture_as_pdf:"):
        try:
            with st.spinner("Building investigation report…"):
                pdf = report_service.generate_report(cid, include_ai=include_ai)
            st.session_state["report_pdf"] = pdf
            st.session_state["report_name"] = (
                f"TRACEINTEL_{case.case_number}_"
                f"{datetime.now():%Y%m%d_%H%M}.pdf")
            st.success(f"Report generated ({len(pdf)/1024:.0f} KB).")
        except Exception as e:  # noqa: BLE001
            st.error(f"Report generation failed: {e}")

    if st.session_state.get("report_pdf"):
        st.download_button(
            "Download PDF", data=st.session_state["report_pdf"], icon=":material/download:",
            file_name=st.session_state.get("report_name", "traceintel_report.pdf"),
            mime="application/pdf", type="primary")
