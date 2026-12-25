import os
import unittest
from unittest.mock import patch
from types import SimpleNamespace

import ollama
import httpx

from tools.model_client import (
    GemmaClient,
    MalformedModelOutputError,
    ModelConnectionError,
    ModelTimeoutError,
    ModelConfigurationError,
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

    def test_default_timeout_and_keep_alive(self):
        with patch.dict(os.environ, {}, clear=True):
            with patch("tools.model_client.ollama.Client") as client_class:
                client = GemmaClient()
                client_class.assert_called_once_with(timeout=300.0)
                self.assertEqual(client.timeout_seconds, 300.0)
                self.assertEqual(client.keep_alive, "10m")

    def test_env_config_and_explicit_override(self):
        with patch.dict(os.environ, {
            "ANNRAKSHA_MODEL_TIMEOUT_SECONDS": "240",
            "ANNRAKSHA_MODEL_KEEP_ALIVE": "2m",
        }):
            client = GemmaClient(chat_fn=lambda **kwargs: None)
            self.assertEqual(client.timeout_seconds, 240.0)
            self.assertEqual(client.keep_alive, "2m")
            explicit = GemmaClient(
                chat_fn=lambda **kwargs: None,
                timeout_seconds=60,
                keep_alive="0",
            )
            self.assertEqual(explicit.timeout_seconds, 60.0)
            self.assertEqual(explicit.keep_alive, "0")

    def test_invalid_timeout_is_configuration_error(self):
        for value in ("abc", "0", "-1", "inf", "nan"):
            with self.subTest(value=value):
                with patch.dict(os.environ, {
                    "ANNRAKSHA_MODEL_TIMEOUT_SECONDS": value,
                }):
                    with self.assertRaises(ModelConfigurationError):
                        GemmaClient(chat_fn=lambda **kwargs: None)

    def test_read_timeout_is_not_connection_failure(self):
        error = httpx.ReadTimeout("timed out")
        def fake_chat(**kwargs):
            raise error

        client = GemmaClient(chat_fn=fake_chat, timeout_seconds=120)
        with self.assertRaises(ModelTimeoutError) as caught:
            client.generate_structured("Investigate.", InvestigationReport)
        self.assertIs(caught.exception.__cause__, error)
        self.assertIn("120", str(caught.exception))
        self.assertIsNone(client.last_metrics)

    def test_connect_timeout_is_connection_failure(self):
        def fake_chat(**kwargs):
            raise httpx.ConnectTimeout("timed out")

        with self.assertRaises(ModelConnectionError):
            GemmaClient(chat_fn=fake_chat).generate_structured(
                "Investigate.", InvestigationReport
            )

    def test_metrics_and_keep_alive(self):
        calls = []
        def fake_chat(**kwargs):
            calls.append(kwargs)
            return SimpleNamespace(
                message=SimpleNamespace(content=VALID_REPORT),
                load_duration=21_190_000_000,
                eval_count=694,
                eval_duration=125_260_000_000,
                done_reason="stop",
            )

        client = GemmaClient(chat_fn=fake_chat, keep_alive="10m")
        report = client.generate_structured("Investigate.", InvestigationReport)
        self.assertEqual(report.crop, "tomato")
        self.assertEqual(calls[0]["keep_alive"], "10m")
        self.assertEqual(client.last_metrics["load_duration_seconds"], 21.19)
        self.assertEqual(client.last_metrics["eval_duration_seconds"], 125.26)
        self.assertEqual(client.last_metrics["eval_count"], 694)
        self.assertNotIn("prompt", client.last_metrics)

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
