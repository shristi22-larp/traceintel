"""Overview: 3D case viewport, telemetry strip, and pattern-of-life charts.

Every figure is computed from stored records — nothing is hardcoded.
"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from ...services import stats_service
from .. import state, theme
from ..viewport3d import render_case_viewport

_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def render() -> None:
    cid = state.require_case()
    if cid is None:
        theme.page_header("Overview", "Open a case to see its evidence at a glance.")
        return

    case = state.active_case()
    ov = stats_service.overview(cid)
    if ov["total_records"] == 0:
        theme.page_header(case.name, f"Case {case.case_number}")
        st.info("This case has no evidence yet. Open Evidence upload and load the "
                "sample dataset or ingest a file.")
        return

    render_case_viewport(f"{case.case_number}  {case.name}",
                         stats_service.viewport_data(cid))

    theme.metric_cards([
        ("Evidence records", f"{ov['total_records']:,}", f"from {ov['evidence_files']} file(s)"),
        ("Messages", ov["messages"], None),
        ("Calls", ov["calls"], None),
        ("Contacts", ov["contacts"], f"{ov['entities']} entities in total"),
        ("Leads", ov["suspicious_count"], f"{ov['high_risk_findings']} high risk"),
        ("Unsaved numbers", ov["unknown_entities"], "not in the address book"),
    ], risk_labels=("Leads",) if ov["suspicious_count"] else ())

    p = theme.palette()
    left, right = st.columns([1.35, 1])
    with left:
        theme.section("Pattern of life")
        st.caption("Calls and messages by weekday and hour. Late-night clusters "
                   "are worth a closer look.")
        grid = stats_service.activity_heatmap(cid)
        fig = go.Figure(go.Heatmap(
            z=grid, x=list(range(24)), y=_DAYS, xgap=2, ygap=2,
            colorscale=[[0, p["surface2"]], [0.35, p["accent2"]], [1, p["accent"]]],
            hovertemplate="%{y} %{x}:00 — %{z} events<extra></extra>",
            colorbar=dict(thickness=8, outlinewidth=0, title=None),
        ))
        fig.update_xaxes(dtick=2, title="Hour of day")
        fig.update_yaxes(autorange="reversed")
        fig.update_layout(height=300)
        for x0, x1 in ((-0.5, 3.5), (21.5, 23.5)):
            fig.add_vrect(x0=x0, x1=x1, line_width=1, line_dash="dot",
                          line_color=p["warn"], fillcolor="rgba(0,0,0,0)")
        st.plotly_chart(theme.style_plotly(fig), width="stretch")

    with right:
        theme.section("Evidence by type")
        dist = ov["record_distribution"]
        df = pd.DataFrame({"type": list(dist), "count": list(dist.values())}) \
            .sort_values("count", ascending=True)
        fig = px.bar(df, x="count", y="type", orientation="h", text="count")
        fig.update_traces(marker_color=p["accent"], textposition="outside",
                          cliponaxis=False)
        fig.update_layout(height=300, yaxis_title="", xaxis_title="")
        st.plotly_chart(theme.style_plotly(fig), width="stretch")

    theme.section("Who the device talks to most")
    freq = stats_service.frequent_contacts(cid, limit=10)
    if freq:
        df = pd.DataFrame(freq)
        df["who"] = df["name"].fillna(df["phone"])
        df["kind"] = df["known"].map({True: "Saved contact", False: "Unsaved number"})
        fig = px.bar(df.sort_values("interactions"), x="interactions", y="who",
                     orientation="h", color="kind",
                     color_discrete_map={"Saved contact": p["accent2"],
                                         "Unsaved number": p["risk"]})
        fig.update_layout(height=360, yaxis_title="", xaxis_title="Calls and messages",
                          legend_title="")
        st.plotly_chart(theme.style_plotly(fig), width="stretch")
