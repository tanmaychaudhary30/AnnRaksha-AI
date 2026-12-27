import os
from typing import Any

import streamlit as st

from components.public_links import render_public_links
from services.public_beta import access_mode, public_beta_enabled, valid_beta_environment


def is_hosted_demo() -> bool:
    return os.getenv("ANNRAKSHA_HOSTED_DEMO", "").strip().lower() in {"1", "true", "yes"}


def _allowed_emails() -> set[str]:
    return {email.strip().lower() for email in os.getenv("ANNRAKSHA_DEMO_ALLOWED_EMAILS", "").split(",") if email.strip()}


def is_development_mode() -> bool:
    if is_hosted_demo() or access_mode() != "restricted":
        return False
    return os.getenv("ANNRAKSHA_DEV_MODE", "").lower() in {
        "1",
        "true",
        "yes",
    }


def _oauth_configured() -> bool:
    try:
        auth = st.secrets.get("auth")
        required = (
            "redirect_uri",
            "cookie_secret",
            "client_id",
            "client_secret",
            "server_metadata_url",
        )
        return bool(
            auth
            and all(auth.get(key) for key in required)
        )
    except Exception:
        return False


def get_current_user() -> dict[str, Any] | None:
    if access_mode() not in {"restricted", "public_beta"} or (public_beta_enabled() and not valid_beta_environment()):
        return None
    if is_development_mode():
        user = st.session_state.get("dev_user")
        if isinstance(user, dict):
            return user
        return None

    if getattr(st.user, "is_logged_in", False):
        if is_hosted_demo():
            email = str(getattr(st.user, "email", "") or "").strip().lower()
            verified = getattr(st.user, "email_verified", False)
            if (verified is not True or not email or
                    (not public_beta_enabled() and email not in _allowed_emails())):
                return None
        if is_hosted_demo() and not getattr(st.user, "sub", None):
            return None
        user_id = getattr(st.user, "sub", None) or getattr(
            st.user,
            "email",
            None,
        )
        if not user_id:
            return None
        return {
            "id": str(user_id),
            "email": str(getattr(st.user, "email", "") or ""),
            "email_verified": getattr(st.user, "email_verified", False) is True,
            "name": str(getattr(st.user, "name", "") or ""),
            "picture": getattr(st.user, "picture", None),
        }
    return None


def render_auth_gate() -> dict[str, Any] | None:
    user = get_current_user()
    if user:
        return user

    st.title("AnnRaksha AI")
    render_public_links(st)
    if access_mode() not in {"restricted", "public_beta"} or (public_beta_enabled() and not valid_beta_environment()):
        st.error("Access configuration is invalid. Contact the app owner.")
        st.stop()
        return None
    if public_beta_enabled():
        st.write("Sign in with a verified Google account to access the limited sample-only beta.")
        if getattr(st.user, "is_logged_in", False):
            st.warning("This account could not be verified. Sign out and try again.")
            if st.button("Sign out"):
                st.logout()
            st.stop()
            return None
    elif is_hosted_demo():
        st.write("Sign in with an approved Google account to access the capstone demo.")
        st.caption("Use non-sensitive sample data only. Sign-in account information is stored with the profile.")
        if not _allowed_emails():
            st.error("The demo access list is not configured.")
            st.stop()
            return None
        if getattr(st.user, "is_logged_in", False):
            st.warning("This Google account is not approved for the demo.")
            if st.button("Sign out"):
                st.logout()
            st.stop()
            return None
    else:
        st.write(
            "Sign in to keep your crop investigations private and available "
            "across sessions."
        )

    if is_development_mode():
        st.warning(
            "DEVELOPMENT MODE — this is not production authentication. "
            "Use only on a trusted local machine."
        )
        with st.form("development_login"):
            name = st.text_input("Development farmer name", "Local Farmer")
            email = st.text_input(
                "Development email",
                "local@example.com",
            )
            submitted = st.form_submit_button("Continue in development mode")
        if submitted:
            st.session_state["dev_user"] = {
                "id": f"dev-{email.strip().lower()}",
                "email": email.strip(),
                "name": name.strip() or "Local Farmer",
                "picture": None,
            }
            st.rerun()
        st.stop()

    if not _oauth_configured():
        st.error(
            "Google OAuth is not configured. Add Streamlit auth secrets "
            "or explicitly enable development mode."
        )
        st.stop()

    if st.button("Sign in with Google", type="primary", width="stretch"):
        st.login()
    st.stop()
