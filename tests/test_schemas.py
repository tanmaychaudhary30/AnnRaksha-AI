import unittest

from tools.schemas import InvestigationReport


class InvestigationSchemaTests(unittest.TestCase):
    def test_observation_sources_remain_separate(self):
        report = InvestigationReport.model_validate({
            "crop": "tomato",
            "observations": [
                {
                    "symptom": "Older leaves turning yellow",
                    "source": "farmer_description",
                },
                {
                    "symptom": "Brown leaf margins",
                    "source": "image_derived",
                },
            ],
            "possible_causes": [],
            "missing_information": ["Soil test results"],
            "follow_up_questions": [],
            "diagnosis_status": "inconclusive",
            "expert_review_required": True,
            "treatment_recommendation": None,
        })

        self.assertEqual(
            [item.source for item in report.observations],
            ["farmer_description", "image_derived"],
        )


if __name__ == "__main__":
    unittest.main()
