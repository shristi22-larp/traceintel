"""Geo intelligence: the device's movement as a 3D map.

Each GPS fix is a column; its height is its position in time, so the trail
reads as a rising staircase from first fix to latest. Legs that imply an
impossible travel speed are drawn in red (same rule as the anomaly engine).
"""
from __future__ import annotations

import pandas as pd
import pydeck as pdk
import streamlit as st

from ...services import geo_service
from .. import state, theme


def _rgb(hex_color: str, alpha: int = 255) -> list[int]:
    h = hex_color.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)] + [alpha]


def _blend(a: str, b: str, t: float) -> list[int]:
    ca, cb = _rgb(a), _rgb(b)
    return [round(ca[i] + (cb[i] - ca[i]) * t) for i in range(3)] + [235]


def render() -> None:
    theme.page_header(
        "Geo intelligence",
        "Where the device has been. Column height is time: the tallest column is "
        "the latest fix. Red legs would need an impossible travel speed.")
    cid = state.require_case()
    if cid is None:
        return

    trail = geo_service.movement_trail(cid)
    pts = trail["points"]
    if not pts:
        st.info("This case has no GPS records yet. Location data appears here once "
                "an extraction with location history is ingested.")
        return

    p = theme.palette()
    dark = theme.get_mode() == "dark"
    n = len(pts)
    for pt in pts:
        t = (pt["seq"] - 1) / max(n - 1, 1)
        pt["color"] = _blend(p["accent2"], p["accent"], t)
        pt["elev"] = pt["seq"]

    implausible = [leg for leg in trail["legs"] if leg["implausible"]]
    theme.metric_cards([
        ("GPS fixes", n, f"{pts[0]['at']} to {pts[-1]['at']}"),
        ("Distance covered", f"{trail['total_km']} km", "sum of straight-line legs"),
        ("Impossible jumps", len(implausible), "faster than ground travel"),
    ], risk_labels=("Impossible jumps",) if implausible else ())

    lat = sum(pt["lat"] for pt in pts) / n
    lon = sum(pt["lon"] for pt in pts) / n
    for leg in trail["legs"]:
        leg["color"] = _rgb(p["risk"]) if leg["implausible"] else _rgb(p["accent"], 200)

    deck = pdk.Deck(
        map_provider="carto",
        map_style=pdk.map_styles.CARTO_DARK if dark else pdk.map_styles.CARTO_LIGHT,
        initial_view_state=pdk.ViewState(latitude=lat, longitude=lon, zoom=13.6,
                                         pitch=56, bearing=-22),
        layers=[
            pdk.Layer("PathLayer", data=trail["legs"], get_path="path",
                      get_color="color", width_min_pixels=3, rounded=True),
            pdk.Layer("ColumnLayer", data=pts, get_position=["lon", "lat"],
                      get_elevation="elev", elevation_scale=22, radius=28,
                      get_fill_color="color", pickable=True, extruded=True,
                      auto_highlight=True),
            pdk.Layer("ScatterplotLayer", data=[pts[0], pts[-1]],
                      get_position=["lon", "lat"], get_radius=46,
                      get_fill_color=_rgb(p["text"], 230), stroked=False),
        ],
        # Only generated fields (sequence, time, record id) go into the tooltip.
        tooltip={"html": "<b>Fix {seq}</b><br/>{at}<br/>Record R{id}",
                 "style": {"fontFamily": "IBM Plex Mono, monospace", "fontSize": "12px",
                           "backgroundColor": p["surface"], "color": p["text"]}},
    )
    st.pydeck_chart(deck, width="stretch", height=540)
    st.caption("Drag to pan, right-drag or Ctrl-drag to tilt and rotate, scroll to zoom. "
               "The two white dots mark the first and latest fix.")

    theme.section("Fixes in time order")
    st.dataframe(
        pd.DataFrame([{"Fix": pt["seq"], "Time": pt["at"], "Latitude": round(pt["lat"], 5),
                       "Longitude": round(pt["lon"], 5), "Record": f"R{pt['id']}"}
                      for pt in pts]),
        width="stretch", hide_index=True)
