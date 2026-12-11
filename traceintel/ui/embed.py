"""Embed our own HTML/JS (the 3D views) in an iframe.

Streamlit is replacing ``components.v1.html`` with ``st.iframe``. Both embed an
HTML string as a same-origin, script-enabled srcdoc iframe. Use the new API
when it exists and fall back on older Streamlit versions.

Only pass HTML built from our own templates here. Evidence values must enter as
escaped JSON and be written to the page with textContent (as the 3D views do).
"""
from __future__ import annotations

import streamlit as st


def embed_html(html: str, height: int) -> None:
    height = max(int(height), 1)          # st.iframe needs a positive height
    if hasattr(st, "iframe"):
        st.iframe(html, height=height)
    else:  # Streamlit < 1.50
        import streamlit.components.v1 as components
        components.html(html, height=height, scrolling=False)
