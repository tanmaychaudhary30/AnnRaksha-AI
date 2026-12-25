import streamlit as st

from tools.category_rules import check_category
from tools.schemas import InvestigationReport
from components.voice import tr
from components.weather import render_weather_context
from components.soil import render_soil_context


def render_demo_notice() -> None:
    st.markdown(
        '<div class="annraksha-demo">'
        "<strong>Demo report:</strong> These values are illustrative placeholders "
        "and are not actual AI output or agricultural evidence."
        "</div>",
        unsafe_allow_html=True,
    )


def render_investigation_report(report: InvestigationReport, language: str = "en") -> None:
    st.caption(tr(language, "No confirmed diagnosis is shown.", "कोई पुष्ट रोग-निदान नहीं दिखाया गया है।"))

    observation_tab, cause_tab, details_tab = st.tabs(
        [tr(language, "Observations", "लक्षण"), tr(language, "Possible causes", "संभावित कारण"), tr(language, "Investigation details", "जाँच की जानकारी")]
    )

    with observation_tab:
        farmer_observations = [
            item for item in report.observations
            if item.source == "farmer_description"
        ]
        image_observations = [
            item for item in report.observations
            if item.source == "image_derived"
        ]

        left, right = st.columns(2)
        with left:
            st.subheader(tr(language, "Farmer-reported symptoms", "किसान द्वारा बताए गए लक्षण"))
            if farmer_observations:
                for item in farmer_observations:
                    st.write(f"- {item.symptom}")
            else:
                st.caption(tr(language, "No farmer-reported symptoms in this report.", "इस रिपोर्ट में किसान द्वारा बताए गए लक्षण नहीं हैं।"))

        with right:
            st.subheader(tr(language, "Visual observations", "तस्वीर से दिखने वाले लक्षण"))
            if image_observations:
                for item in image_observations:
                    st.write(f"- {item.symptom}")
            else:
                st.caption(tr(language, "No image-derived observations in this report.", "इस रिपोर्ट में तस्वीर से प्राप्त लक्षण नहीं हैं।"))

    with cause_tab:
        if not report.possible_causes:
            st.info(tr(language, "No possible causes were generated.", "कोई संभावित कारण नहीं मिला।"))

        for index, cause in enumerate(report.possible_causes, start=1):
            with st.expander(
                f"{index}. {cause.cause}",
                expanded=index == 1,
            ):
                st.write(tr(language, f"**Category:** {cause.category}", f"**श्रेणी:** {cause.category}"))
                st.write(tr(language, f"**Evidence strength:** {cause.evidence_strength}", f"**प्रमाण की मज़बूती:** {dict(weak='कमज़ोर', moderate='मध्यम', strong='मज़बूत')[cause.evidence_strength]}"))
                st.write(tr(language, f"**Unconfirmed:** {'Yes' if cause.unconfirmed else 'No'}",
                            f"**अपुष्ट:** {'हाँ' if cause.unconfirmed else 'नहीं'}"))

                category_result = check_category(cause)
                st.caption(
                    f"Category rule: {category_result['status']} — "
                    f"{category_result['message']}"
                )

                st.write(tr(language, "**Supporting evidence**", "**समर्थन करने वाले प्रमाण**"))
                if cause.supporting_evidence:
                    for evidence in cause.supporting_evidence:
                        st.write(f"- {evidence}")
                else:
                    st.caption(tr(language, "No supporting evidence listed.", "कोई समर्थन करने वाला प्रमाण नहीं है।"))

                st.write(tr(language, "**Contradicting evidence**", "**विरोध करने वाले प्रमाण**"))
                if cause.contradicting_evidence:
                    for evidence in cause.contradicting_evidence:
                        st.write(f"- {evidence}")
                else:
                    st.caption(tr(language, "No contradicting evidence listed.", "कोई विरोध करने वाला प्रमाण नहीं है।"))

    with details_tab:
        render_weather_context(report.weather, language)
        render_soil_context(report.soil, language)
        if report.agent_trace:
            with st.expander("Agent workflow and validation"):
                for step in report.agent_trace:
                    st.write(f"**{step.role}:** {step.action}")
                    st.caption(step.outcome)
                if report.image_quality:
                    st.write(f"**Image quality:** {report.image_quality}")
                for note in report.validation_notes:
                    st.write(f"- {note}")
        st.subheader(tr(language, "Uncertainty and escalation", "अनिश्चितता और विशेषज्ञ समीक्षा"))
        st.write(tr(language, f"**Diagnosis status:** {report.diagnosis_status}", "**निदान की स्थिति:** अनिश्चित"))
        st.write(
            tr(language, f"**Expert review required:** {'Yes' if report.expert_review_required else 'No'}",
               f"**विशेषज्ञ समीक्षा आवश्यक:** {'हाँ' if report.expert_review_required else 'नहीं'}")
        )

        if report.expert_review_required:
            st.warning(tr(language, "Expert review is required. No expert review or consultation has "
                       "been completed by this application. Do not use the report as authorization for treatment.",
                       "विशेषज्ञ समीक्षा आवश्यक है। इस ऐप ने कोई विशेषज्ञ परामर्श पूरा नहीं किया है। रिपोर्ट को उपचार करने की अनुमति न समझें।"))
        st.subheader(tr(language, "Missing information", "आवश्यक जानकारी"))
        if report.missing_information:
            for item in report.missing_information:
                st.write(f"- {item}")
        else:
            st.caption(tr(language, "No missing information listed.", "कोई अतिरिक्त जानकारी सूचीबद्ध नहीं है।"))

        st.subheader(tr(language, "Follow-up questions", "आगे के सवाल"))
        if report.follow_up_questions:
            for item in report.follow_up_questions:
                st.write(f"- {item}")
        else:
            st.caption(tr(language, "No follow-up questions listed.", "कोई आगे का सवाल सूचीबद्ध नहीं है।"))

        if report.treatment_recommendation is not None:
            st.warning("Treatment recommendation unexpectedly present.")

        st.subheader(tr(language, "Retrieved evidence", "प्राप्त कृषि संदर्भ"))
        if report.retrieved_evidence:
            for number, evidence in enumerate(report.retrieved_evidence, start=1):
                with st.expander(
                    f"Evidence {number}: {evidence.source_id} — {evidence.document_name} "
                    f"{'note section' if evidence.source_id.startswith('CLOUD-') else 'page'} {evidence.page_start}"
                ):
                    st.write(evidence.text)
                    if evidence.source_id.startswith("CLOUD-"):
                        st.caption("Original diagnostic summary, not a quotation; expert review pending.")
                        st.link_button("Read original source", evidence.source_url)
                    st.caption(
                        f"Review: {evidence.review_status} • "
                        f"License: {evidence.license_status}"
                    )
        else:
            st.caption(tr(language, "No retrieved evidence was attached.", "कोई कृषि संदर्भ नहीं जोड़ा गया है।"))
