from tools.model_client import model_label
from datetime import datetime

import streamlit as st

from components.cards import render_crop_chips, render_metric_cards
from components.layout import render_page_header, render_status_chip
from services.crop_catalog import CROP_LABELS
from services.database import Database


def _render_hero() -> None:
    st.markdown(
        """
        <div class="annraksha-hero">
          <h1>Welcome to AnnRaksha AI</h1>
          <p>
            A decision-support platform for investigating crop-health problems
            with farmer observations, crop images and traceable agricultural
            knowledge.
          </p>
          <p><strong>हर फसल की सेहत, अब AI की नज़र में।</strong></p>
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
            with st.container(border=True):
                st.subheader(investigation["id"])
                st.write(f"**Crop:** {CROP_LABELS[investigation['crop']]}")
                st.write(f"**Status:** {investigation['status']}")
                st.write(f"**Created:** {investigation['created_at']}")
                render_status_chip("Saved", tone="success")


def render() -> None:
    render_page_header(
        "Crop health decisions, made clearer",
        "Explore supported crops, review source coverage and begin a "
        "farmer-focused crop-health investigation.",
        eyebrow="Dashboard",
    )
    _render_hero()
    _render_stats()
    st.markdown(
        '<div class="annraksha-row-gap" aria-hidden="true"></div>',
        unsafe_allow_html=True,
    )

    left, right = st.columns([1.25, 1])
    with left:
        with st.container(border=True):
            _render_supported_crops()
    with right:
        with st.container(border=True):
            st.subheader("Start an investigation")
            st.write(
                "Upload crop images and record the farmer's problem, fertilizer "
                "history, irrigation details and symptom progression."
            )
            render_status_chip(model_label(), tone="success")
            st.page_link(
                "pages/new_investigation.py",
                label="Start new investigation",
                icon=":material/add_circle:",
                width="stretch",
            )

    with st.container(border=True):
        _render_recent_cases()

    st.caption(
        f"Platform shell refreshed {datetime.now().strftime('%d %b %Y, %H:%M')}"
    )


render()
