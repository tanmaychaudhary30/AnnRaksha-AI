import streamlit as st
import sqlite3

from components.navigation import render_sidebar_brand, render_sidebar_navigation
from components.style import apply_global_styles
from services.auth import get_current_user, render_auth_gate, is_hosted_demo
from services.database import DatabaseAccessError, DatabaseUnavailableError
from services.postgres import open_database
from services.review_access import review_available
from services.public_beta import public_beta_enabled, render_beta_gate, BetaPolicyError


st.set_page_config(
    page_title="AnnRaksha AI",
    page_icon="assets/annraksha_mark.svg",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_global_styles()
render_sidebar_brand()

# Register every route before auth can stop execution. No protected page is run yet.
dashboard = st.Page(
    "views/dashboard.py",
    title="Dashboard",
    icon=":material/home:",
    default=True,
)
new_investigation = st.Page(
    "views/new_investigation.py",
    url_path="new_investigation",
    title="New Investigation",
    icon=":material/add_circle:",
)
investigation_results = st.Page(
    "views/investigation_results.py",
    url_path="investigation_results",
    title="Investigation Results",
    icon=":material/analytics:",
)
knowledge_base = st.Page(
    "views/knowledge_base.py",
    url_path="knowledge_base",
    title="Knowledge Base",
    icon=":material/library_books:",
)
case_history = st.Page(
    "views/case_history.py",
    url_path="case_history",
    title="Case History",
    icon=":material/history:",
)
profile = st.Page(
    "views/profile.py",
    url_path="profile",
    title="Farmer Profile",
    icon=":material/person:",
)
fields = st.Page(
    "views/fields.py",
    url_path="fields",
    title="Crop & Field Records",
    icon=":material/agriculture:",
)
health_passport = st.Page(
    "views/health_passport.py",
    url_path="health_passport",
    title="Crop Health Passport",
    icon=":material/monitor_heart:",
)

expert_review = st.Page(
    "views/expert_review.py",
    url_path="expert_review",
    title="Expert Review",
    icon=":material/fact_check:",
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

navigation = st.navigation([*platform_pages, expert_review], position="hidden")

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
    if public_beta_enabled():
        render_beta_gate(current_user, database)
    farmer = database.ensure_farmer(current_user)
except BetaPolicyError as error:
    if database is not None:
        database.close()
    st.error(str(error))
    if st.button("Sign out", key="beta_denied_logout"):
        st.session_state.clear()
        st.logout()
    st.stop()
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
st.session_state["auth_user"] = current_user

if is_hosted_demo():
    storage_message = (
        "Completed records use persistent PostgreSQL storage. Unfinished investigations can be lost on restart."
        if database.backend == "postgres" else
        "Case history may be lost on a hosting restart."
    )
    st.info(("Public beta" if public_beta_enabled() else "Capstone cloud demo") + " • use non-sensitive sample data only. " + storage_message
            + " Agricultural evidence is limited and requires expert review.")
    st.sidebar.caption("Storage: " + ("Cloud PostgreSQL" if database.backend == "postgres" else "Temporary SQLite"))
    if st.sidebar.button("Sign out", key="annraksha_signout"):
        database.close()
        st.session_state.clear()
        st.logout()
        st.stop()

render_sidebar_navigation(
    [*platform_pages, expert_review] if review_available(database) else platform_pages,
    navigation,
)

try:
    navigation.run()
except (sqlite3.Error, DatabaseAccessError, DatabaseUnavailableError):
    st.error("The configured database could not complete this request. Please retry; "
             "no alternate database was selected.")