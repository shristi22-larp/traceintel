"""Suspicious Activity Detection page."""
from __future__ import annotations

import streamlit as st

from ...services import anomaly_service, stats_service
from .. import state, theme


def render() -> None:
    theme.page_header("Suspicious activity", "Transparent rules that flag patterns worth a closer look. These are leads, not proof.")
    cid = state.require_case()
    if cid is None:
        return

    st.markdown(
        "<div class='ti-panel ti-muted'>A rule-based engine flags patterns worth a closer "
        "look. Each finding shows its risk level, reason, detection method and the exact "
        "supporting evidence. <b>These are investigative leads, not proof of criminal "
        "conduct.</b></div>", unsafe_allow_html=True)
    st.write("")

    c1, c2 = st.columns([1, 3])
    with c1:
        run = st.button("Run detection", type="primary", icon=":material/play_arrow:")
    with c2:
        st.caption("Re-running recomputes findings from the current evidence.")

    if run:
        with st.spinner("Analyzing evidence for anomalies…"):
            case = state.active_case()
            anomaly_service.run_detection(
                cid, actor=case.investigator_name if case else None)
        st.success("Detection complete.")

    findings = anomaly_service.list_findings(cid)
    if not findings:
        st.info("No findings yet. Click **Run detection** to analyze this case's evidence.")
        return

    counts = {"high": 0, "medium": 0, "low": 0}
    for f in findings:
        counts[f.risk_level] = counts.get(f.risk_level, 0) + 1
    theme.metric_cards([
        ("Total findings", len(findings), None),
        ("High risk", counts["high"], None),
        ("Medium risk", counts["medium"], None),
        ("Low risk", counts["low"], None),
    ])
    st.write("")

    for f in findings:
        color = theme.RISK_COLORS.get(f.risk_level, theme.RISK_COLORS["unknown"])
        with st.container(border=True):
            st.markdown(
                f"{theme.risk_badge(f.risk_level)} &nbsp; **{f.title}**",
                unsafe_allow_html=True)
            st.markdown(f"<span class='ti-muted'>{f.reason}</span>", unsafe_allow_html=True)
            st.caption(f"Method: {f.detection_method}. Basis: {f.confidence}.")

            ids = anomaly_service.finding_evidence_ids(f)
            if ids:
                with st.expander(f"Supporting evidence ({len(ids)} record(s))"):
                    recs = stats_service.records_by_ids(cid, ids)
                    for r in recs[:50]:
                        head = f"**[R{r['id']}]** · {r['type']}"
                        if r.get("timestamp"):
                            head += f" · {r['timestamp']}"
                        if r.get("from") or r.get("to"):
                            head += f" · {r.get('from') or '?'} → {r.get('to') or 'owner'}"
                        st.markdown(head)
                        if r.get("content"):
                            st.caption(r["content"])
                    if len(ids) > 50:
                        st.caption(f"…and {len(ids) - 50} more.")
