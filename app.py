import streamlit as st
import sqlite3

from components.navigation import render_sidebar_brand, render_sidebar_navigation
from components.style import apply_global_styles
from services.auth import get_current_user, render_auth_gate, is_hosted_demo
from services.database import Database, DatabaseAccessError


st.set_page_config(
    page_title="AnnRaksha AI",
    page_icon="assets/annraksha_mark.svg",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_global_styles()
render_sidebar_brand()

current_user = get_current_user()
if current_user is None:
    render_auth_gate()

try:
    database = Database()
    farmer = database.ensure_farmer(current_user)
except (sqlite3.Error, DatabaseAccessError):
    st.error(
        "The local database is unavailable. Please check the database "
        "configuration and try again."
    )
    st.stop()
st.session_state["farmer_id"] = farmer["id"]
st.session_state["database"] = database

if is_hosted_demo():
    st.info("Capstone cloud demo • use non-sensitive sample data only. Case history may be lost on a hosting restart. Agricultural evidence is limited and requires expert review.")

dashboard = st.Page(
    "pages/dashboard.py",
    title="Dashboard",
    icon=":material/home:",
    default=True,
)
new_investigation = st.Page(
    "pages/new_investigation.py",
    title="New Investigation",
    icon=":material/add_circle:",
)
investigation_results = st.Page(
    "pages/investigation_results.py",
    title="Investigation Results",
    icon=":material/analytics:",
)
knowledge_base = st.Page(
    "pages/knowledge_base.py",
    title="Knowledge Base",
    icon=":material/library_books:",
)
case_history = st.Page(
    "pages/case_history.py",
    title="Case History",
    icon=":material/history:",
)
profile = st.Page(
    "pages/profile.py",
    title="Farmer Profile",
    icon=":material/person:",
)
fields = st.Page(
    "pages/fields.py",
    title="Crop & Field Records",
    icon=":material/agriculture:",
)
health_passport = st.Page(
    "pages/health_passport.py",
    title="Crop Health Passport",
    icon=":material/monitor_heart:",
)

platform_pages = [
    dashboard,
    new_investigation,
    investigation_results,
    knowledge_base,
    case_history,
    profile,
    fields,
    health_passport,
]

render_sidebar_navigation(platform_pages)

navigation = st.navigation(
    platform_pages
)
navigation.run()