"""Opt-in, sample-only beta; policy caps shared hosted requests in PostgreSQL."""
from contextlib import contextmanager
from dataclasses import dataclass
import os
from uuid import uuid4

from components.public_links import render_public_links
from services.database import DatabaseUnavailableError


class BetaPolicyError(ValueError):
    pass


def access_mode():
    return os.getenv("ANNRAKSHA_ACCESS_MODE", "restricted").strip().lower()


def public_beta_enabled():
    return access_mode() == "public_beta"


def valid_beta_environment():
    return (os.getenv("ANNRAKSHA_HOSTED_DEMO", "").strip().lower() in {"true", "1", "yes"}
            and os.getenv("ANNRAKSHA_DB_BACKEND", "").strip().lower() == "postgres"
            and os.getenv("ANNRAKSHA_MODEL_BACKEND", "").strip().lower() == "gemini")


@dataclass(frozen=True)
class BetaLimits:
    accounts: int
    per_user_day: int
    global_day: int
    global_minute: int
    global_total: int

    @classmethod
    def load(cls):
        if not valid_beta_environment():
            raise BetaPolicyError("Public beta requires hosted demo, PostgreSQL and Gemini.")
        keys = ("ACCOUNTS", "USER_DAY", "GLOBAL_DAY", "GLOBAL_MINUTE", "GLOBAL_TOTAL")
        try:
            vals = [int(os.environ["ANNRAKSHA_BETA_" + k]) for k in keys]
        except (KeyError, ValueError):
            raise BetaPolicyError("Public beta usage limits are not configured.") from None
        if any(x < 1 for x in vals) or any(x > cap for x, cap in zip(vals, (100, 30, 500, 20, 1000))):
            raise BetaPolicyError("Public beta usage limits are outside the supported range.")
        a, u, d, m, t = vals
        if not (m <= d <= t and u <= d):
            raise BetaPolicyError("Public beta usage limits are inconsistent.")
        return cls(*vals)


def admit(database, limits):
    """Call only after verified Google identity and explicit session assent."""
    if database.backend != "postgres":
        raise BetaPolicyError("Public beta requires persistent storage.")
    with database._operation():
        row = database.connection.execute(
            "SELECT annraksha.beta_admit(?) AS admitted", (limits.accounts,)
        ).fetchone()
    if not row or row["admitted"] is not True:
        raise BetaPolicyError("Public beta has reached its participant capacity.")


@contextmanager
def reserve_request(database, limits):
    """Count every outgoing attempt, including failure; hold one shared lease."""
    if database.backend != "postgres":
        raise BetaPolicyError("Public beta requires persistent storage.")
    request_id = uuid4().hex
    with database._operation():
        row = database.connection.execute(
            "SELECT annraksha.beta_reserve(?, ?, ?, ?, ?) AS status",
            (request_id, limits.per_user_day, limits.global_day,
             limits.global_minute, limits.global_total)
        ).fetchone()
    if not row or row["status"] != "ok":
        raise BetaPolicyError("Public beta AI capacity is temporarily unavailable. Please try later.")
    try:
        yield
    finally:
        # If release fails, the bounded lease expires without refunding usage.
        try:
            with database._operation():
                database.connection.execute("SELECT annraksha.beta_release(?)", (request_id,))
        except DatabaseUnavailableError:
            pass


def render_beta_gate(user, database):
    """No profile or model access before explicit eligibility and sample-only consent."""
    import streamlit as st
    limits = BetaLimits.load()
    import re
    contact = os.getenv("ANNRAKSHA_BETA_CONTACT", "").strip()
    if not re.fullmatch(r"[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+", contact) or len(contact) > 254 or contact.lower().endswith(".invalid"):
        raise BetaPolicyError("Public beta support contact is not configured.")
    if st.session_state.get("beta_assent") != user["id"]:
        st.title("AnnRaksha AI — public beta")
        render_public_links(st)
        st.write("Restricted-capacity professional capstone demonstration for adults in India. "
                 "This is not agricultural diagnosis or treatment advice.")
        st.write("Your Google account identity and sample case records are stored in PostgreSQL. "
                 "If you request AI analysis, sample descriptions, photos or recordings may be sent "
                 "to Google; unpaid API content may be reviewed and used to improve services. "
                 "Do not provide personal, confidential or real farm information.")
        st.caption("Use synthetic cases and non-sensitive sample photos only. "
                   "Contact the app owner to request deletion of your demo records.")
        st.text("Support / data deletion: " + contact)
        st.markdown("[Gemini API terms](https://ai.google.dev/gemini-api/terms)")
        if st.button("Sign out", key="beta_gate_logout"):
            st.session_state.clear()
            st.logout()
            st.stop()
        assent = st.checkbox("I am at least 18, in India, using this for a professional capstone "
                             "demonstration, and agree to sample-only use.", key="beta_assent_checkbox")
        if not st.button("Continue to beta", disabled=not assent):
            st.stop()
        if assent is not True:
            st.stop()
    admit(database, limits)
    st.session_state["beta_assent"] = user["id"]
