import unittest
import os
import tempfile
from pathlib import Path

from streamlit.testing.v1 import AppTest

from tools.schemas import InvestigationReport


VALID_REPORT = {
    "crop": "tomato",
    "observations": [{
        "symptom": "Older leaves turning yellow",
        "source": "farmer_description",
    }],
    "possible_causes": [{
        "cause": "Nitrogen deficiency",
        "category": "nutrient_deficiency",
        "supporting_evidence": ["Older leaves turning yellow"],
        "contradicting_evidence": [],
        "evidence_strength": "weak",
        "unconfirmed": True,
    }],
    "missing_information": ["Soil test results"],
    "follow_up_questions": ["What fertilizer was applied?"],
    "diagnosis_status": "inconclusive",
    "expert_review_required": True,
    "treatment_recommendation": None,
}


class StreamlitInvestigationTests(unittest.TestCase):
    def test_completed_case_persists_during_page_navigation(self):
        temp_dir = tempfile.TemporaryDirectory()
        os.environ["ANNRAKSHA_DEV_MODE"] = "true"
        os.environ["ANNRAKSHA_DB_PATH"] = str(
            Path(temp_dir.name) / "annraksha.sqlite3"
        )
        app_path = Path(__file__).resolve().parents[1] / "app.py"
        at = AppTest.from_file(str(app_path))
        at.session_state["dev_user"] = {
            "id": "dev-test",
            "email": "test@example.com",
            "name": "Test Farmer",
            "picture": None,
        }
        at.run(timeout=20)
        self.assertEqual(len(at.exception), 0)

        database = at.session_state["database"]
        farmer_id = at.session_state["farmer_id"]
        field = database.create_field(
            farmer_id,
            name="Test Plot",
            crop="tomato",
            location="",
            area="",
            season="Kharif",
            growing_season="2026-27",
            details="",
        )
        investigation = database.create_investigation(
            farmer_id=farmer_id,
            field_id=field["id"],
            crop="tomato",
            problem_description="Older leaves are turning yellow.",
            symptom_progression="",
            affected_parts=(),
            fertilizer_history="",
            irrigation_information="",
            additional_context="",
            language="en",
            report=InvestigationReport.model_validate(VALID_REPORT),
            image_records=[],
        )

        at.switch_page("pages/new_investigation.py").run(timeout=20)

        at.switch_page("pages/case_history.py").run(timeout=20)
        self.assertEqual(len(at.exception), 0)
        self.assertEqual(
            at.session_state["database"]
            .list_investigations(farmer_id)[0]["id"],
            investigation["id"],
        )

        at.session_state["selected_investigation_id"] = investigation["id"]
        at.switch_page("pages/investigation_results.py").run(timeout=20)
        self.assertEqual(len(at.exception), 0)
        self.assertTrue(
            any(
                "No crop-specific evidence was retrieved" in item.value
                for item in at.info
            )
        )
        at.session_state["database"].close()
        os.environ.pop("ANNRAKSHA_DEV_MODE", None)
        os.environ.pop("ANNRAKSHA_DB_PATH", None)
        temp_dir.cleanup()


if __name__ == "__main__":
    unittest.main()
