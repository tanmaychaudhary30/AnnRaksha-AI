"""Service contract tests using real SQLite rows as a PostgreSQL SQL surrogate.
Live RLS/trigger behavior is tested by scripts.smoke_expert_review.
"""
from contextlib import contextmanager
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from services.database import Database, DatabaseAccessError
from services.expert_reviews import ExpertReviewService, ReviewInputError, build_snapshot, package_photos
from services.review_access import reviewer_for, reviewer_emails
from tools.schemas import InvestigationReport

FARMER = {"id": "f", "email": "farmer@example.invalid", "email_verified": True}
REVIEWER = {"id": "r", "email": "reviewer@example.invalid", "email_verified": True}
OTHER = {"id": "o", "email": "other@example.invalid", "email_verified": True}
ENV = {"ANNRAKSHA_HOSTED_DEMO": "true", "ANNRAKSHA_EXPERT_REVIEW_ENABLED": "true",
       "ANNRAKSHA_DEMO_ALLOWED_EMAILS": ",".join(u["email"] for u in (FARMER, REVIEWER, OTHER)),
       "ANNRAKSHA_EXPERT_REVIEWERS": ",".join(u["email"] for u in (REVIEWER, OTHER))}
REPORT = InvestigationReport.model_validate({
    "crop": "tomato", "observations": [], "possible_causes": [],
    "missing_information": ["test"], "follow_up_questions": [],
    "diagnosis_status": "inconclusive", "expert_review_required": True,
    "treatment_recommendation": None,
})


class Surrogate:
    # No claim of actual RLS: service WHERE clauses are exercised against
    # SQLite; live PostgreSQL checks run separately.
    backend = "postgres"
    def __init__(self, database, user):
        self.database = database
        self._farmer_id = user["id"]
        self._reviewer_email = reviewer_for(user)
        self.connection = self

    def execute(self, sql, params=()):
        if "row_security_active" in sql:
            return self.database.connection.execute("SELECT 1 AS active")
        return self.database.connection.execute(sql, params)

    @contextmanager
    def _operation(self):
        with self.database.connection:
            yield

    def get_investigation(self, farmer_id, case_id):
        if self._farmer_id != farmer_id:
            raise DatabaseAccessError("Wrong actor")
        return self.database.get_investigation(farmer_id, case_id)

    def get_investigation_images(self, farmer_id, case_id):
        if self._farmer_id != farmer_id:
            raise DatabaseAccessError("Wrong actor")
        return self.database.get_investigation_images(farmer_id, case_id)


class AccessTests(unittest.TestCase):
    def test_role_requires_verified_approved_email(self):
        with patch.dict(os.environ, ENV, clear=True):
            self.assertEqual(reviewer_for(REVIEWER), REVIEWER["email"])
            self.assertEqual(reviewer_for(dict(REVIEWER, email_verified=False)), "")
            self.assertEqual(reviewer_for(FARMER), "")

    def test_reviewer_allowlist_intersection(self):
        with patch.dict(os.environ, dict(ENV, ANNRAKSHA_DEMO_ALLOWED_EMAILS=FARMER["email"]), clear=True):
            self.assertEqual(reviewer_emails(), ())

    def test_disabled_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(reviewer_for(REVIEWER), "")

    def test_unhosted_never_grants_role(self):
        with patch.dict(os.environ, dict(ENV, ANNRAKSHA_HOSTED_DEMO="false"), clear=True):
            self.assertEqual(reviewer_for(REVIEWER), "")

    def test_photo_type_and_size_guard(self):
        with self.assertRaises(ReviewInputError):
            package_photos([{"mime_type": "text/plain", "image_data": b"test"}])
        with self.assertRaises(ReviewInputError):
            package_photos([{"mime_type": "image/png", "image_data": b"x" * (10*1024*1024+1)}])


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, ENV, clear=True)
        self.env.start(); self.addCleanup(self.env.stop)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "db.sqlite3"
        self.db = Database(self.path)
        self.addCleanup(self.db.close)
        self.db.connection.executescript("""
          CREATE TABLE expert_reviews (
            id TEXT PRIMARY KEY, farmer_id TEXT, investigation_id TEXT,
            reviewer_email TEXT, crop TEXT, status TEXT, snapshot_json TEXT,
            photos_json TEXT, consent_at TEXT, created_at TEXT, reviewer_subject TEXT,
            started_at TEXT, reviewed_at TEXT, withdrawn_at TEXT, outcome TEXT, feedback TEXT,
            UNIQUE(investigation_id, reviewer_email)
          );
        """)
        for user in (FARMER, REVIEWER, OTHER):
            self.db.ensure_farmer(user)
        field = self.db.create_field(FARMER["id"], name="Private field", crop="tomato", location="Private location",
                                     area="", season="", growing_season="", details="")
        self.case = self.db.create_investigation(
            farmer_id=FARMER["id"], field_id=field["id"], crop="tomato",
            problem_description="Yellow leaves", symptom_progression="Two days", affected_parts=("Leaves",),
            fertilizer_history="", irrigation_information="", additional_context="PRIVATE NOTES",
            language="en", report=REPORT, image_records=[("private_name.png", "image/png", b"sample")])
        self.owner = ExpertReviewService(Surrogate(self.db, FARMER), FARMER)
        self.reviewer = ExpertReviewService(Surrogate(self.db, REVIEWER), REVIEWER)
        self.other = ExpertReviewService(Surrogate(self.db, OTHER), OTHER)

    def request(self, *, photos=False):
        return self.owner.request(self.case["id"], REVIEWER["email"], consent=True, include_photos=photos)

    def test_request_requires_explicit_consent(self):
        with self.assertRaises(ReviewInputError):
            self.owner.request(self.case["id"], REVIEWER["email"], consent=False)
        self.assertEqual(self.owner.list_mine(), [])

    def test_unapproved_self_recipient_refused(self):
        for recipient in (FARMER["email"], "unknown@example.invalid"):
            with self.assertRaises(ReviewInputError):
                self.owner.request(self.case["id"], recipient, consent=True)

    def test_preview_excludes_private_profile_context_and_photos_default(self):
        data, photos = self.owner.preview(self.case["id"])
        self.assertEqual(photos, [])
        self.assertNotIn("PRIVATE NOTES", str(data))
        self.assertNotIn("Private location", str(data))
        self.assertNotIn(FARMER["email"], str(data))
        self.assertNotIn("visual_input_fingerprint", data["ai_report"])

    def test_optional_photo_snapshot_masks_original_filename(self):
        row = self.request(photos=True)
        shared = self.reviewer.get_assigned(row["id"])
        self.assertEqual(len(shared["photos"]), 1)
        self.assertNotIn("private_name.png", str(shared))

    def test_duplicate_request_does_not_replace_snapshot(self):
        first = self.request()
        second = self.request(photos=True)
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(self.reviewer.get_assigned(first["id"])["photos"], [])

    def test_only_assigned_reviewer_can_read(self):
        row = self.request()
        self.assertEqual(len(self.reviewer.list_assigned()), 1)
        self.assertEqual(self.other.list_assigned(), [])
        with self.assertRaises(DatabaseAccessError):
            self.other.get_assigned(row["id"])
        with self.assertRaises(DatabaseAccessError):
            self.owner.list_assigned()

    def test_requires_matching_actor_context(self):
        with self.assertRaises(DatabaseAccessError):
            ExpertReviewService(Surrogate(self.db, FARMER), REVIEWER)

    def test_other_farmers_case_not_shareable(self):
        with self.assertRaises(DatabaseAccessError):
            self.reviewer.request(self.case["id"], OTHER["email"], consent=True)

    def test_transition_and_original_report_preserved(self):
        row = self.request()
        rid = row["id"]
        self.assertEqual(row["status"], "pending")
        self.reviewer.start(rid)
        self.assertEqual(self.owner.list_mine()[0]["status"], "under_review")
        self.reviewer.submit(rid, "more_evidence_needed", "Inspect more leaves.", attest=True)
        self.assertEqual(self.owner.list_mine()[0]["status"], "reviewed")
        self.assertEqual(self.owner.list_mine()[0]["feedback"], "Inspect more leaves.")
        self.assertEqual(self.db.get_investigation(FARMER["id"], self.case["id"])["report"], REPORT)

    def test_no_submit_before_start_or_by_wrong_actor(self):
        rid = self.request()["id"]
        for service in (self.owner, self.other, self.reviewer):
            with self.assertRaises(DatabaseAccessError):
                service.submit(rid, "inconclusive", "Test", attest=True)

    def test_human_attestation_and_feedback_required(self):
        rid = self.request()["id"]
        self.reviewer.start(rid)
        for outcome, feedback, attest in [("inconclusive", "Test", False), ("unknown", "Test", True),
                                         ("inconclusive", "  ", True), ("inconclusive", "x"*6001, True)]:
            with self.assertRaises(ReviewInputError):
                self.reviewer.submit(rid, outcome, feedback, attest=attest)
        self.assertEqual(self.owner.list_mine()[0]["status"], "under_review")

    def test_withdraw_revokes_reviewer_access(self):
        rid = self.request()["id"]
        self.reviewer.start(rid)
        self.owner.withdraw(rid)
        self.assertEqual(self.owner.list_mine()[0]["status"], "withdrawn")
        self.assertEqual(self.reviewer.list_assigned(), [])
        with self.assertRaises(DatabaseAccessError):
            self.reviewer.get_assigned(rid)
        with self.assertRaises(DatabaseAccessError):
            self.reviewer.submit(rid, "inconclusive", "Test", attest=True)

    def test_finished_review_cannot_be_modified_or_withdrawn(self):
        rid = self.request()["id"]
        self.reviewer.start(rid)
        self.reviewer.submit(rid, "inconclusive", "Test", attest=True)
        for action in (lambda: self.reviewer.start(rid), lambda: self.owner.withdraw(rid),
                       lambda: self.reviewer.submit(rid, "inconclusive", "Changed", attest=True)):
            with self.assertRaises(DatabaseAccessError):
                action()

    def test_reconnect_persists_request(self):
        rid = self.request()["id"]
        with Database(self.path) as fresh:
            svc = ExpertReviewService(Surrogate(fresh, FARMER), FARMER)
            self.assertEqual(svc.list_mine()[0]["id"], rid)

    def test_unverified_identity_never_opens_service(self):
        with self.assertRaises(DatabaseAccessError):
            ExpertReviewService(Surrogate(self.db, FARMER), dict(FARMER, email_verified=False))


class ViewAuthorizationTests(unittest.TestCase):
    def run_view(self, *, enabled, reviewer):
        import runpy
        import sys
        from unittest.mock import MagicMock
        ui = MagicMock()
        ui.session_state = {"database": MagicMock(backend="postgres"), "auth_user": FARMER}
        service = MagicMock()
        service.reviewer = reviewer
        service.recipients.return_value = ()
        service.db.list_investigations.return_value = []
        service.list_mine.return_value = []
        service.list_assigned.return_value = []
        ui.tabs.return_value = [MagicMock(), MagicMock()]
        with patch.dict(sys.modules, {"streamlit": ui, "components.layout": MagicMock(),
                                      "components.report": MagicMock()}), \
                patch("services.review_access.review_available", return_value=enabled), \
                patch("services.expert_reviews.ExpertReviewService", return_value=service) as constructor:
            runpy.run_path(str(Path(__file__).resolve().parents[1] / "views/expert_review.py"))
        return ui, service, constructor

    def test_disabled_view_does_not_open_review_storage(self):
        ui, service, constructor = self.run_view(enabled=False, reviewer="")
        constructor.assert_not_called()
        ui.info.assert_called()

    def test_farmer_view_does_not_fetch_reviewer_queue(self):
        ui, service, constructor = self.run_view(enabled=True, reviewer="")
        service.list_mine.assert_called_once()
        service.list_assigned.assert_not_called()
        ui.tabs.assert_not_called()

    def test_approved_reviewer_view_loads_assigned_queue(self):
        ui, service, constructor = self.run_view(enabled=True, reviewer=REVIEWER["email"])
        ui.tabs.assert_called_once()
        service.list_assigned.assert_called_once()
