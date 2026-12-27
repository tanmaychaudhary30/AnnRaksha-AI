"""Offline policy and quota orchestration tests; PostgreSQL execution is separate."""
from contextlib import nullcontext
import os
import unittest
from unittest.mock import MagicMock, patch

from services.public_beta import (BetaLimits, BetaPolicyError, access_mode,
                                  public_beta_enabled, admit, reserve_request)
from services.database import DatabaseUnavailableError
from services.review_access import reviewer_for

ENV = {"ANNRAKSHA_HOSTED_DEMO":"true", "ANNRAKSHA_MODEL_BACKEND":"gemini",
       "ANNRAKSHA_DB_BACKEND":"postgres", "ANNRAKSHA_ACCESS_MODE":"public_beta",
       "ANNRAKSHA_BETA_ACCOUNTS":"10", "ANNRAKSHA_BETA_USER_DAY":"6",
       "ANNRAKSHA_BETA_GLOBAL_DAY":"12", "ANNRAKSHA_BETA_GLOBAL_MINUTE":"2",
       "ANNRAKSHA_BETA_GLOBAL_TOTAL":"30"}

class BetaPolicyTests(unittest.TestCase):
    def test_restricted_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(access_mode(), "restricted")
            self.assertFalse(public_beta_enabled())

    def test_valid_config(self):
        with patch.dict(os.environ, ENV, clear=True):
            self.assertEqual(BetaLimits.load(), BetaLimits(10,6,12,2,30))

    def test_invalid_config_fails_closed(self):
        for change in ({"ANNRAKSHA_HOSTED_DEMO":"false"}, {"ANNRAKSHA_DB_BACKEND":"sqlite"},
                       {"ANNRAKSHA_MODEL_BACKEND":"ollama"}, {"ANNRAKSHA_BETA_GLOBAL_DAY":"not-a-number"},
                       {"ANNRAKSHA_BETA_GLOBAL_TOTAL":"0"}, {"ANNRAKSHA_BETA_USER_DAY":"13"},
                       {"ANNRAKSHA_BETA_ACCOUNTS":"101"}, {"ANNRAKSHA_BETA_GLOBAL_MINUTE":"13"}):
            with self.subTest(change=change), patch.dict(os.environ, {**ENV, **change}, clear=True):
                with self.assertRaises(BetaPolicyError):
                    BetaLimits.load()

    def test_missing_limit_fails_closed(self):
        with patch.dict(os.environ, {k:v for k,v in ENV.items() if k != "ANNRAKSHA_BETA_GLOBAL_TOTAL"}, clear=True):
            with self.assertRaises(BetaPolicyError):
                BetaLimits.load()

    def test_reviewer_permissions_not_opened(self):
        user = {"id":"subject", "email":"new@example.invalid", "email_verified":True}
        with patch.dict(os.environ, {**ENV, "ANNRAKSHA_EXPERT_REVIEW_ENABLED":"true",
                        "ANNRAKSHA_DEMO_ALLOWED_EMAILS":"approved@example.invalid",
                        "ANNRAKSHA_EXPERT_REVIEWERS":"approved@example.invalid"}, clear=True):
            self.assertEqual(reviewer_for(user), "")
            self.assertEqual(reviewer_for({**user,"email":"approved@example.invalid"}), "approved@example.invalid")

    def setUp(self):
        self.db = MagicMock()
        self.db.backend = "postgres"
        self.db._operation.side_effect = nullcontext
        self.limits = BetaLimits(10,6,12,2,30)

    def test_admission_denial(self):
        self.db.connection.execute.return_value.fetchone.return_value = {"admitted":False}
        with self.assertRaises(BetaPolicyError):
            admit(self.db, self.limits)

    def test_admission_uses_cap(self):
        self.db.connection.execute.return_value.fetchone.return_value = {"admitted":True}
        admit(self.db, self.limits)
        self.db.connection.execute.assert_called_once_with("SELECT annraksha.beta_admit(?) AS admitted", (10,))

    def test_lease_releases_on_failure_and_preserves_error(self):
        self.db.connection.execute.return_value.fetchone.return_value = {"status":"ok"}
        with self.assertRaisesRegex(RuntimeError, "provider failed"):
            with reserve_request(self.db,self.limits):
                raise RuntimeError("provider failed")
        calls = self.db.connection.execute.call_args_list
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0].args[1][0], calls[1].args[1][0])
        self.assertIn("beta_release", calls[1].args[0])

    def test_rejected_request_does_not_enter_provider_or_release(self):
        self.db.connection.execute.return_value.fetchone.return_value = {"status":"busy"}
        with self.assertRaises(BetaPolicyError):
            with reserve_request(self.db,self.limits):
                self.fail("Provider must not run")
        self.db.connection.execute.assert_called_once()

    def test_storage_outage_does_not_enter_provider(self):
        self.db.connection.execute.side_effect = DatabaseUnavailableError("offline")
        with self.assertRaises(DatabaseUnavailableError):
            with reserve_request(self.db,self.limits):
                self.fail("Provider must not run")

    def test_sqlite_rejected(self):
        self.db.backend = "sqlite"
        with self.assertRaises(BetaPolicyError):
            admit(self.db,self.limits)
        with self.assertRaises(BetaPolicyError):
            with reserve_request(self.db,self.limits):
                self.fail("Provider must not run")
        self.db.connection.execute.assert_not_called()

if __name__ == "__main__":
    unittest.main()

class BetaOnboardingTests(unittest.TestCase):
    def setUp(self):
        self.user = {"id": "new-subject"}
        self.db = MagicMock()
        self.st = MagicMock()
        self.st.session_state = {}
        self.st.stop.side_effect = RuntimeError("stop")
        self.env = {**ENV, "ANNRAKSHA_BETA_CONTACT":"support@example.com"}

    def test_no_consent_no_admission(self):
        import sys
        from services.public_beta import render_beta_gate
        self.st.button.return_value = False
        self.st.checkbox.return_value = False
        with patch.dict(os.environ, self.env, clear=True), patch.dict(sys.modules, {"streamlit":self.st}), patch("services.public_beta.admit") as admission:
            with self.assertRaisesRegex(RuntimeError, "stop"):
                render_beta_gate(self.user,self.db)
            admission.assert_not_called()

    def test_consent_admits_current_subject(self):
        import sys
        from services.public_beta import render_beta_gate
        self.st.button.side_effect = [False,True]
        self.st.checkbox.return_value = True
        with patch.dict(os.environ, self.env, clear=True), patch.dict(sys.modules, {"streamlit":self.st}), patch("services.public_beta.admit") as admission:
            render_beta_gate(self.user,self.db)
            admission.assert_called_once()
            self.assertEqual(self.st.session_state["beta_assent"],"new-subject")

    def test_placeholder_contact_blocks_access(self):
        import sys
        from services.public_beta import render_beta_gate
        with patch.dict(os.environ, {**self.env,"ANNRAKSHA_BETA_CONTACT":"support@example.invalid"}, clear=True), patch.dict(sys.modules, {"streamlit":self.st}), patch("services.public_beta.admit") as admission:
            with self.assertRaises(BetaPolicyError):
                render_beta_gate(self.user,self.db)
            admission.assert_not_called()
