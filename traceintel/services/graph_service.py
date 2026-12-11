"""Entity relationship graph: build a communication network from records.

Nodes are entities (device owner, known contacts, unknown numbers); edges are
message/call interactions weighted by frequency. NetworkX models the graph and
computes metrics; PyVis renders it interactively for the UI.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Optional

import networkx as nx
from sqlmodel import select

from ..db import get_session
from ..models import EvidenceRecord, Entity

# Node colors by category (match the app theme).
_COLOR_OWNER = "#22d3ee"
_COLOR_KNOWN = "#3b82f6"
_COLOR_UNKNOWN = "#f59e0b"
_COLOR_UNKNOWN_HOT = "#ef4444"
UNKNOWN_HOT_THRESHOLD = 20  # unknown number with >= this many interactions → red


def _entity_kind(e: Entity) -> str:
    if e.is_owner:
        return "owner"
    return "known" if e.is_known else "unknown"


def build_graph(case_id: int, min_interactions: int = 1):
    """Return (networkx.Graph, meta). Edges = message/call interactions."""
    with get_session() as s:
        entities = {e.id: e for e in s.exec(
            select(Entity).where(Entity.case_id == case_id)).all()}
        records = list(s.exec(select(EvidenceRecord).where(
            EvidenceRecord.case_id == case_id,
            EvidenceRecord.record_type.in_(("message", "call")),
        )).all())

    # Aggregate edge weights.
    edge_msg: dict[tuple[int, int], int] = defaultdict(int)
    edge_call: dict[tuple[int, int], int] = defaultdict(int)
    for r in records:
        a, b = r.source_entity_id, r.target_entity_id
        if a is None or b is None or a == b:
            continue
        key = tuple(sorted((a, b)))
        if r.record_type == "message":
            edge_msg[key] += 1
        else:
            edge_call[key] += 1

    G = nx.Graph()
    involved: set[int] = set()
    for key in set(edge_msg) | set(edge_call):
        m, c = edge_msg.get(key, 0), edge_call.get(key, 0)
        total = m + c
        if total < min_interactions:
            continue
        involved.update(key)
        G.add_edge(key[0], key[1], weight=total, messages=m, calls=c)

    for eid in involved:
        e = entities.get(eid)
        if not e:
            continue
        kind = _entity_kind(e)
        G.add_node(eid, label=e.display_name or e.phone_number or f"#{eid}",
                   phone=e.phone_number, kind=kind, known=e.is_known)

    # Degree-weighted interaction totals per node.
    for eid in G.nodes:
        G.nodes[eid]["interactions"] = int(sum(
            d["weight"] for _, _, d in G.edges(eid, data=True)))

    meta = {
        "nodes": G.number_of_nodes(),
        "edges": G.number_of_edges(),
        "owner": next((n for n, d in G.nodes(data=True) if d.get("kind") == "owner"), None),
        "unknown_nodes": sum(1 for _, d in G.nodes(data=True) if d.get("kind") == "unknown"),
    }
    return G, meta


def to_force_graph_data(G) -> dict:
    """Plain {nodes, links} for the 3D force graph. Labels are HTML-escaped
    here because the 3D library renders node tooltips as HTML."""
    from html import escape

    nodes = []
    for eid, d in G.nodes(data=True):
        inter = int(d.get("interactions", 1))
        hot = d.get("kind") == "unknown" and inter >= UNKNOWN_HOT_THRESHOLD
        nodes.append({"id": int(eid), "label": escape(str(d.get("label") or "")),
                      "phone": escape(str(d.get("phone") or "")),
                      "kind": d.get("kind", "unknown"), "interactions": inter,
                      "hot": hot})
    hot_ids = {n["id"] for n in nodes if n["hot"]}
    links = [{"source": int(a), "target": int(b), "weight": int(d.get("weight", 1)),
              "messages": int(d.get("messages", 0)), "calls": int(d.get("calls", 0)),
              "hot": int(a) in hot_ids or int(b) in hot_ids}
             for a, b, d in G.edges(data=True)]
    return {"nodes": nodes, "links": links}


def to_pyvis_html(G, height: str = "600px", bgcolor: str = "#081215",
                  font_color: str = "#E4EEEB") -> str:
    """Render the graph as a self-contained interactive HTML string (2D view)."""
    from pyvis.network import Network

    net = Network(height=height, width="100%", bgcolor=bgcolor,
                  font_color=font_color, cdn_resources="remote", notebook=False)
    net.toggle_physics(True)

    for eid, d in G.nodes(data=True):
        kind = d.get("kind", "unknown")
        inter = d.get("interactions", 1)
        if kind == "owner":
            color = _COLOR_OWNER
        elif kind == "known":
            color = _COLOR_KNOWN
        else:
            color = _COLOR_UNKNOWN_HOT if inter >= UNKNOWN_HOT_THRESHOLD else _COLOR_UNKNOWN
        size = 14 + min(inter, 60) * 0.7
        title = (f"{d.get('label')}\n{d.get('phone') or ''}\n"
                 f"{'known contact' if d.get('known') else 'unknown number'}\n"
                 f"{inter} interactions")
        net.add_node(eid, label=d.get("label"), color=color, size=size,
                     title=title, shape="dot")

    for a, b, d in G.edges(data=True):
        w = d.get("weight", 1)
        title = f"{w} interactions ({d.get('messages',0)} msg, {d.get('calls',0)} call)"
        net.add_edge(a, b, value=w, title=title, color="#1f2d4d")

    net.set_options("""
    { "physics": { "barnesHut": { "gravitationalConstant": -8000,
        "springLength": 120, "springConstant": 0.04 }, "minVelocity": 0.75 },
      "interaction": { "hover": true, "tooltipDelay": 120 } }
    """)
    return net.generate_html(notebook=False)


def entity_evidence(case_id: int, entity_id: int) -> list[dict]:
    """Communication records involving one entity, for the inspector."""
    with get_session() as s:
        entities = {e.id: e for e in s.exec(
            select(Entity).where(Entity.case_id == case_id)).all()}
        recs = list(s.exec(select(EvidenceRecord).where(
            EvidenceRecord.case_id == case_id,
            EvidenceRecord.record_type.in_(("message", "call")),
        )).all())

    def label(eid):
        e = entities.get(eid)
        return (e.display_name or e.phone_number) if e else None

    out = []
    for r in recs:
        if entity_id not in (r.source_entity_id, r.target_entity_id):
            continue
        out.append({
            "id": r.id, "type": r.record_type,
            "timestamp": r.timestamp, "from": label(r.source_entity_id),
            "to": label(r.target_entity_id), "content": r.content,
            "duration": r.duration, "app": r.app_name,
        })
    out.sort(key=lambda x: (x["timestamp"] is None, x["timestamp"]))
    return out


def connection_summary(G, entity_id: int) -> list[dict]:
    """Neighbors of an entity with interaction counts (strongest first)."""
    if entity_id not in G:
        return []
    rows = []
    for nbr in G.neighbors(entity_id):
        d = G.edges[entity_id, nbr]
        rows.append({
            "entity_id": nbr,
            "label": G.nodes[nbr].get("label"),
            "kind": G.nodes[nbr].get("kind"),
            "interactions": d.get("weight", 0),
            "messages": d.get("messages", 0),
            "calls": d.get("calls", 0),
        })
    rows.sort(key=lambda r: r["interactions"], reverse=True)
    return rows
