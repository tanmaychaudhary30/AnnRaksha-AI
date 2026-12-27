import streamlit as st

from components.layout import render_page_header
from services.database import Database
from services.public_beta import public_beta_enabled


def render() -> None:
    render_page_header(
        "Farmer Profile",
        "Keep your profile details up to date.",
        eyebrow="Your account",
    )

    database: Database = st.session_state["database"]
    farmer_id = st.session_state["farmer_id"]
    farmer = database.get_farmer(farmer_id)

    with st.form("farmer_profile"):
        name = st.text_input("Name", farmer["name"])
        phone = "" if public_beta_enabled() else st.text_input("Phone number", farmer.get("phone") or "")
        language = st.selectbox(
            "Preferred language",
            options=["en", "hi"],
            index=0 if farmer["language"] == "en" else 1,
            format_func=lambda value: "English" if value == "en" else "Hindi",
        )
        district = st.text_input("District", farmer.get("district") or "")
        state = st.text_input("State", farmer.get("state") or "")
        submitted = st.form_submit_button("Save profile", width="stretch")

    if submitted:
        database.update_farmer(
            farmer_id,
            name=name,
            phone=phone,
            language=language,
            district=district,
            state=state,
        )
        st.success("Profile saved.")


render()
