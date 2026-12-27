import streamlit as st

from components.layout import render_page_header
from services.crop_catalog import CROP_LABELS, crop_choices, crop_value
from services.database import Database


def render() -> None:
    render_page_header(
        "Crop & Field Records",
        "Create a field or plot record before starting an investigation.",
        eyebrow="Growing season",
    )

    database: Database = st.session_state["database"]
    farmer_id = st.session_state["farmer_id"]

    with st.form("create_field"):
        name = st.text_input("Field or plot name")
        crop_label = st.selectbox(
            "Crop",
            options=crop_choices(),
            index=None,
            placeholder="Choose a crop",
        )
        location = st.text_input("Village or location")
        area = st.text_input("Area (optional)")
        season = st.selectbox(
            "Season",
            options=["Kharif", "Rabi", "Zaid", "Other"],
        )
        growing_season = st.text_input("Growing season", "2026-27")
        details = st.text_area("Crop details", height=90)
        submitted = st.form_submit_button("Save crop/field record", width="stretch")

    if submitted:
        if not name.strip() or crop_label is None:
            st.error("Enter a field name and choose a crop.")
        else:
            database.create_field(
                farmer_id,
                name=name,
                crop=crop_value(crop_label),
                location=location,
                area=area,
                season=season,
                growing_season=growing_season,
                details=details,
            )
            st.success("Crop/field record saved.")

    st.subheader("Saved crop/field records")
    fields = database.list_fields(farmer_id)
    if not fields:
        st.info("No crop/field records yet.")
        return

    for index, field in enumerate(fields):
        with st.container(border=True, key=f"glass_panel_field_{index}"):
            st.subheader(field["name"])
            st.write(f"**Crop:** {CROP_LABELS[field['crop']]}")
            st.write(f"**Location:** {field['location'] or 'Not provided'}")
            st.write(f"**Season:** {field['season']} • {field['growing_season']}")
            st.write(f"**Details:** {field['details'] or 'Not provided'}")


render()
