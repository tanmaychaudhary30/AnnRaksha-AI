import streamlit as st

from tools.category_rules import check_category
from tools.schemas import InvestigationReport


def render_demo_notice() -> None:
    st.markdown(
        '<div class="annraksha-demo">'
        "<strong>Demo report:</strong> These values are illustrative placeholders "
        "and are not actual AI output or agricultural evidence."
        "</div>",
        unsafe_allow_html=True,
    )


def render_investigation_report(report: InvestigationReport) -> None:
    st.caption("No confirmed diagnosis is shown.")

    observation_tab, cause_tab, details_tab = st.tabs(
        ["Observations", "Possible causes", "Investigation details"]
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
            st.subheader("Farmer-reported symptoms")
            if farmer_observations:
                for item in farmer_observations:
                    st.write(f"- {item.symptom}")
            else:
                st.caption("No farmer-reported symptoms in this report.")

        with right:
            st.subheader("Visual observations")
            if image_observations:
                for item in image_observations:
                    st.write(f"- {item.symptom}")
            else:
                st.caption("No image-derived observations in this report.")

    with cause_tab:
        if not report.possible_causes:
            st.info("No possible causes were generated.")

        for index, cause in enumerate(report.possible_causes, start=1):
            with st.expander(
                f"{index}. {cause.cause}",
                expanded=index == 1,
            ):
                st.write(f"**Category:** {cause.category}")
                st.write(f"**Evidence strength:** {cause.evidence_strength}")
                st.write(f"**Unconfirmed:** {'Yes' if cause.unconfirmed else 'No'}")

                category_result = check_category(cause)
                st.caption(
                    f"Category rule: {category_result['status']} — "
                    f"{category_result['message']}"
                )

                st.write("**Supporting evidence**")
                if cause.supporting_evidence:
                    for evidence in cause.supporting_evidence:
                        st.write(f"- {evidence}")
                else:
                    st.caption("No supporting evidence listed.")

                st.write("**Contradicting evidence**")
                if cause.contradicting_evidence:
                    for evidence in cause.contradicting_evidence:
                        st.write(f"- {evidence}")
                else:
                    st.caption("No contradicting evidence listed.")

    with details_tab:
        if report.agent_trace:
            with st.expander("Agent workflow and validation"):
                for step in report.agent_trace:
                    st.write(f"**{step.role}:** {step.action}")
                    st.caption(step.outcome)
                if report.image_quality:
                    st.write(f"**Image quality:** {report.image_quality}")
                for note in report.validation_notes:
                    st.write(f"- {note}")
        st.subheader("Uncertainty and escalation")
        st.write(f"**Diagnosis status:** {report.diagnosis_status}")
        st.write(
            "**Expert review required:** "
            f"{'Yes' if report.expert_review_required else 'No'}"
        )

        if report.expert_review_required:
            st.warning("Expert review is required. No expert review or consultation has "
                       "been completed by this application. Do not use the report as "
                       "authorization for treatment.")
        st.subheader("Missing information")
        if report.missing_information:
            for item in report.missing_information:
                st.write(f"- {item}")
        else:
            st.caption("No missing information listed.")

        st.subheader("Follow-up questions")
        if report.follow_up_questions:
            for item in report.follow_up_questions:
                st.write(f"- {item}")
        else:
            st.caption("No follow-up questions listed.")

        if report.treatment_recommendation is not None:
            st.warning("Treatment recommendation unexpectedly present.")

        st.subheader("Retrieved evidence")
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
            st.caption("No retrieved evidence was attached.")
