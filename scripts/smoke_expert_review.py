"""Live synthetic-only review lifecycle and PostgreSQL RLS checks.

Run after setup_expert_review, with explicit sample-write consent. Creates
synthetic profiles, one investigation and two review requests. No real reviewer
is contacted or impersonated; no AI request is made.
"""
import argparse
import os
from unittest.mock import patch
from uuid import uuid4

from scripts.setup_expert_review import settings_from_file
from services.database import DatabaseUnavailableError, DatabaseAccessError
from services.postgres import PostgresDatabase
from services.expert_reviews import ExpertReviewService
from services.review_access import reviewer_for
from tools.schemas import InvestigationReport


def require_denied(action):
    try:
        action()
    except (DatabaseAccessError, DatabaseUnavailableError):
        return
    raise AssertionError("Unexpected access or state transition")


def raw_update(database, sql, params):
    with database._operation():
        return database.connection.execute(sql, params).rowcount


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-sample-write", action="store_true")
    if not parser.parse_args().confirm_sample_write:
        parser.error("Explicit --confirm-sample-write required.")
    try:
        settings = settings_from_file()
        token = uuid4().hex
        identities = [{"id": f"review-smoke-{i}-{token}", "email": f"review-smoke-{i}-{token}@example.invalid",
                       "name": "Synthetic test account", "email_verified": True}
                      for i in range(3)]
        farmer, reviewer, other = identities
        env = {"ANNRAKSHA_HOSTED_DEMO": "true", "ANNRAKSHA_EXPERT_REVIEW_ENABLED": "true",
               "ANNRAKSHA_DEMO_ALLOWED_EMAILS": ",".join(u["email"] for u in identities),
               "ANNRAKSHA_EXPERT_REVIEWERS": ",".join(u["email"] for u in identities[1:])}
        # Local synthetic identities only; deployment allowlist is not changed.
        with patch.dict(os.environ, env):
            databases = [PostgresDatabase(u["id"], settings, reviewer_email=reviewer_for(u)) for u in identities]
            for db, u in zip(databases, identities):
                db.ensure_farmer(u)
            farmer_db, reviewer_db, other_db = databases
            owner, assigned, unassigned = [ExpertReviewService(db, u) for db, u in zip(databases, identities)]
            field = farmer_db.create_field(farmer["id"], name="Synthetic review plot", crop="tomato",
                                            location="", area="", season="", growing_season="", details="")
            report = InvestigationReport.model_validate({
                "crop": "tomato", "observations": [], "possible_causes": [],
                "missing_information": ["Synthetic smoke case"], "follow_up_questions": [],
                "diagnosis_status": "inconclusive", "expert_review_required": True,
                "treatment_recommendation": None,
            })
            case = farmer_db.create_investigation(
                farmer_id=farmer["id"], field_id=field["id"], crop="tomato",
                problem_description="Synthetic sample", symptom_progression="", affected_parts=(),
                fertilizer_history="", irrigation_information="", additional_context="PRIVATE TEST FIELD",
                language="en", report=report, image_records=[])
            review = owner.request(case["id"], reviewer["email"], consent=True)
            rid = review["id"]
            assert owner.request(case["id"], reviewer["email"], consent=True)["id"] == rid
            assert assigned.get_assigned(rid)["snapshot"]["ai_report"]["diagnosis_status"] == "inconclusive"
            assert "PRIVATE TEST FIELD" not in str(assigned.get_assigned(rid)["snapshot"])
            require_denied(lambda: unassigned.get_assigned(rid))
            require_denied(lambda: reviewer_db.get_investigation(farmer["id"], case["id"]))
            require_denied(lambda: owner.start(rid))
            with other_db._operation():
                assert other_db.connection.execute("SELECT id FROM expert_reviews WHERE id = ?", (rid,)).fetchone() is None
            assert raw_update(other_db, "UPDATE expert_reviews SET status = 'withdrawn', withdrawn_at = ? WHERE id = ?",
                              ("synthetic", rid)) == 0
            require_denied(lambda: raw_update(farmer_db,
                "UPDATE expert_reviews SET status = 'under_review', reviewer_subject = ?, started_at = ? WHERE id = ?",
                ("forged", "synthetic", rid)))
            require_denied(lambda: raw_update(reviewer_db,
                "UPDATE expert_reviews SET snapshot_json = ? WHERE id = ?", ("{}", rid)))
            assigned.start(rid)
            assigned.submit(rid, "inconclusive", "Synthetic human-workflow test; no real expert findings.", attest=True)
            require_denied(lambda: assigned.submit(rid, "inconclusive", "Duplicate", attest=True))
            second = owner.request(case["id"], other["email"], consent=True)
            unassigned.start(second["id"])
            owner.withdraw(second["id"])
            require_denied(lambda: unassigned.get_assigned(second["id"]))
            with other_db._operation():
                assert other_db.connection.execute("SELECT id FROM expert_reviews WHERE id = ?", (second["id"],)).fetchone() is None
            # Reconnect and read independently; original report is untouched.
            fresh = ExpertReviewService(PostgresDatabase(farmer["id"], settings), farmer)
            rows = {row["id"]: row for row in fresh.list_mine()}
            assert rows[rid]["status"] == "reviewed" and rows[rid]["feedback"]
            assert rows[second["id"]]["status"] == "withdrawn"
            assert farmer_db.get_investigation(farmer["id"], case["id"])["report"] == report
    except (OSError, KeyError, ValueError, AssertionError, DatabaseAccessError, DatabaseUnavailableError):
        print("Live review smoke failed. Synthetic records may remain; verify migration and private settings.")
        return 1
    print("Live expert review smoke passed: consented handoff, RLS isolation, review completion, withdrawal, reconnect, original AI report unchanged.")
    print("Synthetic records remain; no actual expert review or notification occurred.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
