import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from services.auth import get_current_user, is_development_mode


class HostedDemoAuthTests(unittest.TestCase):
    def test_dev_login_cannot_bypass_hosted_gate(self):
        with patch.dict(os.environ, {"ANNRAKSHA_HOSTED_DEMO": "true", "ANNRAKSHA_DEV_MODE": "true"}, clear=True), patch("services.auth.st") as st:
            st.session_state = {"dev_user": {"id": "fake"}}
            st.user = SimpleNamespace(is_logged_in=False)
            self.assertFalse(is_development_mode())
            self.assertIsNone(get_current_user())

    def test_verified_allowlisted_account_only(self):
        with patch.dict(os.environ, {"ANNRAKSHA_HOSTED_DEMO": "true", "ANNRAKSHA_DEMO_ALLOWED_EMAILS": "approved@example.com"}, clear=True), patch("services.auth.st") as st:
            for email, verified, allowed in (("APPROVED@example.com", True, True), ("other@example.com", True, False), ("approved@example.com", False, False)):
                st.user = SimpleNamespace(is_logged_in=True, email=email, email_verified=verified, sub="sample-id")
                self.assertEqual(get_current_user() is not None, allowed)

    def test_empty_allowlist_denies_access(self):
        with patch.dict(os.environ, {"ANNRAKSHA_HOSTED_DEMO": "true"}, clear=True), patch("services.auth.st") as st:
            st.user = SimpleNamespace(is_logged_in=True, email="approved@example.com", email_verified=True, sub="sample-id")
            self.assertIsNone(get_current_user())

    def test_hosted_account_without_stable_subject_is_denied(self):
        with patch.dict(os.environ, {"ANNRAKSHA_HOSTED_DEMO": "true", "ANNRAKSHA_DEMO_ALLOWED_EMAILS": "approved@example.com"}, clear=True), patch("services.auth.st") as st:
            st.user = SimpleNamespace(is_logged_in=True, email="approved@example.com", email_verified=True)
            self.assertIsNone(get_current_user())

    def test_beta_verified_new_account_and_restricted_rollback(self):
        env = {"ANNRAKSHA_ACCESS_MODE":"public_beta", "ANNRAKSHA_HOSTED_DEMO":"true",
               "ANNRAKSHA_MODEL_BACKEND":"gemini", "ANNRAKSHA_DB_BACKEND":"postgres",
               "ANNRAKSHA_DEMO_ALLOWED_EMAILS":"approved@example.invalid"}
        with patch.dict(os.environ, env, clear=True), patch("services.auth.st") as st:
            st.user = SimpleNamespace(is_logged_in=True, email="new@example.invalid", email_verified=True, sub="new-id")
            self.assertEqual(get_current_user()["id"], "new-id")
            st.user.email_verified = False
            self.assertIsNone(get_current_user())
            st.user.email_verified = True
            st.user.sub = None
            self.assertIsNone(get_current_user())
            st.user.sub = "new-id"
            os.environ["ANNRAKSHA_ACCESS_MODE"] = "restricted"
            self.assertIsNone(get_current_user())

    def test_beta_invalid_backend_or_mode_denies_access(self):
        with patch.dict(os.environ, {"ANNRAKSHA_ACCESS_MODE":"public_beta",
                                     "ANNRAKSHA_DEV_MODE":"true"}, clear=True), patch("services.auth.st") as st:
            st.user = SimpleNamespace(is_logged_in=True, email="new@example.invalid", email_verified=True, sub="new-id")
            self.assertIsNone(get_current_user())
            self.assertFalse(is_development_mode())
            os.environ["ANNRAKSHA_ACCESS_MODE"] = "typo"
            self.assertIsNone(get_current_user())
