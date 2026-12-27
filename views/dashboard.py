from tools.model_client import model_label

import streamlit as st

from components.cards import render_crop_chips, render_metric_cards
from components.layout import render_status_chip
from services.crop_catalog import CROP_LABELS
from services.database import Database


def _render_hero() -> None:
    st.markdown(
        """
        <div class="annraksha-hero">
          <div class="annraksha-kicker">AnnRaksha AI · Dashboard</div>
          <h1>Crop health decisions, made clearer.</h1>
          <p>
            A decision-support platform for investigating crop-health problems
            with farmer observations, crop images and traceable agricultural
            knowledge.
          </p>
          <p class="hero-tagline" lang="hi">हर फसल की सेहत, अब AI की नज़र में।</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_stats() -> None:
    database: Database = st.session_state["database"]
    farmer_id = st.session_state["farmer_id"]
    fields = database.list_fields(farmer_id)
    investigations = database.list_investigations(farmer_id)

    st.subheader("Platform overview")
    render_metric_cards([
        (
            "Supported crops",
            "6",
            "Rice, wheat, tomato, maize, gram and mustard",
        ),
        (
            "Crop / field records",
            str(len(fields)),
            "Fields and plots saved for this farmer",
        ),
        (
            "Investigations",
            str(len(investigations)),
            "Completed reports saved",
        ),
        (
            "Latest status",
            investigations[0]["status"] if investigations else "No cases",
            "Most recent investigation",
        ),
    ])


def _render_supported_crops() -> None:
    st.subheader("Supported crop coverage")
    render_crop_chips(list(CROP_LABELS.values()))
    st.caption(
        "Coverage is uneven across crops. The platform does not imply "
        "equivalent diagnostic evidence for every crop."
    )


def _render_recent_cases() -> None:
    st.subheader("Recent investigations")
    database: Database = st.session_state["database"]
    farmer_id = st.session_state["farmer_id"]
    investigations = database.list_investigations(farmer_id)
    if not investigations:
        st.info("No investigations have been saved yet.")
        return

    columns = st.columns(2)
    for index, investigation in enumerate(investigations[:4]):
        with columns[index % 2]:
            with st.container(border=True, key=f"glass_panel_recent_{index}"):
                st.subheader(investigation["id"])
                st.write(f"**Crop:** {CROP_LABELS[investigation['crop']]}")
                st.write(f"**Status:** {investigation['status']}")
                st.write(f"**Created:** {investigation['created_at']}")
                render_status_chip("Saved", tone="success")


def render() -> None:
    _render_hero()
    start, history = st.columns(2)
    with start:
        if st.button("Start new investigation", type="primary", width="stretch"):
            st.switch_page("views/new_investigation.py")
    with history:
        st.page_link(
            "views/case_history.py", label="View case history",
            icon=":material/history:", width="stretch",
        )
    _render_stats()
    left, right = st.columns([1.25, 1])
    with left:
        with st.container(border=True, key="glass_panel_supported_crops"):
            _render_supported_crops()
    with right:
        with st.container(border=True, key="glass_panel_model"):
            st.subheader("Investigation model")
            render_status_chip(model_label(), tone="success")
            st.caption("Image and text analysis with retrieved crop evidence. Results remain unconfirmed.")
            st.page_link(
                "views/knowledge_base.py", label="Explore knowledge base",
                icon=":material/library_books:", width="stretch",
            )

    with st.container(border=True, key="glass_panel_recent_cases"):
        _render_recent_cases()


render()
