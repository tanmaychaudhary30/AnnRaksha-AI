"""Bind the provider request guard to the authenticated, admitted session."""
from contextlib import contextmanager

from services.database import DatabaseUnavailableError
from services.public_beta import BetaLimits, BetaPolicyError, reserve_request
from tools.model_client import GeminiClient, ModelConfigurationError, ModelInferenceError


def session_request_guard():
    import streamlit as st
    from services.auth import get_current_user
    try:
        limits = BetaLimits.load()
    except BetaPolicyError as error:
        raise ModelConfigurationError(str(error)) from None
    user = get_current_user()
    database = st.session_state.get("database")
    if (not user or not database or database.backend != "postgres"
            or getattr(database, "_farmer_id", None) != user["id"]
            or st.session_state.get("beta_assent") != user["id"]):
        raise ModelConfigurationError("Verified and consented public beta session required.")

    @contextmanager
    def guard():
        try:
            with reserve_request(database, limits):
                yield
        except (BetaPolicyError, DatabaseUnavailableError) as error:
            message = str(error) if isinstance(error, BetaPolicyError) else "Public beta quota storage unavailable."
            raise ModelInferenceError(message) from None

    return guard


def create_beta_client():
    # Bound HTTP phase timeouts well below the abandoned lease expiry.
    return GeminiClient(timeout_seconds=90, request_guard=session_request_guard())
