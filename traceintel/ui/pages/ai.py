"""AI Investigation Assistant page — grounded chat with cited evidence."""
from __future__ import annotations

import html

import streamlit as st

from ...config import settings
from ...services import ai_service
from .. import state, theme


def _render_evidence(answer):
    """Show the evidence that grounds the answer: cited first, then the rest."""
    result = answer.retrieval
    cited_ids = {c.record_id for c in answer.citations}

    with st.expander(
        f"Evidence: {result.count} retrieved"
        + (f", {len(cited_ids)} cited" if answer.ai_used else ""),
        expanded=not answer.ai_used,
    ):
        st.caption(f"Retrieval plan: {result.plan.describe()}  ·  "
                   f"{result.total_matched} total match(es) in case.")
        ordered = (sorted(result.records, key=lambda r: r["id"] not in cited_ids)
                   if cited_ids else result.records)
        for r in ordered[:40]:
            tag = "cited" if r["id"] in cited_ids else ""
            head = f"**[R{r['id']}]** · {r['type']}"
            if r.get("timestamp"):
                head += f" · {r['timestamp']}"
            if r.get("from") or r.get("to"):
                head += f" · {html.escape(str(r.get('from') or '?'))} → {html.escape(str(r.get('to') or '?'))}"
            if tag:
                head += f"  <span class='ti-badge' style='background:{theme.CYAN}'>{tag}</span>"
            st.markdown(head, unsafe_allow_html=True)
            if r.get("content"):
                st.caption(r["content"])


def render() -> None:
    theme.page_header("AI assistant", "Ask about this case in plain language. Answers come only from retrieved evidence and cite each record.")
    cid = state.require_case()
    if cid is None:
        return

    # Status banner.
    if ai_service.ai_available():
        st.caption(":material/check_circle: Gemini connected. Answers are grounded in retrieved records and cited.")
    elif not settings.ai_enabled:
        st.warning("AI is disabled in settings. Retrieval still works — you'll see the "
                   "matching evidence, just without an AI-written summary.")
    else:
        st.info("No Gemini API key configured. The assistant will **retrieve and show "
                "matching evidence**, but won't write a narrative answer until you add "
                "`GEMINI_API_KEY` to `.env`. (See Settings.)")

    st.markdown(
        "<div class='ti-panel ti-muted'>Ask in plain language. TRACEINTEL retrieves the "
        "relevant records from <b>this case only</b> and answers from them — it never "
        "invents evidence, and every claim is cited as <code>[R&lt;id&gt;]</code>. "
        "Findings are investigative leads, not proof of guilt.</div>",
        unsafe_allow_html=True,
    )

    # Sample questions.
    st.write("")
    cols = st.columns(3)
    for i, q in enumerate(ai_service.SAMPLE_QUESTIONS):
        if cols[i % 3].button(q, key=f"sample_{i}", width="stretch"):
            st.session_state["pending_question"] = q

    # Chat history (per session).
    history = st.session_state.setdefault("ai_history", {}).setdefault(cid, [])

    for item in history:
        with st.chat_message("user"):
            st.markdown(item["question"])
        with st.chat_message("assistant"):
            if item.get("ai_used"):
                st.markdown(item["answer"])
            else:
                st.markdown(item["answer"])
            _render_stored_evidence(item)

    # Input (chat box or a clicked sample).
    pending = st.session_state.pop("pending_question", None)
    typed = st.chat_input("Ask an investigation question…")
    question = typed or pending
    if question:
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            with st.spinner("Retrieving evidence and analyzing…"):
                answer = ai_service.investigate(cid, question)
            st.markdown(answer.answer)
            if answer.error and answer.ai_used is False and answer.retrieved_count:
                pass
            _render_evidence(answer)
        # Persist a lightweight copy to history.
        history.append({
            "question": question,
            "answer": answer.answer,
            "ai_used": answer.ai_used,
            "records": answer.retrieval.records,
            "cited_ids": [c.record_id for c in answer.citations],
            "plan": answer.retrieval.plan.describe(),
            "total": answer.retrieval.total_matched,
        })


def _render_stored_evidence(item):
    recs = item.get("records") or []
    if not recs:
        return
    cited = set(item.get("cited_ids") or [])
    with st.expander(f"Evidence: {len(recs)} retrieved"
                     + (f", {len(cited)} cited" if item.get("ai_used") else "")):
        st.caption(f"Retrieval plan: {item.get('plan','')}  ·  "
                   f"{item.get('total', len(recs))} total match(es).")
        for r in recs[:40]:
            head = f"**[R{r['id']}]** · {r['type']}"
            if r.get("timestamp"):
                head += f" · {r['timestamp']}"
            if r["id"] in cited:
                head += "  (cited)"
            st.markdown(head)
            if r.get("content"):
                st.caption(r["content"])
