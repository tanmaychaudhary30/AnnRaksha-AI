import streamlit as st

from components.layout import render_page_header, render_status_chip
from services.crop_catalog import CROP_LABELS
from services.database import Database


def _empty_state() -> None:
    st.markdown(
        '<div class="annraksha-empty">'
        "<strong>No investigation records yet.</strong><br>"
        "Start a new investigation to create your first case record."
        "</div>",
        unsafe_allow_html=True,
    )
    st.page_link(
        "views/new_investigation.py",
        label="Create the first investigation",
        icon=":material/add_circle:",
    )


def render() -> None:
    render_page_header(
        "Case History",
        "Review investigation records saved for this farmer.",
        eyebrow="Submitted cases",
    )

    database: Database = st.session_state["database"]
    farmer_id = st.session_state["farmer_id"]
    cases = database.list_investigations(farmer_id)
    if not cases:
        _empty_state()
        return

    search = st.text_input(
        "Search case ID or problem",
        placeholder="Enter a case ID or keyword",
    )
    crop_filter = st.selectbox(
        "Filter by crop",
        options=["All crops", *CROP_LABELS.values()],
    )
    status_filter = st.selectbox(
        "Filter by status",
        options=[
            "All statuses",
            "Completed — investigation report available",
        ],
    )

    filtered = cases
    if search.strip():
        query = search.strip().lower()
        filtered = [
            case for case in filtered
            if query in case["id"].lower()
            or query in case["problem_description"].lower()
        ]
    if crop_filter != "All crops":
        filtered = [
            case for case in filtered
            if CROP_LABELS[case["crop"]] == crop_filter
        ]
    if status_filter != "All statuses":
        filtered = [
            case for case in filtered
            if case["status"] == status_filter
        ]

    if not filtered:
        st.info("No cases match the selected filters.")
        return

    for index, case in enumerate(filtered):
        with st.container(border=True, key=f"glass_panel_case_{index}"):
            left, right = st.columns([3, 1])
            with left:
                st.subheader(case["id"])
                st.write(
                    f"{CROP_LABELS[case['crop']]} • "
                    f"{case['created_at']}"
                )
            with right:
                render_status_chip("Completed", tone="success")
            st.caption(
                f"{case['problem_description'][:140]}"
            )

    selected_id = st.selectbox(
        "View case details",
        options=[case["id"] for case in filtered],
    )
    case = next(
        item for item in filtered if item["id"] == selected_id
    )

    with st.container(border=True, key="glass_panel_case_detail"):
        st.subheader(f"Case {case['id']}")
        st.write(f"**Crop:** {CROP_LABELS[case['crop']]}")
        st.write(f"**Status:** {case['status']}")
        st.write(f"**Submitted:** {case['created_at']}")
        st.write(f"**Problem:** {case['problem_description']}")
        st.write(
            f"**Fertilizer history:** "
            f"{case['fertilizer_history'] or 'Not provided'}"
        )
        st.write(
            f"**Irrigation:** "
            f"{case['irrigation_information'] or 'Not provided'}"
        )
        st.write(
            f"**Symptom progression:** "
            f"{case['symptom_progression'] or 'Not provided'}"
        )
        st.write(
            "**Affected parts:** "
            + (", ".join(case["affected_parts"]) or "Not provided")
        )
        images = database.get_investigation_images(
            farmer_id,
            case["id"],
        )
        st.write(
            "**Uploaded images:** "
            + (
                ", ".join(item["original_name"] for item in images)
                or "None"
            )
        )
        if case["report"]:
            if st.button(
                "Open investigation report",
                key=f"open-{case['id']}",
            ):
                st.session_state["selected_investigation_id"] = case["id"]
                st.switch_page("views/investigation_results.py")


render()
