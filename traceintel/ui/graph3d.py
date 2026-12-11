"""Interactive 3D entity network (3d-force-graph, WebGL).

Particles travel along each link at a rate proportional to its traffic, so busy
relationships visibly "pulse". The device owner is pinned at the centre.
"""
from __future__ import annotations

import json

from .embed import embed_html

from . import theme

FG3D_VER = "1.79.1"

_TEMPLATE = r"""<!doctype html><!-- ti-graph3d --><html><head><meta charset="utf-8">
<link href="__FONT_LINK__" rel="stylesheet">
<style>
html,body{margin:0;height:100%;overflow:hidden;background:__BG__}
#wrap{position:relative;width:100%;height:100%;border:1px solid __RULE__;border-radius:14px;overflow:hidden}
#g{position:absolute;inset:0}
.legend{position:absolute;top:12px;left:14px;z-index:2;font:500 11px 'IBM Plex Sans',sans-serif;
  color:__MUTED__;line-height:1.8;pointer-events:none}
.legend i{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:7px;vertical-align:-1px}
.hint{position:absolute;bottom:10px;right:14px;z-index:2;font:11px 'IBM Plex Sans',sans-serif;color:__MUTED__}
.scene-tooltip{font:12px 'IBM Plex Mono',monospace!important;color:__TEXT__!important;
  background:__TIP_BG__!important;border:1px solid __RULE__;border-radius:4px;padding:6px 8px!important}
</style></head><body>
<div id="wrap"><div id="g"></div>
 <div class="legend">
  <div><i style="background:__OWNER__"></i>Device owner</div>
  <div><i style="background:__KNOWN__"></i>Saved contact</div>
  <div><i style="background:__UNKNOWN__"></i>Unsaved number</div>
  <div><i style="background:__RISK__"></i>Unsaved, heavy traffic</div>
 </div>
 <div class="hint">Drag to orbit, scroll to zoom, click a node to focus it</div>
</div>
<script>window.__G__ = __DATA__;</script>
<script src="https://cdn.jsdelivr.net/npm/3d-force-graph@__VER__/dist/3d-force-graph.min.js"></script>
<script>
(function(){
  const D = window.__G__, el = document.getElementById('g');
  if (typeof ForceGraph3D === 'undefined') {
    el.innerHTML = '<p style="font:14px sans-serif;color:__MUTED__;padding:40px">The 3D view needs an internet connection to load. Switch to the 2D view instead.</p>';
    return;
  }
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const color = n => n.kind === 'owner' ? '__OWNER__' : n.hot ? '__RISK__'
                    : n.kind === 'known' ? '__KNOWN__' : '__UNKNOWN__';
  D.nodes.forEach(n => { if (n.kind === 'owner') { n.fx = 0; n.fy = 0; n.fz = 0; } });
  const G = new ForceGraph3D(el)
    .width(el.clientWidth).height(el.clientHeight)
    .backgroundColor('__BG__')
    .graphData(D)
    .nodeId('id')
    .nodeVal(n => n.kind === 'owner' ? 26 : 1.5 + n.interactions / 3)
    .nodeColor(color).nodeOpacity(0.96).nodeResolution(20)
    .nodeLabel(n => '<b>' + n.label + '</b><br>' + (n.phone || '') + '<br>' + n.interactions + ' interactions')
    .linkColor(l => l.hot ? '__RISK__' : '__LINK__')
    .linkOpacity(0.5)
    .linkWidth(l => l.hot ? 1.6 : 0.4 + Math.min(l.weight, 30) / 30)
    .linkDirectionalParticles(l => still ? 0 : Math.min(6, Math.ceil(l.weight / 6)))
    .linkDirectionalParticleSpeed(0.005)
    .linkDirectionalParticleWidth(l => l.hot ? 2.4 : 1.3)
    .linkDirectionalParticleColor(l => l.hot ? '__RISK__' : '__ACCENT__')
    .onNodeClick(n => {
      const d = 90, r = 1 + d / Math.hypot(n.x || 1, n.y || 1, n.z || 1);
      G.cameraPosition({ x: (n.x||0) * r, y: (n.y||0) * r, z: (n.z||0) * r }, n, 1400);
    });
  G.d3Force('charge').strength(-90);
  G.cameraPosition({ z: 320 });
  // Slow orbit until the investigator takes over.
  let angle = 0, auto = !still;
  el.addEventListener('pointerdown', () => { auto = false; });
  el.addEventListener('wheel', () => { auto = false; }, { passive: true });
  (function spin(){ if (!auto) return; angle += 0.0025;
    G.cameraPosition({ x: 320 * Math.sin(angle), z: 320 * Math.cos(angle) });
    requestAnimationFrame(spin); })();
  new ResizeObserver(() => G.width(el.clientWidth).height(el.clientHeight)).observe(el);
})();
</script></body></html>"""


def render_graph3d(data: dict, height: int = 600) -> None:
    p = theme.palette()
    dark = theme.get_mode() == "dark"
    data_js = json.dumps(data, ensure_ascii=True).replace("</", "<\\/")
    html = (_TEMPLATE
            .replace("__FONT_LINK__", theme.FONT_LINK).replace("__VER__", FG3D_VER)
            .replace("__BG__", p["bg"]).replace("__RULE__", p["rule"])
            .replace("__MUTED__", p["muted"]).replace("__TEXT__", p["text"])
            .replace("__TIP_BG__", "rgba(8,18,21,.92)" if dark else "rgba(255,255,255,.95)")
            .replace("__OWNER__", p["accent"])
            .replace("__KNOWN__", "#4F8FD6" if dark else "#2463B0")
            .replace("__UNKNOWN__", p["warn"]).replace("__RISK__", p["risk"])
            .replace("__ACCENT__", p["accent"])
            .replace("__LINK__", "#3A5A5F" if dark else "#9DB2AE")
            .replace("__DATA__", data_js))
    embed_html(html, height=height)
