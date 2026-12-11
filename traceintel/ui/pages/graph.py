"""Entity network: who is connected to whom, in 3D (default) or 2D."""
from __future__ import annotations

import streamlit as st

from ...services import graph_service
from .. import state, theme
from ..embed import embed_html
from ..graph3d import render_graph3d

_KIND_LABEL = {"owner": "Device owner", "known": "Saved contact", "unknown": "Unsaved number"}


def render() -> None:
    theme.page_header(
        "Entity network",
        "Every call and message as a link. Particles flow along each link in "
        "proportion to its traffic; red marks unsaved numbers with heavy traffic.")
    cid = state.require_case()
    if cid is None:
        return

    c1, c2 = st.columns([2, 1])
    with c1:
        min_int = st.slider("Hide links with fewer interactions than", 1, 15, 1)
    with c2:
        view = st.segmented_control("View", ["3D", "2D"], default="3D",
                                    key="graph_view") or "3D"

    G, meta = graph_service.build_graph(cid, min_interactions=min_int)
    if meta["nodes"] == 0:
        st.info("No calls or messages link these entities yet. Ingest evidence first.")
        return

    theme.metric_cards([
        ("Entities", meta["nodes"], None),
        ("Links", meta["edges"], None),
        ("Unsaved numbers", meta["unknown_nodes"], "not in the address book"),
    ])

    if view == "3D":
        render_graph3d(graph_service.to_force_graph_data(G), height=600)
    else:
        p = theme.palette()
        html = graph_service.to_pyvis_html(G, height="580px", bgcolor=p["bg"],
                                           font_color=p["text"])
        embed_html(html, height=600)

    theme.section("Inspect an entity")
    nodes = sorted(G.nodes(data=True), key=lambda n: n[1].get("interactions", 0),
                   reverse=True)
    options = {f"{d['label']} ({_KIND_LABEL.get(d['kind'], d['kind'])}, "
               f"{d.get('interactions', 0)} interactions)": nid for nid, d in nodes}
    choice = st.selectbox("Entity", list(options))
    if not choice:
        return
    eid = options[choice]

    conns = graph_service.connection_summary(G, eid)
    if conns:
        st.dataframe(
            [{"Connected to": c["label"], "Type": _KIND_LABEL.get(c["kind"], c["kind"]),
              "Interactions": c["interactions"], "Messages": c["messages"],
              "Calls": c["calls"]} for c in conns],
            width="stretch", hide_index=True)

    with st.expander("Related evidence"):
        recs = graph_service.entity_evidence(cid, eid)
        st.caption(f"{len(recs)} call and message record(s).")
        for r in recs[:60]:
            when = f"{r['timestamp']:%Y-%m-%d %H:%M}" if r.get("timestamp") else ""
            st.markdown(f"`R{r['id']}` {r['type']} · {when} · "
                        f"{r.get('from') or '?'} → {r.get('to') or 'owner'}")
            if r.get("content"):
                st.caption(r["content"])
        if len(recs) > 60:
            st.caption(f"{len(recs) - 60} more not shown.")
