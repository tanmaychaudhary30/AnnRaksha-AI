import streamlit as st
import sqlite3

from components.navigation import render_sidebar_brand, render_sidebar_navigation
from components.style import apply_global_styles
from services.auth import get_current_user, render_auth_gate, is_hosted_demo
from services.database import DatabaseAccessError, DatabaseUnavailableError
from services.postgres import open_database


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
    st.stop()

# Never retain previous-account form values, images, or pending reports.
previous_db = st.session_state.pop("database", None)
if previous_db is not None:
    previous_db.close()
if st.session_state.get("farmer_id") not in (None, current_user["id"]):
    st.session_state.clear()

database = None
try:
    database = open_database(current_user)
    farmer = database.ensure_farmer(current_user)
except (sqlite3.Error, DatabaseAccessError, DatabaseUnavailableError):
    if database is not None:
        database.close()
    st.error(
        "The configured database is unavailable. Please check the database "
        "configuration and try again."
    )
    st.stop()
st.session_state["farmer_id"] = farmer["id"]
st.session_state["database"] = database

if is_hosted_demo():
    storage_message = (
        "Completed records use persistent PostgreSQL storage. Unfinished investigations can be lost on restart."
        if database.backend == "postgres" else
        "Case history may be lost on a hosting restart."
    )
    st.info("Capstone cloud demo • use non-sensitive sample data only. " + storage_message
            + " Agricultural evidence is limited and requires expert review.")
    st.sidebar.caption("Storage: " + ("Cloud PostgreSQL" if database.backend == "postgres" else "Temporary SQLite"))
    if st.sidebar.button("Sign out", key="annraksha_signout"):
        database.close()
        st.session_state.clear()
        st.logout()
        st.stop()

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
try:
    navigation.run()
except (sqlite3.Error, DatabaseAccessError, DatabaseUnavailableError):
    st.error("The configured database could not complete this request. Please retry; "
             "no alternate database was selected.")