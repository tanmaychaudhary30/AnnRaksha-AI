import streamlit as st

from components.layout import render_page_header, render_status_chip
from components.report import render_investigation_report
from services.crop_catalog import CROP_LABELS
from services.database import Database


def _render_latest_submission() -> None:
    database: Database = st.session_state["database"]
    farmer_id = st.session_state["farmer_id"]
    cases = database.list_investigations(farmer_id)
    if not cases:
        st.markdown(
            '<div class="annraksha-empty">'
            "<strong>No submitted case is available.</strong><br>"
            "Start a new investigation to create a case record."
            "</div>",
            unsafe_allow_html=True,
        )
        st.page_link(
            "pages/new_investigation.py",
            label="Start a new investigation",
            icon=":material/add_circle:",
        )
        return

    selected_id = st.session_state.get("selected_investigation_id")
    case = next(
        (
            item
            for item in cases
            if item["id"] == selected_id
        ),
        cases[0],
    )

    with st.container(border=True):
        st.subheader(case["id"])
        st.write(f"**Crop:** {CROP_LABELS[case['crop']]}")
        st.write(f"**Status:** {case['status']}")
        st.write(f"**Submitted:** {case['created_at']}")
        render_status_chip("Investigation complete", tone="success")
        report = case["report"]
        if report and report.retrieved_evidence:
            st.info(
                "Crop-specific passages were retrieved for model analysis. "
                "Retrieval alone does not confirm a diagnosis."
            )
        else:
            st.info(
                "No crop-specific evidence was retrieved. "
                "The investigation uses model analysis and requires caution."
            )
        render_investigation_report(case["report"])


def render() -> None:
    render_page_header(
        "Investigation Results",
        "Review observations, possible causes, uncertainty and expert "
        "escalation. Confirmed diagnoses are never presented.",
        eyebrow="Evidence review",
    )

    _render_latest_submission()


render()
