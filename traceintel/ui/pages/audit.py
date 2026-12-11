"""Chain of custody: every recorded action on a case, oldest first."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ...audit import list_actions, verify_chain
from ...db import get_session
from .. import state, theme

_ACTION_LABEL = {
    "case_created": "Case opened",
    "case_status_changed": "Case status changed",
    "evidence_ingested": "Evidence ingested",
    "evidence_ingest_failed": "Ingestion failed",
    "anomaly_detection_run": "Detection run",
    "integrity_verified": "Integrity checked",
}


def render() -> None:
    theme.page_header(
        "Chain of custody",
        "Every action taken on this case, with who did it and when. Entries are "
        "written automatically and can't be edited from the app. "
        "Each entry is cryptographically chained to the previous one (SHA-256).")
    cid = state.require_case()
    if cid is None:
        return

    with get_session() as s:
        rows = list_actions(s, cid)
        chain = verify_chain(s, cid)

    if not rows:
        st.info("No actions recorded for this case yet.")
        return

    # Chain verification status
    if chain["valid"]:
        st.success(f"✅ Chain of custody verified — {chain['details']}")
    else:
        st.error(f"❌ Chain BROKEN at entry {chain['broken_at']}: {chain['details']}")

    theme.metric_cards([
        ("Recorded actions", len(rows), None),
        ("First entry", rows[0].timestamp.strftime("%Y-%m-%d %H:%M"), "UTC"),
        ("Latest entry", rows[-1].timestamp.strftime("%Y-%m-%d %H:%M"), "UTC"),
        ("Chain status", "Valid" if chain["valid"] else "BROKEN", None),
    ])

    df = pd.DataFrame([{
        "When (UTC)": r.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
        "Action": _ACTION_LABEL.get(r.action, r.action.replace("_", " ").capitalize()),
        "Detail": r.detail or "",
        "By": r.actor or "system",
        "Prev Hash": (r.prev_hash[:16] + "…") if r.prev_hash else "—",
    } for r in rows])
    st.dataframe(df, width="stretch", hide_index=True)
    st.download_button("Export chain of custody (CSV)", df.to_csv(index=False).encode(),
                       file_name="chain_of_custody.csv", mime="text/csv",
                       icon=":material/download:")
