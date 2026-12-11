"""Full-page 3D background: frosted "evidence slides" floating in a lab.

Translucent rounded panes (each with a few engraved data lines, a few carrying a
red marker for flagged evidence) drift at different depths above a perspective
grid floor that fades into haze. The camera follows the pointer and the page
scroll, so the field shifts in depth as you move.

How it is mounted: Streamlit components run in a same-origin srcdoc iframe. A
tiny host component injects one ES module into the *parent* page, which creates
a fixed <canvas> behind the whole app. It is created once per browser tab and
survives Streamlit reruns; later reruns only push the current theme colours.
The host element itself is hidden with CSS (see theme.inject_css).
"""
from __future__ import annotations

import json

from .embed import embed_html

from . import theme

THREE_VER = "0.184.0"

# Runs in the parent page's realm (injected as <script type="module">).
_MODULE = r"""
import * as THREE from 'https://cdn.jsdelivr.net/npm/three@__THREE__/build/three.module.js';
(function () {
  if (window.__tiBg) return;
  const cfg = () => window.__tiBgCfg;
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;

  const canvas = document.createElement('canvas');
  canvas.id = 'ti-bg-canvas'; canvas.setAttribute('aria-hidden', 'true');
  // z-index -1: above the page gradient, below every app element.
  Object.assign(canvas.style, { position: 'fixed', inset: '0', width: '100vw', height: '100vh',
                                zIndex: '-1', pointerEvents: 'none' });
  document.body.prepend(canvas);

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
  renderer.setSize(innerWidth, innerHeight, false);
  const scene = new THREE.Scene();
  scene.fog = new THREE.Fog(0xffffff, 16, 74);
  const camera = new THREE.PerspectiveCamera(50, innerWidth / innerHeight, 0.1, 220);
  camera.position.set(0, 1.5, 22);

  // Deterministic layout so the scene is the same on every load.
  let seed = 7;
  const rnd = () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };

  const M = {
    fill:   new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide }),
    shade:  new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide }),
    edge:   new THREE.LineBasicMaterial({ transparent: true, depthWrite: false }),
    text:   new THREE.LineBasicMaterial({ transparent: true, depthWrite: false }),
    mark:   new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false }),
    grid:   new THREE.LineBasicMaterial({ transparent: true, depthWrite: false }),
  };

  function rounded(w, h, r) {
    const s = new THREE.Shape(), x = -w / 2, y = -h / 2;
    s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.quadraticCurveTo(x + w, y, x + w, y + r);
    s.lineTo(x + w, y + h - r); s.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    s.lineTo(x + r, y + h); s.quadraticCurveTo(x, y + h, x, y + h - r);
    s.lineTo(x, y + r); s.quadraticCurveTo(x, y, x + r, y);
    return s;
  }

  const panes = [];
  for (let i = 0; i < 24; i++) {
    const w = 3.0 + rnd() * 2.6, h = w * 1.28, shape = rounded(w, h, 0.32);
    const g = new THREE.Group();
    const shade = new THREE.Mesh(new THREE.ShapeGeometry(shape, 6), M.shade);
    shade.position.set(0.22, -0.32, -0.06); g.add(shade);           // soft drop shadow
    g.add(new THREE.Mesh(new THREE.ShapeGeometry(shape, 6), M.fill));
    g.add(new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(shape.getPoints(10)), M.edge));
    const lines = [], n = 3 + Math.floor(rnd() * 3);                  // engraved data lines
    for (let k = 0; k < n; k++) {
      const y = h / 2 - 0.62 - k * 0.42, len = (w - 0.9) * (k === 0 ? 0.55 : 0.45 + rnd() * 0.5);
      lines.push(new THREE.Vector3(-w / 2 + 0.45, y, 0.01), new THREE.Vector3(-w / 2 + 0.45 + len, y, 0.01));
    }
    g.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(lines), M.text));
    if (rnd() < 0.14) {                                               // flagged evidence
      const dot = new THREE.Mesh(new THREE.CircleGeometry(0.17, 24), M.mark);
      dot.position.set(w / 2 - 0.45, h / 2 - 0.45, 0.02); g.add(dot);
    }
    const base = { x: -34 + rnd() * 68, y: -6 + rnd() * 17, z: -46 + rnd() * 50,
                   rx: -0.18 + rnd() * 0.36, ry: -0.7 + rnd() * 1.4, rz: -0.12 + rnd() * 0.24,
                   ph: rnd() * 6.28 };
    g.position.set(base.x, base.y, base.z); g.rotation.set(base.rx, base.ry, base.rz);
    scene.add(g); panes.push({ g, base });
  }

  const grid = new THREE.GridHelper(260, 104);
  grid.material = M.grid; grid.position.y = -10; scene.add(grid);

  function apply() {
    const c = cfg(); if (!c) return;
    const light = c.mode === 'light';
    scene.fog.color.set(c.fog);
    M.fill.color.set(light ? '#FFFFFF' : c.surface); M.fill.opacity = light ? 0.62 : 0.42;
    M.shade.color.set('#0D2826');                    M.shade.opacity = light ? 0.07 : 0.0;
    M.edge.color.set(c.accent);                      M.edge.opacity = light ? 0.42 : 0.42;
    M.text.color.set(c.accent);                      M.text.opacity = light ? 0.30 : 0.26;
    M.mark.color.set(c.risk);                        M.mark.opacity = light ? 0.85 : 0.9;
    M.grid.color.set(c.accent);                      M.grid.opacity = light ? 0.20 : 0.14;
    draw(performance.now());
  }

  // Pointer + scroll parallax.
  const aim = { x: 0, y: 0, s: 0 };
  addEventListener('pointermove', (e) => {
    aim.x = (e.clientX / innerWidth - 0.5) * 2.4; aim.y = (e.clientY / innerHeight - 0.5) * -1.4;
  }, { passive: true });
  document.addEventListener('scroll', (e) => {
    const t = e.target && e.target.scrollTop; if (typeof t === 'number') aim.s = Math.min(t, 4000);
  }, { capture: true, passive: true });
  addEventListener('resize', () => {
    renderer.setSize(innerWidth, innerHeight, false);
    camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); draw(performance.now());
  });

  function draw(now) {
    const t = still ? 0 : now / 1000;
    for (const p of panes) {
      const b = p.base;
      p.g.position.y = b.y + Math.sin(t * 0.22 + b.ph) * 0.35;
      p.g.rotation.y = b.ry + Math.sin(t * 0.15 + b.ph) * 0.22;
      p.g.rotation.x = b.rx + Math.sin(t * 0.11 + b.ph) * 0.05;
    }
    camera.position.x += (aim.x - camera.position.x) * 0.04;
    camera.position.y += (1.5 + aim.y - aim.s * 0.0035 - camera.position.y) * 0.04;
    camera.lookAt(0, -1 - aim.s * 0.0035, 0);
    renderer.render(scene, camera);
  }

  let last = 0;
  function loop(now) {
    requestAnimationFrame(loop);
    if (document.hidden || now - last < 33) return;   // ~30 fps, paused in background tabs
    last = now; draw(now);
  }
  window.__tiBg = { apply };
  addEventListener('ti-bg-mode', apply);
  apply();
  if (!still) requestAnimationFrame(loop);
})();
"""

_HOST = r"""<!-- ti-bg-host -->
<script>
(function () {
  var P = window.parent;
  try { P.__tiBgCfg = __CFG__; } catch (e) { return; }      // not same-origin: skip quietly
  if (P.__tiBg) { P.dispatchEvent(new P.CustomEvent('ti-bg-mode')); return; }
  if (P.__tiBgLoading) return;
  P.__tiBgLoading = true;
  var s = P.document.createElement('script');
  s.type = 'module'; s.textContent = __MODULE__;
  P.document.head.appendChild(s);
})();
</script>"""


def render_background() -> None:
    """Mount (once) or recolour the full-page 3D background for the current mode."""
    p = theme.palette()
    mode = theme.get_mode()
    cfg = {"mode": mode, "fog": "#E9F0ED" if mode == "light" else p["bg"],
           "surface": p["surface2"], "accent": p["accent"], "risk": p["risk"]}
    # Escape "</" so the injected code can never close the host <script> tag.
    module_js = json.dumps(_MODULE.replace("__THREE__", THREE_VER)).replace("</", "<\\/")
    html = _HOST.replace("__CFG__", json.dumps(cfg)).replace("__MODULE__", module_js)
    embed_html(html, height=1)   # host is hidden by CSS
