import streamlit as st

from components.layout import render_page_header, render_status_chip
from components.report import render_investigation_report
from components.voice import render_speech, report_readout, tr
from services.crop_catalog import CROP_LABELS
from services.database import Database
from services.review_access import review_available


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
            "views/new_investigation.py",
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

    with st.container(border=True, key="glass_panel_report"):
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
        if report:
            language = case.get("language", "en")
            st.subheader(tr(language, "Listen to the investigation summary", "जाँच का सारांश सुनें"))
            render_speech(report_readout(report, language), language)
            render_investigation_report(report, language=language)
            if review_available(database):
                st.divider()
                st.subheader(tr(language, "Human expert review", "मानव विशेषज्ञ समीक्षा"))
                st.caption(tr(language, "Request a separate, consent-controlled review of this saved report. AI findings remain unconfirmed.",
                              "इस सहेजी गई रिपोर्ट की सहमति-आधारित समीक्षा माँगें। AI निष्कर्ष अपुष्ट हैं।"))
                if st.button(tr(language, "Open expert review", "विशेषज्ञ समीक्षा खोलें"), key=f"expert_{case['id']}"):
                    st.session_state["selected_investigation_id"] = case["id"]
                    st.switch_page("views/expert_review.py")


def render() -> None:
    render_page_header(
        "Investigation Results",
        "Review observations, possible causes, uncertainty and expert "
        "escalation. Confirmed diagnoses are never presented.",
        eyebrow="Evidence review",
    )

    _render_latest_submission()


render()
