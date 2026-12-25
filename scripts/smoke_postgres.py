"""Explicit live, synthetic-only persistence and isolation smoke test.

Run after setup_postgres. Creates two tiny synthetic profiles and one case;
these records remain in the dedicated demo DB for inspection. No AI calls.
"""
import argparse
from pathlib import Path
import tomllib
from uuid import uuid4

from services.database import DatabaseAccessError, DatabaseUnavailableError
from services.postgres import PostgresDatabase, PostgresSettings
from tools.schemas import InvestigationReport


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-sample-write", action="store_true")
    args = parser.parse_args()
    if not args.confirm_sample_write:
        parser.error("Explicit --confirm-sample-write required.")
    try:
        config = tomllib.loads(Path(".streamlit/postgres-secrets.toml").read_text(encoding="utf-8"))
        settings = PostgresSettings(*(config["ANNRAKSHA_POSTGRES_" + key]
                                      for key in ("HOST", "USER", "PASSWORD", "CA_PEM")))
        token = uuid4().hex
        first_id, second_id = "smoke-a-" + token, "smoke-b-" + token
        first, second = PostgresDatabase(first_id, settings), PostgresDatabase(second_id, settings)
        for database, subject in ((first, first_id), (second, second_id)):
            database.ensure_farmer({"id": subject, "name": "Synthetic smoke account",
                                    "email": subject + "@example.invalid"})
        field = first.create_field(first_id, name="Synthetic plot", crop="tomato",
                                   location="", area="", season="", growing_season="", details="")
        report = InvestigationReport.model_validate({
            "crop": "tomato", "observations": [], "possible_causes": [],
            "missing_information": ["Synthetic data; no diagnosis"],
            "follow_up_questions": [], "diagnosis_status": "inconclusive",
            "expert_review_required": True, "treatment_recommendation": None,
        })
        image = b"synthetic binary storage check (not a real image)"
        params = dict(farmer_id=first_id, field_id=field["id"], crop="tomato",
                      problem_description="Synthetic case", symptom_progression="",
                      affected_parts=(), fertilizer_history="", irrigation_information="",
                      additional_context="", language="en", report=report,
                      image_records=[("sample.bin", "application/octet-stream", image)],
                      request_id=uuid4().hex)
        case = first.create_investigation(**params)
        first.close()
        reopened = PostgresDatabase(first_id, settings)
        assert reopened.create_investigation(**params)["id"] == case["id"]
        assert len(reopened.list_investigations(first_id)) == 1
        images = reopened.get_investigation_images(first_id, case["id"])
        assert len(images) == 1 and images[0]["image_data"] == image
        assert reopened.get_investigation(first_id, case["id"])["report"].crop == "tomato"
        # Test RLS itself without relying on application WHERE filters.
        with second._operation():
            assert second.connection.execute("SELECT id FROM fields").fetchall() == []
            assert second.connection.execute("SELECT id FROM investigations").fetchall() == []
            assert second.connection.execute("SELECT id FROM investigation_images").fetchall() == []
            assert second.connection.execute("SELECT id FROM farmers").fetchall() == [{"id": second_id}]
        try:
            second.get_investigation(second_id, case["id"])
        except DatabaseAccessError:
            pass
        else:
            raise AssertionError("Cross-farmer case was visible")
        try:
            with second._operation():
                second.connection.execute(
                    "INSERT INTO fields (id, farmer_id, name, crop, created_at) VALUES (?, ?, ?, ?, ?)",
                    ("denied-" + token, first_id, "Denied", "tomato", "2026-01-01T00:00:00"))
        except DatabaseUnavailableError:
            pass
        else:
            raise AssertionError("Cross-farmer write was accepted")
    except (OSError, KeyError, ValueError, AssertionError, DatabaseAccessError, DatabaseUnavailableError):
        print("Live smoke failed; verify private DB settings and schema. Synthetic records may remain.")
        return 1
    print("Live PostgreSQL smoke passed: reconnect, report/image persistence, duplicate-save protection, RLS reads/writes.")
    print("Two synthetic profiles and one sample case remain in the demo database.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
