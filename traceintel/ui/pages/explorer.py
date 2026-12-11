"""Evidence Explorer page — searchable, filterable, sortable record tables."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ...services import stats_service
from .. import state, theme

_TYPE_LABELS = {
    "message": "Messages", "call": "Calls", "contact": "Contacts",
    "location": "Locations", "browser": "Browser", "wifi": "WiFi",
    "media": "Media", "event": "Events", "incident": "Incidents",
}


def render() -> None:
    theme.page_header("Evidence explorer", "Search, filter and inspect every record, including its original source.")
    cid = state.require_case()
    if cid is None:
        return

    all_rows = stats_service.records_as_dicts(cid)
    if not all_rows:
        st.info("No evidence to explore yet. Ingest data in **Evidence Upload**.")
        return

    present_types = sorted({r["type"] for r in all_rows},
                           key=lambda t: list(_TYPE_LABELS).index(t)
                           if t in _TYPE_LABELS else 99)

    c1, c2, c3 = st.columns([2, 2, 1.3])
    with c1:
        chosen = st.selectbox(
            "Category",
            options=["(all)"] + present_types,
            format_func=lambda t: "All records" if t == "(all)" else _TYPE_LABELS.get(t, t),
        )
    with c2:
        query = st.text_input("Search", placeholder="name, number, keyword, app…")
    with c3:
        risk = st.selectbox("Risk", ["(any)", "high", "medium", "low", "unknown"])

    rows = all_rows if chosen == "(all)" else [r for r in all_rows if r["type"] == chosen]

    if risk != "(any)":
        rows = [r for r in rows if (r["risk_level"] or "unknown") == risk]

    if query:
        q = query.lower()
        def match(r):
            return any(q in str(r.get(k) or "").lower()
                       for k in ("from", "to", "content", "app", "direction"))
        rows = [r for r in rows if match(r)]

    # Date-range filter (only when timestamps exist).
    dated = [r for r in rows if r["timestamp"] is not None]
    if dated:
        mn = min(r["timestamp"] for r in dated).date()
        mx = max(r["timestamp"] for r in dated).date()
        if mn < mx:
            dr = st.slider("Date range", min_value=mn, max_value=mx, value=(mn, mx))
            rows = [r for r in rows
                    if r["timestamp"] is None or dr[0] <= r["timestamp"].date() <= dr[1]]

    st.caption(f"**{len(rows)}** record(s) match.")

    if not rows:
        st.warning("No records match the current filters.")
        return

    df = pd.DataFrame(rows)
    # Order & tidy columns for display.
    cols = ["id", "type", "timestamp", "from", "to", "direction",
            "content", "app", "duration", "risk_level"]
    df = df[[c for c in cols if c in df.columns]]
    df = df.sort_values("timestamp", na_position="last")

    st.dataframe(
        df, width="stretch", hide_index=True,
        column_config={
            "id": st.column_config.NumberColumn("ID", width="small"),
            "timestamp": st.column_config.DatetimeColumn("Timestamp"),
            "content": st.column_config.TextColumn("Content", width="large"),
            "duration": st.column_config.NumberColumn("Dur (s)", width="small"),
        },
    )

    # Record detail / source inspection.
    with st.expander("Inspect one record and its original source", icon=":material/plagiarism:"):
        rid = st.number_input("Record ID", min_value=int(df["id"].min()),
                              max_value=int(df["id"].max()), step=1,
                              value=int(df["id"].iloc[0]))
        match = [r for r in rows if r["id"] == rid]
        if match:
            r = match[0]
            st.markdown(f"**Type:** {r['type']}  ·  **App:** {r['app']}  ·  "
                        f"**Risk:** {theme.risk_badge(r['risk_level'])}",
                        unsafe_allow_html=True)
            st.json({k: (v.isoformat() if hasattr(v, "isoformat") else v)
                     for k, v in r.items() if v is not None})
        else:
            st.caption("No record with that ID in the current filter.")

    csv = df.to_csv(index=False).encode("utf-8")
    st.download_button("Export filtered view (CSV)", csv, icon=":material/download:",
                       file_name="evidence_export.csv", mime="text/csv")
