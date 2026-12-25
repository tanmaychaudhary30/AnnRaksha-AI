import unittest
from types import SimpleNamespace

import ollama

from tools.model_client import (
    GemmaClient,
    MalformedModelOutputError,
    ModelConnectionError,
    ModelInferenceError,
)
from tools.schemas import InvestigationReport


VALID_REPORT = """{
  "crop": "tomato",
  "observations": [
    {
      "symptom": "Older leaves turning yellow",
      "source": "farmer_description"
    }
  ],
  "possible_causes": [
    {
      "cause": "Nitrogen deficiency",
      "category": "nutrient_deficiency",
      "supporting_evidence": ["Older leaves turning yellow"],
      "contradicting_evidence": ["Fertilizer was applied recently"],
      "evidence_strength": "weak",
      "unconfirmed": true
    }
  ],
  "missing_information": ["Soil test results"],
  "follow_up_questions": ["What fertilizer was applied?"],
  "diagnosis_status": "inconclusive",
  "expert_review_required": true,
  "treatment_recommendation": null
}"""


class GemmaClientTests(unittest.TestCase):
    def test_structured_request_sets_think_false(self):
        calls = []

        def fake_chat(**kwargs):
            calls.append(kwargs)
            return SimpleNamespace(
                message=SimpleNamespace(content=VALID_REPORT)
            )

        report = GemmaClient(chat_fn=fake_chat).generate_structured(
            "Investigate this case.",
            InvestigationReport,
            images=[b"first-image", b"second-image"],
        )

        self.assertEqual(report.crop, "tomato")
        self.assertIs(calls[0]["think"], False)
        self.assertEqual(calls[0]["model"], "gemma4:12b")
        self.assertEqual(
            calls[0]["format"],
            InvestigationReport.model_json_schema(),
        )
        self.assertEqual(
            calls[0]["messages"][0]["images"],
            [b"first-image", b"second-image"],
        )

    def test_malformed_json_raises_without_model_call(self):
        def fake_chat(**kwargs):
            return SimpleNamespace(
                message=SimpleNamespace(content="{invalid json")
            )

        client = GemmaClient(chat_fn=fake_chat)

        with self.assertRaises(MalformedModelOutputError):
            client.generate_structured(
                "Investigate this case.",
                InvestigationReport,
            )

    def test_connection_failure_raises_without_model_call(self):
        def fake_chat(**kwargs):
            raise ollama.RequestError("connection failed")

        client = GemmaClient(chat_fn=fake_chat)

        with self.assertRaises(ModelConnectionError):
            client.generate_structured(
                "Investigate this case.",
                InvestigationReport,
            )

    def test_schema_validation_failure_raises(self):
        invalid_schema = VALID_REPORT.replace(
            '"crop": "tomato"',
            '"crop": "unsupported_crop"',
        )

        def fake_chat(**kwargs):
            return SimpleNamespace(
                message=SimpleNamespace(content=invalid_schema)
            )

        client = GemmaClient(chat_fn=fake_chat)

        with self.assertRaises(MalformedModelOutputError):
            client.generate_structured(
                "Investigate this case.",
                InvestigationReport,
            )

    def test_inference_failure_raises(self):
        def fake_chat(**kwargs):
            raise ollama.ResponseError("inference failed", 500)

        client = GemmaClient(chat_fn=fake_chat)

        with self.assertRaises(ModelInferenceError):
            client.generate_structured(
                "Investigate this case.",
                InvestigationReport,
            )


if __name__ == "__main__":
    unittest.main()
