"""3D case viewport: the seized device as a holographic globe.

* The globe is the device owner. Its most-contacted entities orbit it on tilted
  paths, sized by traffic; unsaved high-traffic numbers carry a red target.
* The giant wordmark sits behind the translucent globe.
* "Intercepted transmission" decodes real messages from flagged numbers.
* The camera follows the pointer (parallax). Reduced-motion is respected.

Rendered with three.js inside a sandboxed component iframe. Evidence text is
untrusted, so it is only ever written with textContent, and the JSON payload is
escaped against </script> break-out.
"""
from __future__ import annotations

import json

from .embed import embed_html

from . import theme

THREE_VER = "0.184.0"

_TEMPLATE = r"""<!doctype html><!-- ti-viewport --><html><head><meta charset="utf-8">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="__FONT_LINK__" rel="stylesheet">
<style>
:root{--bg:__BG__;--text:__TEXT__;--muted:__MUTED__;--accent:__ACCENT__;--risk:__RISK__;--rule:__RULE__;}
html,body{margin:0;height:100%;background:transparent;overflow:hidden}
#stage{position:relative;width:100%;height:100%;overflow:hidden;border-radius:14px;
  border:1px solid var(--rule);background:__STAGE_BG__;}
#shadow{position:absolute;left:50%;bottom:15%;width:30%;height:8%;transform:translateX(-50%);
  background:radial-gradient(closest-side, rgba(13,40,38,.28), rgba(13,40,38,0));filter:blur(4px);
  z-index:1;display:__SHADOW_DISPLAY__}
#wordmark{position:absolute;left:50%;top:41%;transform:translate(-50%,-50%);
  font-family:'Archivo',sans-serif;font-stretch:125%;font-weight:900;line-height:.8;
  font-size:120px;letter-spacing:-.02em;color:var(--text);white-space:nowrap;
  z-index:1;user-select:none;text-shadow:__WM_SHADOW__}
canvas{position:absolute;inset:0;z-index:2;display:block}
.labels{position:absolute;inset:0;z-index:3;pointer-events:none}
.hud{position:absolute;z-index:4;font-family:'IBM Plex Mono',monospace;font-size:10.5px;
  color:var(--muted);letter-spacing:.16em;text-transform:uppercase;line-height:1.6}
.hud b{color:var(--text);font-weight:500;letter-spacing:.08em}
.tl{top:14px;left:18px}.tr{top:14px;right:18px;text-align:right}
.bl{bottom:12px;left:18px}.br{bottom:12px;right:18px;text-align:right}
.rule{position:absolute;left:18px;right:18px;height:1px;background:var(--rule);z-index:4}
#tx{position:absolute;left:50%;bottom:48px;transform:translateX(-50%);z-index:4;
  text-align:center;width:min(86%,680px)}
#tx .k{font-family:'IBM Plex Mono',monospace;font-size:10px;letter-spacing:.32em;
  color:var(--accent);text-transform:uppercase}
#msg{font-family:'IBM Plex Mono',monospace;font-size:15px;color:var(--text);
  margin-top:7px;min-height:1.35em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#meta{font-family:'IBM Plex Mono',monospace;font-size:10.5px;color:var(--muted);
  margin-top:3px;letter-spacing:.06em}
.orb{font-family:'IBM Plex Mono',monospace;font-size:10px;letter-spacing:.12em;
  color:var(--text);text-transform:uppercase;white-space:nowrap;padding:2px 6px;
  border:1px solid var(--rule);border-radius:3px;background:__LABEL_BG__;
  transform:translate(16px,0);line-height:1.35}
.orb small{display:block;color:var(--muted);font-size:9px;letter-spacing:.08em}
.orb.flag{color:var(--risk);border-color:var(--risk)}
</style></head><body>
<div id="stage">
  <div id="wordmark">TRACEINTEL</div>
  <div id="shadow"></div>
  <div class="hud tl">Case viewport<br><b id="caseno"></b></div>
  <div class="hud tr">Device owner<br><b id="owner"></b></div>
  <div class="rule" style="top:52px"></div>
  <div class="rule" style="bottom:36px"></div>
  <div class="hud bl"><b id="nrec"></b> records&nbsp;&nbsp;<b id="nlead"></b> leads</div>
  <div class="hud br"><b id="norb"></b> entities in orbit</div>
  <div id="tx"><div class="k">Intercepted transmission</div>
    <div id="msg"></div><div id="meta"></div></div>
</div>
<script>window.__TI__ = __DATA__;</script>
<script type="importmap">{"imports":{
 "three":"https://cdn.jsdelivr.net/npm/three@__THREE__/build/three.module.js",
 "three/addons/":"https://cdn.jsdelivr.net/npm/three@__THREE__/examples/jsm/"}}</script>
<script>
// HUD + wordmark work even if WebGL or the CDN is unavailable.
(function(){
  const D = window.__TI__;
  const set = (id, v) => { document.getElementById(id).textContent = v; };
  set('caseno', D.caseLabel); set('owner', D.owner || 'not identified');
  set('nrec', D.records); set('nlead', D.leads); set('norb', D.orbit.length);
  const wm = document.getElementById('wordmark'), stage = document.getElementById('stage');
  function fit(){ wm.style.fontSize='100px';
    const target = stage.clientWidth*0.92;
    wm.style.fontSize = (100*target/wm.scrollWidth)+'px'; }
  (document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve()).then(fit);
  new ResizeObserver(fit).observe(stage);

  // Intercepted transmission: decode real messages one after another.
  const msgEl = document.getElementById('msg'), metaEl = document.getElementById('meta');
  const glyphs = 'ABCDEFGHJKLMNPQRSTUVWXYZ0123456789#%&*+=/<>';
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let i = 0;
  function show(){
    if(!D.intercepts.length){ msgEl.textContent='No messages to display'; return; }
    const m = D.intercepts[i % D.intercepts.length]; i++;
    metaEl.textContent = 'R' + m.id + '   from ' + m.from + '   ' + m.at;
    if(still){ msgEl.textContent = '"' + m.text + '"'; return; }
    const full = '"' + m.text + '"'; let f = 0; const steps = 26;
    const t = setInterval(()=>{
      f++; const reveal = Math.floor(full.length * f / steps);
      let s = full.slice(0, reveal);
      for(let k = reveal; k < full.length; k++)
        s += full[k] === ' ' ? ' ' : glyphs[(Math.random()*glyphs.length)|0];
      msgEl.textContent = s;
      if(f >= steps){ clearInterval(t); msgEl.textContent = full; }
    }, 38);
  }
  show(); if(!still) setInterval(show, 5200);
})();
</script>
<script type="module">
import * as THREE from 'three';
import { CSS2DRenderer, CSS2DObject } from 'three/addons/renderers/CSS2DRenderer.js';
const D = window.__TI__, stage = document.getElementById('stage');
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
const dark = D.mode === 'dark';
const W = () => stage.clientWidth, H = () => stage.clientHeight;

const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(W(), H()); stage.appendChild(renderer.domElement);
const labels = new CSS2DRenderer(); labels.setSize(W(), H());
labels.domElement.className = 'labels'; stage.appendChild(labels.domElement);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(36, W() / H(), 0.1, 100);
camera.position.set(0, 0.5, 10.5);
const C = (h) => new THREE.Color(h);
const ACCENT = C(D.colors.accent), RISK = C(D.colors.risk), INK = C(D.colors.text);
const BLEND = dark ? THREE.AdditiveBlending : THREE.NormalBlending;

function holo(color, meridians, strength) {
  return new THREE.ShaderMaterial({
    uniforms: { uColor: { value: color }, uM: { value: meridians },
                uS: { value: strength }, uT: { value: 0 } },
    vertexShader: `varying vec3 vN; varying vec3 vP; varying vec3 vV;
      void main(){ vP = normalize(position); vec4 mv = modelViewMatrix*vec4(position,1.);
        vV = normalize(-mv.xyz); vN = normalize(normalMatrix*normal);
        gl_Position = projectionMatrix*mv; }`,
    fragmentShader: `uniform vec3 uColor; uniform float uM; uniform float uS; uniform float uT;
      varying vec3 vN; varying vec3 vP; varying vec3 vV;
      float line(float x, float w){ float f = fract(x); float d = min(f, 1.-f); return 1.-smoothstep(0., w, d); }
      void main(){
        float lon = atan(vP.z, vP.x) / 6.28318 + uT;
        float lat = asin(clamp(vP.y, -1., 1.)) / 3.14159;
        float m = line(lon*uM, .045), l = line(lat*uM*.42, .03)*.35;
        float fres = pow(1. - abs(dot(vN, vV)), 2.3);
        float a = (m*.62 + l + fres*.9 + .03) * uS;
        if(!gl_FrontFacing) a *= .32;
        gl_FragColor = vec4(uColor*(.65 + fres*.7), a);
      }`,
    transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: BLEND,
  });
}

// The device: core (dims what sits behind it), holographic shell, halo.
const R = 1.75, world = new THREE.Group(); world.position.y = -0.35; scene.add(world);
const core = new THREE.Mesh(new THREE.SphereGeometry(R*0.985, 64, 48),
  new THREE.MeshBasicMaterial({ color: dark ? C(D.colors.bg) : C('#FFFFFF'), transparent: true,
                                opacity: dark ? .5 : .42 }));  // light mode: a glass marble
world.add(core);
const shellMat = holo(ACCENT, 26.0, dark ? 1.0 : 1.25);
const shell = new THREE.Mesh(new THREE.SphereGeometry(R, 96, 64), shellMat);
const tilt = new THREE.Group(); tilt.rotation.set(0.22, 0, 0.34); tilt.add(shell); world.add(tilt);

// Drifting particles around the device ("signal dust").
const N = 900, pos = new Float32Array(N*3);
for (let k = 0; k < N; k++) {
  const r = 2.3 + Math.random()*3.4, th = Math.random()*6.283, ph = Math.acos(2*Math.random()-1);
  pos[k*3] = r*Math.sin(ph)*Math.cos(th); pos[k*3+1] = r*Math.cos(ph)*.55; pos[k*3+2] = r*Math.sin(ph)*Math.sin(th);
}
const dustGeo = new THREE.BufferGeometry(); dustGeo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
const dust = new THREE.Points(dustGeo, new THREE.PointsMaterial({ color: ACCENT, size: .022,
  transparent: true, opacity: dark ? .45 : .55, depthWrite: false, blending: BLEND }));
world.add(dust);

// Orbiting entities.
const moons = [];
D.orbit.forEach((e, i) => {
  const a = R*1.42 + i*0.42, b = a*0.40;
  const g = new THREE.Group();
  g.rotation.set(1.18 + (i%3)*0.16, 0.0, -0.42 + i*0.19); world.add(g);
  const pts = new THREE.EllipseCurve(0, 0, a, b, 0, Math.PI*2).getPoints(160).map(p => new THREE.Vector3(p.x, p.y, 0));
  const ring = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(pts),
    new THREE.LineBasicMaterial({ color: e.flagged ? RISK : INK, transparent: true,
      opacity: e.flagged ? .75 : (dark ? .38 : .45), depthWrite: false }));
  g.add(ring);
  const size = 0.09 + Math.min(e.interactions, 50)/50*0.13;
  const moon = new THREE.Mesh(new THREE.SphereGeometry(size, 32, 24), holo(e.flagged ? RISK : INK, 9.0, 1.4));
  g.add(moon);
  let marker = null;
  if (e.flagged) {
    marker = new THREE.Mesh(new THREE.RingGeometry(size*1.7, size*1.95, 48),
      new THREE.MeshBasicMaterial({ color: RISK, transparent: true, opacity: .9, side: THREE.DoubleSide, depthWrite: false }));
    moon.add(marker);
    const dot = new THREE.Mesh(new THREE.SphereGeometry(size*.42, 16, 12), new THREE.MeshBasicMaterial({ color: RISK }));
    moon.add(dot);
  }
  const el = document.createElement('div'); el.className = 'orb' + (e.flagged ? ' flag' : '');
  const top = document.createElement('span'); top.textContent = e.label;
  const sub = document.createElement('small');
  sub.textContent = e.interactions + ' interactions' + (e.flagged ? ', unsaved number' : '');
  el.append(top, sub);
  const tag = new CSS2DObject(el); tag.center.set(0, 0.5); moon.add(tag);
  moons.push({ moon, marker, a, b, phase: i*1.7, speed: 0.20/(1 + i*0.30) });
});

// Pointer parallax.
const target = { x: 0, y: 0 };
stage.addEventListener('pointermove', (ev) => {
  const r = stage.getBoundingClientRect();
  target.x = ((ev.clientX - r.left)/r.width - .5)*1.6;
  target.y = ((ev.clientY - r.top)/r.height - .5)*-0.9;
});
stage.addEventListener('pointerleave', () => { target.x = 0; target.y = 0; });

new ResizeObserver(() => {
  renderer.setSize(W(), H()); labels.setSize(W(), H());
  camera.aspect = W()/H(); camera.updateProjectionMatrix();
}).observe(stage);

const clock = new THREE.Clock();
function frame() {
  const t = still ? 0 : clock.getElapsedTime();
  shellMat.uniforms.uT.value = t*0.012;
  tilt.rotation.y = t*0.05; dust.rotation.y = t*0.018;
  for (const m of moons) {
    const u = m.phase + t*m.speed;
    m.moon.position.set(Math.cos(u)*m.a, Math.sin(u)*m.b, 0);
    m.moon.rotation.y = t*0.6;
    if (m.marker) { m.marker.lookAt(camera.position); const s = 1 + .18*Math.sin(t*3.2); m.marker.scale.set(s, s, s); }
  }
  camera.position.x += (target.x - camera.position.x)*0.05;
  camera.position.y += (0.5 + target.y - camera.position.y)*0.05;
  camera.lookAt(0, -0.2, 0);
  renderer.render(scene, camera); labels.render(scene, camera);
  if (!still) requestAnimationFrame(frame);
}
frame();
if (still) stage.addEventListener('pointermove', () => requestAnimationFrame(frame));
</script></body></html>"""


def render_case_viewport(case_label: str, data: dict, height: int = 560) -> None:
    p = theme.palette()
    mode = theme.get_mode()
    payload = {
        "mode": mode, "caseLabel": case_label,
        "owner": data.get("owner"), "records": data.get("records", 0),
        "leads": data.get("leads", 0), "orbit": data.get("orbit", []),
        "intercepts": data.get("intercepts", []),
        "colors": {"bg": p["bg"], "text": p["text"], "accent": p["accent"],
                   "risk": p["risk"]},
    }
    # ensure_ascii escapes non-ASCII; also neutralise "</" so evidence text can't
    # close the <script> tag.
    data_js = json.dumps(payload, ensure_ascii=True).replace("</", "<\\/")
    if mode == "dark":
        stage_bg = f"radial-gradient(70% 90% at 50% 62%, rgba(95,227,207,.10), transparent 70%), {p['bg']}"
        wm_shadow, shadow_display = "none", "none"
    else:
        # Studio lighting: white key light above the globe, mineral falloff, a contact
        # shadow below it, and an embossed wordmark.
        stage_bg = ("radial-gradient(55% 70% at 50% 38%, rgba(255,255,255,.98), rgba(255,255,255,0) 72%),"
                    " linear-gradient(180deg, rgba(248,251,250,.94), rgba(225,234,231,.94))")
        wm_shadow = "0 1px 0 #FFFFFF, 0 26px 50px rgba(13,40,38,.16)"
        shadow_display = "block"
    label_bg = "rgba(8,18,21,.62)" if mode == "dark" else "rgba(255,255,255,.75)"
    html = (_TEMPLATE
            .replace("__FONT_LINK__", theme.FONT_LINK)
            .replace("__THREE__", THREE_VER)
            .replace("__BG__", p["bg"]).replace("__TEXT__", p["text"])
            .replace("__MUTED__", p["muted"]).replace("__ACCENT__", p["accent"])
            .replace("__RISK__", p["risk"]).replace("__RULE__", p["rule"])
            .replace("__STAGE_BG__", stage_bg).replace("__WM_SHADOW__", wm_shadow)
            .replace("__SHADOW_DISPLAY__", shadow_display).replace("__LABEL_BG__", label_bg)
            .replace("__DATA__", data_js))
    embed_html(html, height=height)
