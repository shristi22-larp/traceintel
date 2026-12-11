"""TRACEINTEL visual system: dark ("night shift") and light ("evidence lab") modes.

The mode lives in session state. Switching it updates three layers together:
  1. Streamlit's native theme (inputs, tables, menus) via runtime config,
  2. our CSS layer (CSS custom properties on :root), and
  3. charts / 3D views, which read colours from ``palette()``.

Pages keep using the old names (theme.CYAN, theme.RISK_COLORS, ...). They are
resolved per mode through the module-level ``__getattr__`` below.
"""
from __future__ import annotations

import streamlit as st
from streamlit import config as st_config

# ---------------------------------------------------------------- palettes --
PALETTES: dict[str, dict[str, str]] = {
    "dark": {
        "bg": "#081215", "surface": "#0C1B1F", "surface2": "#0F2327",
        "sidebar": "#0A161A", "rule": "#1C3438", "text": "#E4EEEB",
        "muted": "#86A09B", "accent": "#5FE3CF", "accent2": "#2FA897",
        "risk": "#FF5A4E", "warn": "#F0B44C", "ok": "#5FD99B",
        "unknown_grey": "#5C7470",
    },
    "light": {
        "bg": "#EBF1EF", "surface": "#FFFFFF", "surface2": "#F4F8F7",
        "sidebar": "#E2EAE7", "rule": "#C5D3CF", "text": "#0D1A1C",
        "muted": "#526763", "accent": "#0A7F72",
        "accent2": "#0E6158", "risk": "#D3352C", "warn": "#B7791F",
        "ok": "#1F8A5B", "unknown_grey": "#8A9B98",
    },
}

DISPLAY_FONT = "Archivo"
BODY_FONT = "IBM Plex Sans"
MONO_FONT = "IBM Plex Mono"
FONT_LINK = ("https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,100..900"
             "&family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600"
             "&display=swap")


# ------------------------------------------------------------------- mode ---
def get_mode() -> str:
    mode = st.session_state.get("theme_mode")
    if mode not in PALETTES:
        mode = "light" if st_config.get_option("theme.base") == "light" else "dark"
        st.session_state["theme_mode"] = mode
    return mode


def palette() -> dict[str, str]:
    return PALETTES[get_mode()]


def set_mode(mode: str) -> None:
    """Switch mode; the caller should st.rerun() so the native theme updates."""
    st.session_state["theme_mode"] = mode
    _apply_native_theme(mode)


def _apply_native_theme(mode: str) -> None:
    p = PALETTES[mode]
    wanted = {
        "theme.base": mode,
        "theme.primaryColor": p["accent"],
        "theme.backgroundColor": p["bg"],
        "theme.secondaryBackgroundColor": p["surface"],
        "theme.textColor": p["text"],
        "theme.borderColor": p["rule"],
        "theme.linkColor": p["accent"],
        "theme.sidebar.backgroundColor": p["sidebar"],
        "theme.sidebar.secondaryBackgroundColor": p["surface2"],
    }
    for key, value in wanted.items():
        if st_config.get_option(key) != value:
            st_config.set_option(key, value)


def sync_native_theme() -> bool:
    """Make Streamlit's own theme match the session mode.

    Returns True when the config had to change (the page then needs one rerun
    so the browser receives the new theme).
    """
    mode = get_mode()
    before = st_config.get_option("theme.base")
    _apply_native_theme(mode)
    return before != mode


# ----------------------------------------------- back-compat colour names ---
def __getattr__(name: str):  # PEP 562: resolved at access time, per mode
    p = palette()
    mapping = {
        "CYAN": p["accent"], "BLUE": p["accent2"], "TEXT": p["text"],
        "MUTED": p["muted"], "BG": p["bg"], "PANEL": p["surface"],
        "BORDER": p["rule"],
    }
    if name in mapping:
        return mapping[name]
    if name == "RISK_COLORS":
        return {"high": p["risk"], "medium": p["warn"], "low": p["ok"],
                "unknown": p["unknown_grey"]}
    if name == "PLOT_SEQUENCE":
        return plot_sequence()
    raise AttributeError(name)


def plot_sequence() -> list[str]:
    p = palette()
    if get_mode() == "dark":
        return [p["accent"], "#3E8FD9", "#A98BE8", p["warn"], "#7FB069",
                "#E88BB5", p["risk"], "#9FB7B2"]
    return [p["accent"], "#2463B0", "#6B4FBB", p["warn"], "#4C7A34",
            "#B0437A", p["risk"], "#5B6F6B"]


# -------------------------------------------------------------------- CSS ---
def inject_css() -> None:
    p = palette()
    dark = get_mode() == "dark"
    if dark:
        page_bg = ("radial-gradient(1100px 560px at 78% -8%, rgba(95,227,207,.09), transparent 62%),"
                   " radial-gradient(900px 640px at -10% 110%, rgba(47,168,151,.08), transparent 60%),"
                   f" {p['bg']}")
        glass, glass_border = "rgba(12,27,31,.58)", p["rule"]
        glass_shadow = "0 1px 0 rgba(255,255,255,.035) inset, 0 22px 44px -22px rgba(0,0,0,.75)"
        side_glass, head_glass = "rgba(10,22,26,.72)", "rgba(8,18,21,.55)"
        primary_btn = (f"background:{p['accent']}; color:#04211D; border:1px solid {p['accent']};"
                       " box-shadow:0 0 0 1px rgba(95,227,207,.25), 0 10px 26px -10px rgba(95,227,207,.55);")
        title_shadow = "none"
    else:
        # "Evidence lab": a white studio highlight falling to mineral, teal at the far corner.
        page_bg = ("radial-gradient(1200px 760px at 6% -14%, #FFFFFF 0%, rgba(255,255,255,0) 60%),"
                   " radial-gradient(1000px 720px at 106% 112%, rgba(10,127,114,.16) 0%,"
                   " rgba(10,127,114,0) 62%),"
                   " linear-gradient(165deg, #F5F9F7 0%, #E8F0ED 52%, #DCE7E3 100%)")
        glass, glass_border = "rgba(255,255,255,.64)", "rgba(197,211,207,.85)"
        glass_shadow = ("0 1px 0 rgba(255,255,255,.95) inset, 0 1px 2px rgba(13,26,28,.05),"
                        " 0 18px 40px -20px rgba(13,40,38,.30)")
        side_glass, head_glass = "rgba(246,250,249,.66)", "rgba(240,246,244,.58)"
        primary_btn = ("background:linear-gradient(180deg,#16A093 0%,#0A7F72 100%); color:#fff;"
                       " border:1px solid #086E63; box-shadow:0 1px 0 rgba(255,255,255,.28) inset,"
                       " 0 10px 22px -10px rgba(10,127,114,.65);")
        title_shadow = "0 1px 0 rgba(255,255,255,.85)"
    css = f"""<style>
@import url('{FONT_LINK}');
:root {{
  --ti-bg:{p['bg']}; --ti-surface:{p['surface']}; --ti-surface2:{p['surface2']};
  --ti-rule:{p['rule']}; --ti-text:{p['text']}; --ti-muted:{p['muted']};
  --ti-accent:{p['accent']}; --ti-risk:{p['risk']}; --ti-warn:{p['warn']};
  --ti-ok:{p['ok']};
  --ti-glass:{glass}; --ti-glass-border:{glass_border}; --ti-glass-shadow:{glass_shadow};
  --ti-display:'{DISPLAY_FONT}', 'IBM Plex Sans', sans-serif;
  --ti-mono:'{MONO_FONT}', ui-monospace, monospace;
}}
/* The page background lives on <body>; the 3D canvas sits on top of it and
   the app (#root) above that, so app surfaces are transparent or glass. */
html, body {{ background: {page_bg} !important; background-attachment: fixed !important; }}
.stApp, [data-testid="stAppViewContainer"] {{ background: transparent !important; }}
/* z-index -1 paints the canvas above the page gradient but below all app content,
   without changing Streamlit's own stacking (.stApp is absolutely positioned
   inside a zero-height #root, so #root must not become a containing block). */
#ti-bg-canvas {{ z-index: -1 !important; }}
header[data-testid="stHeader"] {{ background: {head_glass} !important;
  backdrop-filter: blur(12px) saturate(140%); -webkit-backdrop-filter: blur(12px) saturate(140%); }}
[data-testid="stElementContainer"]:has(iframe[srcdoc*="ti-bg-host"]) {{ display: none !important; }}
/* Headlines use the expanded cut of Archivo. */
h1, h2, h3, .ti-display {{
  font-family: var(--ti-display) !important;
  font-stretch: 125%;
  letter-spacing: -0.012em;
}}
.block-container {{ padding-top: 2.2rem; max-width: 1320px; }}

/* ---- sidebar ------------------------------------------------------- */
section[data-testid="stSidebar"] {{ background: {side_glass} !important;
  border-right: 1px solid var(--ti-glass-border);
  backdrop-filter: blur(18px) saturate(150%); -webkit-backdrop-filter: blur(18px) saturate(150%); }}
.ti-wordmark {{
  font-family: var(--ti-display); font-stretch: 125%; font-weight: 900;
  font-size: 1.32rem; letter-spacing: .01em; color: var(--ti-text);
  line-height: 1; margin: 2px 0 6px;
}}
.ti-wordmark span {{ color: var(--ti-accent); }}
.ti-tagline {{ color: var(--ti-muted); font-size: .78rem; line-height: 1.4;
  margin: 0 0 14px; max-width: 26ch; }}
section[data-testid="stSidebar"] [data-testid^="stBaseButton"] {{
  justify-content: flex-start; text-align: left; border-radius: 6px;
  border: 1px solid transparent; background: transparent; font-weight: 500;
  transition: background .15s ease, border-color .15s ease;
}}
section[data-testid="stSidebar"] [data-testid="stBaseButton-secondary"]:hover {{
  background: var(--ti-surface2); border-color: var(--ti-rule);
}}
section[data-testid="stSidebar"] [data-testid="stBaseButton-primary"] {{
  background: var(--ti-surface2); color: var(--ti-text);
  border: 1px solid var(--ti-rule);
  box-shadow: inset 3px 0 0 var(--ti-accent);
}}
.ti-navgroup {{ color: var(--ti-muted); font-size: .74rem; margin: 14px 0 4px 2px; }}

/* ---- page header ---------------------------------------------------- */
.ti-pagehead {{ margin: 0 0 18px; }}
.ti-pagehead h1 {{ font-size: clamp(1.9rem, 3.2vw, 2.7rem); font-weight: 850;
  line-height: 1.02; margin: 0 0 6px; color: var(--ti-text); }}
.ti-pagehead p {{ color: var(--ti-muted); margin: 0; max-width: 72ch; font-size: .98rem; }}
.ti-section {{ font-family: var(--ti-display); font-stretch: 112%; font-weight: 700;
  font-size: 1.02rem; color: var(--ti-text); margin: 18px 0 8px; }}

/* ---- telemetry strip (replaces a row of stat cards) ------------------ */
.ti-telemetry {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(132px, 1fr));
  border-top: 1px solid var(--ti-rule); border-bottom: 1px solid var(--ti-rule);
  margin: 4px 0 22px; }}
.ti-readout {{ padding: 14px 16px 12px; border-left: 1px solid var(--ti-rule); }}
.ti-readout:first-child {{ border-left: none; }}
.ti-readout .v {{ font-family: var(--ti-display); font-stretch: 125%; font-weight: 800;
  font-size: 1.85rem; line-height: 1; color: var(--ti-text);
  font-variant-numeric: tabular-nums; }}
.ti-readout .v.risk {{ color: var(--ti-risk); }}
.ti-readout .v.long {{ font-size: 1.18rem; font-stretch: 112%; line-height: 1.2; white-space: nowrap; }}
.ti-readout .l {{ color: var(--ti-muted); font-size: .8rem; margin-top: 6px; }}
.ti-readout .s {{ color: var(--ti-muted); font-size: .72rem; opacity: .85; }}

/* ---- glass surfaces (the 3D background shows through, blurred) -------- */
.ti-telemetry, .ti-panel, [data-testid="stPlotlyChart"], [data-testid="stExpander"] details,
[data-testid="stVerticalBlockBorderWrapper"], [data-testid="stFileUploaderDropzone"],
[data-testid="stDataFrame"], [data-testid="stChatMessage"] {{
  background: var(--ti-glass) !important; border: 1px solid var(--ti-glass-border) !important;
  border-radius: 12px; box-shadow: var(--ti-glass-shadow);
  backdrop-filter: blur(14px) saturate(140%); -webkit-backdrop-filter: blur(14px) saturate(140%);
}}
[data-testid="stPlotlyChart"] {{ padding: 10px 10px 4px; }}
iframe[srcdoc*="ti-viewport"], iframe[srcdoc*="ti-graph3d"] {{ border-radius: 14px;
  box-shadow: var(--ti-glass-shadow); }}
[data-testid="stMain"] [data-testid="stBaseButton-primary"] {{ {primary_btn} }}
[data-testid="stMain"] [data-testid="stBaseButton-primary"]:hover {{ filter: brightness(1.07); }}
[data-testid="stMain"] [data-testid="stBaseButton-secondary"] {{ background: var(--ti-glass);
  border-color: var(--ti-glass-border); box-shadow: var(--ti-glass-shadow); }}
.ti-pagehead h1 {{ text-shadow: {title_shadow}; }}

/* ---- misc ------------------------------------------------------------ */
.ti-panel {{ padding: 14px 16px; color: var(--ti-muted); }}
.ti-muted {{ color: var(--ti-muted); }}
.ti-mono {{ font-family: var(--ti-mono); font-size: .86em; }}
.ti-badge {{ display: inline-block; padding: 1px 9px; border-radius: 4px;
  font-size: .72rem; font-weight: 600; color: #fff; letter-spacing: .02em; }}
.ti-ok {{ color: var(--ti-ok); font-weight: 600; }}
.ti-bad {{ color: var(--ti-risk); font-weight: 600; }}
.stTabs [data-baseweb="tab-list"] {{ gap: 2px; }}
:focus-visible {{ outline: 2px solid var(--ti-accent) !important; outline-offset: 2px; }}
@media (prefers-reduced-motion: reduce) {{ * {{ transition: none !important;
  animation: none !important; }} }}
</style>"""
    # Markdown would end an HTML block at a blank line and print the rest as
    # text, so strip blank lines and keep <style> as the very first thing.
    css = "\n".join(line for line in css.splitlines() if line.strip())
    st.markdown(css, unsafe_allow_html=True)


# ------------------------------------------------------------- components ---
def brand() -> None:
    st.markdown('<div class="ti-wordmark">TRACE<span>INTEL</span></div>',
                unsafe_allow_html=True)


def page_header(title: str, subtitle: str | None = None) -> None:
    sub = f"<p>{subtitle}</p>" if subtitle else ""
    st.markdown(f'<div class="ti-pagehead"><h1>{title}</h1>{sub}</div>',
                unsafe_allow_html=True)


def section(title: str) -> None:
    st.markdown(f'<div class="ti-section">{title}</div>', unsafe_allow_html=True)


def metric_cards(cards: list[tuple[str, object, str | None]], risk_labels=()) -> None:
    """Render readouts as one hairline telemetry strip. Each: (label, value, sub)."""
    html = ['<div class="ti-telemetry">']
    for label, value, sub in cards:
        cls = "v risk" if label in risk_labels else "v"
        # Long values (dates, distances) use a smaller cut so they stay on one line.
        if len(str(value)) > 9 and "<" not in str(value):
            cls += " long"
        sub_html = f'<div class="s">{sub}</div>' if sub else ""
        html.append(f'<div class="ti-readout"><div class="{cls}">{value}</div>'
                    f'<div class="l">{label}</div>{sub_html}</div>')
    html.append("</div>")
    st.markdown("".join(html), unsafe_allow_html=True)


def risk_badge(level: str) -> str:
    level = (level or "unknown").lower()
    colors = __getattr__("RISK_COLORS")
    color = colors.get(level, colors["unknown"])
    return f'<span class="ti-badge" style="background:{color}">{level.capitalize()}</span>'


def style_plotly(fig):
    p = palette()
    fig.update_layout(
        template="plotly_dark" if get_mode() == "dark" else "plotly_white",
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=p["text"], size=12, family=f"{BODY_FONT}, sans-serif"),
        margin=dict(l=10, r=10, t=30, b=10),
        colorway=plot_sequence(), legend=dict(bgcolor="rgba(0,0,0,0)"),
        hoverlabel=dict(font_family=MONO_FONT),
    )
    fig.update_xaxes(gridcolor=p["rule"], zerolinecolor=p["rule"])
    fig.update_yaxes(gridcolor=p["rule"], zerolinecolor=p["rule"])
    return fig
