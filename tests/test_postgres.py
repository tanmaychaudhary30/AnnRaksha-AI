"""Offline backend configuration, transaction orchestration and SQLite contracts.

Live PostgreSQL behavior is independently checked using scripts.smoke_postgres.
"""
import os
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

from services.database import Database, DatabaseAccessError, DatabaseUnavailableError
from services.postgres import (PostgresDatabase, PostgresSettings, open_database,
                               database_backend, _TransactionAdapter)
from tools.schemas import InvestigationReport

SETTINGS = PostgresSettings("aws-0-ap-south-1.pooler.supabase.com", "annraksha_app.abc123",
                            "private-password", "-----BEGIN CERTIFICATE-----\nsample\n-----END CERTIFICATE-----")
ENV = {"ANNRAKSHA_DB_BACKEND": "postgres", **{
    "ANNRAKSHA_POSTGRES_" + key.upper(): getattr(SETTINGS, key)
    for key in ("host", "user", "password", "ca_pem")}}
USER = {"id": "subject-a", "name": "Sample", "email": "sample@example.invalid"}
REPORT = InvestigationReport.model_validate({
    "crop": "tomato", "observations": [], "possible_causes": [],
    "missing_information": ["unknown"], "follow_up_questions": [],
    "diagnosis_status": "inconclusive", "expert_review_required": True, "treatment_recommendation": None,
})


class ConfigurationTests(unittest.TestCase):
    def test_local_default(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {
            "ANNRAKSHA_DB_PATH": str(Path(tmp) / "local.sqlite3")
        }, clear=True):
            with open_database(USER) as db:
                self.assertEqual(db.backend, "sqlite")

    def test_postgres_configuration_selects_only_postgres(self):
        with patch.dict(os.environ, ENV, clear=True):
            db = open_database(USER)
            self.assertIsInstance(db, PostgresDatabase)
            self.assertEqual(db.backend, "postgres")

    def test_missing_credentials_never_fall_back(self):
        with patch.dict(os.environ, {"ANNRAKSHA_DB_BACKEND": "postgres"}, clear=True), \
                patch("services.postgres.Database") as local:
            with self.assertRaises(DatabaseUnavailableError):
                open_database(USER)
            local.assert_not_called()

    def test_unknown_backend_rejected(self):
        with patch.dict(os.environ, {"ANNRAKSHA_DB_BACKEND": "wrong"}, clear=True):
            with self.assertRaises(DatabaseUnavailableError):
                database_backend()

    def test_admin_user_rejected(self):
        with patch.dict(os.environ, dict(ENV, ANNRAKSHA_POSTGRES_USER="postgres.abc123"), clear=True):
            with self.assertRaises(DatabaseUnavailableError):
                open_database(USER)

    def test_direct_or_injected_host_rejected(self):
        for host in ("db.abc.supabase.co", "aws-0.pooler.supabase.com host=evil.test"):
            with patch.dict(os.environ, dict(ENV, ANNRAKSHA_POSTGRES_HOST=host), clear=True):
                with self.assertRaises(DatabaseUnavailableError):
                    open_database(USER)

    def test_tls_certificate_required(self):
        with patch.dict(os.environ, dict(ENV, ANNRAKSHA_POSTGRES_CA_PEM=""), clear=True):
            with self.assertRaises(DatabaseUnavailableError):
                open_database(USER)

    def test_password_not_in_repr(self):
        self.assertNotIn(SETTINGS.password, repr(SETTINGS))


class TransactionTests(unittest.TestCase):
    def setUp(self):
        self.db = PostgresDatabase("subject-a", SETTINGS)
        self.conn = MagicMock()
        self.conn.execute.return_value.fetchone.return_value = {"role_ok": True, "rls_ok": True}
        self.connect = patch("services.postgres.connect_postgres", side_effect=lambda *args: self.context())
        self.connect.start()
        self.addCleanup(self.connect.stop)

    @contextmanager
    def context(self):
        yield self.conn

    def test_scoped_transaction_sets_actor_before_queries(self):
        with self.db._operation():
            self.db.connection.execute("SELECT * FROM fields WHERE farmer_id = ?", ("subject-a",))
        queries = [call.args for call in self.conn.execute.call_args_list]
        self.assertEqual(queries[3], ("SELECT set_config('annraksha.farmer_id', %s, true)", ("subject-a",)))
        self.assertIn(("SELECT * FROM fields WHERE farmer_id = %s", ("subject-a",)), queries)
        self.assertIsNone(self.db.connection)
        self.conn.transaction.assert_called_once()

    def test_nested_methods_do_not_commit(self):
        adapter = _TransactionAdapter(self.conn)
        adapter.commit()
        adapter.rollback()
        self.conn.commit.assert_not_called()
        self.conn.rollback.assert_not_called()

    def test_unsafe_role_or_missing_rls_denied(self):
        for row in ({"role_ok": False, "rls_ok": True}, {"role_ok": True, "rls_ok": False}):
            self.conn.execute.return_value.fetchone.return_value = row
            with self.assertRaises(DatabaseUnavailableError):
                with self.db._operation():
                    self.fail("Unsafe query allowed")

    def test_other_subject_cannot_be_ensured(self):
        with self.assertRaises(DatabaseAccessError):
            self.db.ensure_farmer({"id": "subject-b"})
        self.conn.execute.assert_not_called()

    def test_failed_transaction_clears_adapter(self):
        with self.assertRaises(RuntimeError):
            with self.db._operation():
                raise RuntimeError("failure")
        self.assertIsNone(self.db.connection)
        self.assertIs(self.conn.transaction.return_value.__exit__.call_args.args[0], RuntimeError)


class SaveTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "test.sqlite3"
        self.db = Database(self.path)
        self.addCleanup(self.db.close)
        self.db.ensure_farmer(USER)
        self.field = self.db.create_field(USER["id"], name="Plot", crop="tomato", location="",
                                         area="", season="", growing_season="", details="")
        self.params = dict(farmer_id=USER["id"], field_id=self.field["id"], crop="tomato",
                           problem_description="Synthetic", symptom_progression="", affected_parts=(),
                           fertilizer_history="", irrigation_information="", additional_context="",
                           language="en", report=REPORT,
                           image_records=[("test.jpg", "image/jpeg", b"sample")], request_id=uuid4().hex)

    def test_idempotent_retry_after_reconnect(self):
        case = self.db.create_investigation(**self.params)
        with Database(self.path) as reopened:
            self.assertEqual(reopened.create_investigation(**self.params)["id"], case["id"])
            self.assertEqual(len(reopened.list_investigations(USER["id"])), 1)
            self.assertEqual(len(reopened.get_investigation_images(USER["id"], case["id"])), 1)

    def test_retry_cannot_reuse_another_farmers_id(self):
        self.db.create_investigation(**self.params)
        other = self.db.ensure_farmer({"id": "other", "email": "other@example.invalid"})
        field = self.db.create_field(other["id"], name="Plot", crop="tomato", location="",
                                     area="", season="", growing_season="", details="")
        with self.assertRaises(DatabaseAccessError):
            self.db.create_investigation(**dict(self.params, farmer_id=other["id"], field_id=field["id"]))
        self.assertEqual(self.db.list_investigations(other["id"]), [])

    def test_profile_name_survives_login(self):
        self.db.update_farmer(USER["id"], name="Changed", phone="", language="hi", district="", state="")
        self.assertEqual(self.db.ensure_farmer(USER)["name"], "Changed")

    def test_failed_image_insert_rolls_back_case(self):
        import sqlite3
        self.db.connection.execute("""
            CREATE TRIGGER fail_image BEFORE INSERT ON investigation_images
            BEGIN SELECT RAISE(ABORT, 'simulated failure'); END
        """)
        with self.assertRaises(sqlite3.Error):
            self.db.create_investigation(**self.params)
        self.assertEqual(self.db.list_investigations(USER["id"]), [])
        self.db.connection.execute("DROP TRIGGER fail_image")
        case = self.db.create_investigation(**self.params)
        self.assertEqual(len(self.db.get_investigation_images(USER["id"], case["id"])), 1)


class ConnectionTests(unittest.TestCase):
    def fake_driver(self):
        import types
        module = types.ModuleType("psycopg")
        module.Error = type("DriverError", (Exception,), {})
        module.connect = MagicMock()
        rows = types.ModuleType("psycopg.rows")
        rows.dict_row = object()
        return module, rows

    def test_verified_tls_and_private_certificate_cleanup(self):
        import sys
        from services.postgres import connect_postgres
        driver, rows = self.fake_driver()
        with patch.dict(sys.modules, {"psycopg": driver, "psycopg.rows": rows}):
            with connect_postgres(SETTINGS):
                kwargs = driver.connect.call_args.kwargs
                self.assertEqual(kwargs["sslmode"], "verify-full")
                self.assertEqual(kwargs["port"], 5432)
                self.assertEqual(kwargs["user"], SETTINGS.user)
                self.assertEqual(Path(kwargs["sslrootcert"]).read_text(), SETTINGS.ca_pem)
                self.assertFalse(kwargs["prepare_threshold"])
            self.assertFalse(Path(kwargs["sslrootcert"]).exists())

    def test_driver_errors_redacted_and_no_fallback(self):
        import sys
        from services.postgres import connect_postgres
        driver, rows = self.fake_driver()
        driver.connect.side_effect = driver.Error("SECRET driver details")
        with patch.dict(sys.modules, {"psycopg": driver, "psycopg.rows": rows}):
            with self.assertRaises(DatabaseUnavailableError) as caught:
                with connect_postgres(SETTINGS):
                    self.fail("connection should have failed")
        self.assertNotIn("SECRET", str(caught.exception))
