"""Timeline Analysis page — unified chronological view with filters."""
from __future__ import annotations

import html

import pandas as pd
import plotly.express as px
import streamlit as st

from ...services import timeline_service
from .. import state, theme

_TYPE_LABELS = {
    "message": "Messages", "call": "Calls", "location": "Locations",
    "browser": "Browser", "wifi": "WiFi", "event": "Events", "incident": "Incidents",
}


def render() -> None:
    theme.page_header("Timeline", "All time-stamped activity across sources, in order.")
    cid = state.require_case()
    if cid is None:
        return

    base = timeline_service.timeline(cid)
    if not base:
        st.info("No time-stamped records yet. Ingest evidence in **Evidence Upload**.")
        return

    present = [t for t in _TYPE_LABELS if any(r["type"] == t for r in base)]
    ent_opts = timeline_service.entity_options(cid)

    c1, c2 = st.columns([2, 2])
    with c1:
        chosen_types = st.multiselect(
            "Event types", options=present, default=present,
            format_func=lambda t: _TYPE_LABELS.get(t, t))
    with c2:
        ent_map = {label: eid for eid, label in ent_opts}
        chosen_entity = st.selectbox("Filter by entity", ["(anyone)"] + list(ent_map))

    dmin = min(r["timestamp"] for r in base).date()
    dmax = max(r["timestamp"] for r in base).date()
    if dmin < dmax:
        dr = st.slider("Date range", min_value=dmin, max_value=dmax, value=(dmin, dmax))
        start, end = dr
    else:
        start = end = dmin

    rows = timeline_service.timeline(
        cid,
        types=chosen_types or present,
        entity_id=ent_map.get(chosen_entity) if chosen_entity != "(anyone)" else None,
        start=start, end=end,
    )
    st.caption(f"**{len(rows)}** events in view.")
    if not rows:
        st.warning("No events match these filters.")
        return

    # Scatter over time, one lane per type.
    df = pd.DataFrame(rows)
    fig = px.scatter(
        df, x="timestamp", y="type", color="type",
        hover_data={"summary": True, "type": False, "timestamp": True},
    )
    fig.update_traces(marker=dict(size=9, opacity=0.8))
    fig.update_layout(showlegend=False, yaxis_title="", xaxis_title="")
    st.plotly_chart(theme.style_plotly(fig), width="stretch")

    theme.section("Chronological events")
    for r in rows[:400]:
        # Evidence text is untrusted: escape it before rendering as HTML.
        line = (f"<span class='ti-mono ti-muted'>{r['timestamp']:%Y-%m-%d %H:%M}</span>"
                f"&nbsp;&nbsp;<span class='ti-mono' style='color:var(--ti-accent)'>"
                f"{r['type']:<8}</span>&nbsp;{html.escape(r['summary'] or '')}")
        if r["type"] == "incident":
            line = f"<span style='color:{theme.RISK_COLORS['high']}'>{line}</span>"
        st.markdown(line, unsafe_allow_html=True)
    if len(rows) > 400:
        st.caption(f"Showing first 400 of {len(rows)} events — narrow the filters to see more.")

    export = pd.DataFrame([{
        "id": r["id"], "timestamp": r["timestamp"], "type": r["type"],
        "from": r["from"], "to": r["to"], "summary": r["summary"],
    } for r in rows])
    st.download_button("Export timeline (CSV)",
                       export.to_csv(index=False).encode("utf-8"),
                       file_name="timeline.csv", mime="text/csv",
                       icon=":material/download:")
