import tempfile
import unittest
from pathlib import Path

from services.database import Database, DatabaseAccessError
from tools.schemas import InvestigationReport


REPORT = InvestigationReport.model_validate({
    "crop": "tomato",
    "observations": [],
    "possible_causes": [],
    "missing_information": ["soil test"],
    "follow_up_questions": [],
    "diagnosis_status": "inconclusive",
    "expert_review_required": True,
    "treatment_recommendation": None,
})


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Database(
            Path(self.temp_dir.name) / "annraksha.sqlite3"
        )

    def tearDown(self):
        self.database.close()
        self.temp_dir.cleanup()

    def test_farmer_field_and_investigation_persist(self):
        farmer = self.database.ensure_farmer({
            "id": "farmer-1",
            "email": "farmer@example.com",
            "name": "Farmer One",
        })
        field = self.database.create_field(
            farmer["id"],
            name="North Plot",
            crop="tomato",
            location="Village",
            area="1 acre",
            season="Kharif",
            growing_season="2026-27",
            details="",
        )
        investigation = self.database.create_investigation(
            farmer_id=farmer["id"],
            field_id=field["id"],
            crop="tomato",
            problem_description="Leaf curling",
            symptom_progression="Started this week",
            affected_parts=("Leaves",),
            fertilizer_history="",
            irrigation_information="",
            additional_context="",
            language="en",
            report=REPORT,
            image_records=[
                ("leaf.jpg", "image/jpeg", b"image-data")
            ],
        )

        self.assertEqual(investigation["crop"], "tomato")
        self.assertEqual(investigation["report"].crop, "tomato")
        images = self.database.get_investigation_images(
            farmer["id"],
            investigation["id"],
        )
        self.assertEqual(len(images), 1)
        self.assertEqual(images[0]["image_data"], b"image-data")

    def test_cross_farmer_access_is_denied(self):
        first = self.database.ensure_farmer({
            "id": "farmer-1",
            "email": "first@example.com",
            "name": "First",
        })
        second = self.database.ensure_farmer({
            "id": "farmer-2",
            "email": "second@example.com",
            "name": "Second",
        })
        field = self.database.create_field(
            first["id"],
            name="Private Plot",
            crop="rice",
            location="",
            area="",
            season="Kharif",
            growing_season="2026-27",
            details="",
        )

        with self.assertRaises(DatabaseAccessError):
            self.database.get_field(second["id"], field["id"])

        with self.assertRaises(DatabaseAccessError):
            self.database.list_field_investigations(
                second["id"],
                field["id"],
            )


if __name__ == "__main__":
    unittest.main()
