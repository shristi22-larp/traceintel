"""Evidence upload, processing and integrity verification."""
from __future__ import annotations

import json

import streamlit as st

from ...services import evidence_service
from ...services.evidence_service import IngestError
from .. import state, theme


def render() -> None:
    theme.page_header(
        "Evidence upload",
        "Every file is SHA-256 hashed and its original preserved unaltered before "
        "anything is parsed.")
    cid = state.require_case()
    if cid is None:
        return
    case = state.active_case()
    actor = case.investigator_name if case else None

    _show_flash()

    c1, c2 = st.columns([2, 1], gap="large")
    with c1:
        uploaded = st.file_uploader(
            "Evidence file", type=["json", "csv", "tsv", "xml"],
            help="JSON, CSV, TSV or XML exports. Vendor binary UFDR containers aren't "
                 "parsed directly; export them to one of these formats first.")
        if uploaded is not None and st.button("Ingest file", type="primary",
                                              icon=":material/upload_file:"):
            _run(lambda: evidence_service.ingest_bytes(cid, uploaded.name,
                                                       uploaded.getvalue(), actor=actor),
                 f"Hashing, preserving and parsing {uploaded.name}…")
    with c2:
        theme.section("No file to hand?")
        st.caption("Load the bundled synthetic extraction to try every feature.")
        if st.button("Load sample dataset", icon=":material/inventory_2:"):
            _run(lambda: evidence_service.load_sample_dataset(cid, actor=actor),
                 "Ingesting the sample extraction…")

    _render_evidence_table(cid)
    _render_integrity(cid, actor)


def _run(fn, spinner_text):
    try:
        with st.spinner(spinner_text):
            ev = fn()
    except IngestError as e:
        st.error(str(e))
        return
    except Exception as e:  # noqa: BLE001
        st.error(f"Ingestion stopped: {e}")
        return
    cats, warns = {}, []
    try:
        info = json.loads(ev.notes) if ev.notes else {}
        cats, warns = info.get("categories", {}), info.get("warnings", [])
    except (ValueError, TypeError):
        pass
    # Keep the result across the rerun so the investigator actually sees it.
    st.session_state["upload_flash"] = {
        "file": ev.filename, "records": ev.record_count, "sha": ev.sha256_hash,
        "type": ev.file_type, "cats": cats, "warns": warns, "status": ev.parse_status,
    }
    st.rerun()


def _show_flash():
    f = st.session_state.pop("upload_flash", None)
    if not f:
        return
    if f["status"] == "failed":
        st.error(f"Ingestion failed for {f['file']}.")
        return
    st.success(f"Ingested {f['file']}: {f['records']} records.")
    theme.metric_cards([
        ("Records", f["records"], f["type"]),
        ("Categories", len(f["cats"]), ", ".join(f["cats"]) or None),
        ("SHA-256", f'<span class="ti-mono">{f["sha"][:12]}…</span>', "fingerprint recorded"),
    ])
    for w in f["warns"]:
        st.warning(w)


def _render_evidence_table(cid):
    theme.section("Ingested evidence")
    files = evidence_service.list_evidence_files(cid)
    if not files:
        st.info("Nothing ingested for this case yet. Upload a file or load the sample.")
        return
    st.dataframe(
        [{"File": f.filename, "Type": f.file_type, "Records": f.record_count,
          "Status": f.parse_status, "SHA-256": f.sha256_hash,
          "Size (KB)": round(f.file_size / 1024, 1),
          "Ingested (UTC)": f.upload_time.strftime("%Y-%m-%d %H:%M")} for f in files],
        width="stretch", hide_index=True)


def _render_integrity(cid, actor):
    theme.section("Integrity check")
    st.caption("Re-hash every preserved original and compare it with the fingerprint "
               "recorded at ingestion. Also verifies OS-level write protection. "
               "Each check is added to the chain of custody.")
    if st.button("Verify integrity", icon=":material/verified_user:"):
        with st.spinner("Re-hashing preserved originals and checking write protection…"):
            st.session_state[f"integrity_result_{cid}"] = evidence_service.verify_integrity(
                cid, actor=actor)
    results = st.session_state.get(f"integrity_result_{cid}")
    if not results:
        return
    ok = sum(1 for r in results if r["status"] == "verified")
    ro_ok = sum(1 for r in results if r.get("readonly"))
    if ok == len(results):
        st.success(f"All {ok} file(s) match their recorded SHA-256 fingerprint.")
    else:
        st.error(f"{len(results) - ok} of {len(results)} file(s) no longer match. "
                 "Treat the affected evidence as compromised.")
    if ro_ok < len(results):
        st.warning(f"{len(results) - ro_ok} file(s) are not write-protected (read-only enforcement failed).")
    label = {"verified": "Verified", "mismatch": "Changed since ingestion",
             "missing": "Original missing", "writable": "Hash OK but writable"}
    st.dataframe(
        [{"File": r["file"], "Result": label.get(r["status"], r["status"]),
          "Read-only": "✅" if r.get("readonly") else "❌",
          "Recorded SHA-256": r["recorded"], "Current SHA-256": r["current"] or "—"}
         for r in results],
        width="stretch", hide_index=True)
