"""Investigations / Case Management page."""
from __future__ import annotations

from datetime import date

import streamlit as st

from ...services import case_service
from .. import state, theme


def render() -> None:
    theme.page_header("Investigations", "Each case keeps its own evidence, findings and audit trail.")

    with st.expander("Create a new case", icon=":material/add:", expanded=not case_service.list_cases()):
        with st.form("new_case_form", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                case_number = st.text_input("Case ID / Number *", placeholder="TI-2026-001")
                name = st.text_input("Case name *", placeholder="Operation Nightfall")
                investigator_name = st.text_input("Investigator name", placeholder="Officer A. Rao")
            with c2:
                investigator_id = st.text_input("Investigator ID", placeholder="BADGE-4471")
                inv_date = st.date_input("Investigation date", value=date.today())
            description = st.text_area("Description", placeholder="Short case summary / context")
            submitted = st.form_submit_button("Create case", type="primary")

        if submitted:
            if not case_number.strip() or not name.strip():
                st.error("Case ID and case name are required.")
            elif case_service.case_number_exists(case_number):
                st.error(f"A case with number '{case_number}' already exists.")
            else:
                case = case_service.create_case(
                    case_number=case_number, name=name, description=description,
                    investigator_name=investigator_name, investigator_id=investigator_id,
                    investigation_date=inv_date,
                )
                state.set_active_case(case.id)
                st.success(f"Created and selected case {case.case_number} — {case.name}.")
                st.rerun()

    theme.section("All cases")
    cases = case_service.list_cases()
    if not cases:
        st.info("No cases yet. Create one above to begin.")
        return

    active = state.active_case_id()
    for case in cases:
        summ = case_service.case_summary(case.id)
        is_active = case.id == active
        with st.container(border=True):
            c1, c2, c3 = st.columns([3, 3, 1])
            with c1:
                marker = ""
                st.markdown(f"**{marker}{case.case_number} — {case.name}**")
                meta = []
                if case.investigator_name:
                    meta.append(case.investigator_name)
                if case.investigation_date:
                    meta.append(str(case.investigation_date))
                meta.append(f"status: {case.status}")
                st.caption(" · ".join(meta))
                if case.description:
                    st.caption(case.description)
            with c2:
                st.markdown(
                    f"<span class='ti-muted'>{summ['evidence_files']} files, "
                    f"{summ['records']} records, {summ['entities']} entities, "
                    f"{summ['findings']} findings</span>",
                    unsafe_allow_html=True,
                )
            with c3:
                if is_active:
                    st.button("Active", key=f"act_{case.id}", disabled=True)
                else:
                    if st.button("Open", key=f"open_{case.id}", type="primary"):
                        state.set_active_case(case.id)
                        st.rerun()
