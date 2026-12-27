"""Offline tests for the hosted model boundary; never call a provider."""
import json
import os
import unittest
from unittest.mock import Mock, patch

import httpx

from tools.model_client import (
    GeminiClient, GemmaClient, create_model_client, ModelConfigurationError,
    ModelInferenceError, ModelTimeoutError, ModelConnectionError,
    MalformedModelOutputError,
)
from tools.schemas import VisualObservationResult, InvestigationDraft


def response(value=None, status=200, finish="STOP"):
    return httpx.Response(status, json={
        "candidates": [{
            "finishReason": finish,
            "content": {"parts": [{"text": json.dumps(value)}]},
        }],
        "usageMetadata": {"promptTokenCount": 20, "candidatesTokenCount": 8},
    })


class HostedClientTests(unittest.TestCase):
    def test_local_default_and_explicit_cloud(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsInstance(create_model_client(), GemmaClient)
        with patch.dict(os.environ, {"ANNRAKSHA_MODEL_BACKEND": "gemini", "GEMINI_API_KEY": "test-key"}, clear=True):
            self.assertIsInstance(create_model_client(), GeminiClient)

    def test_missing_key_and_unknown_backend_never_fall_back(self):
        with patch.dict(os.environ, {"ANNRAKSHA_MODEL_BACKEND": "gemini"}, clear=True):
            with self.assertRaises(ModelConfigurationError):
                create_model_client()
        with patch.dict(os.environ, {"ANNRAKSHA_MODEL_BACKEND": "wrong"}, clear=True):
            with self.assertRaises(ModelConfigurationError):
                create_model_client()

    def test_vision_and_schema(self):
        post = Mock(return_value=response({"symptoms": ["Yellow foliage"], "image_quality": "good"}))
        client = GeminiClient(api_key="test-key", post_fn=post)
        result = client.generate_structured("Inspect sample", VisualObservationResult, images=[b"\xff\xd8\xfffixture"])
        self.assertEqual(result.symptoms, ["Yellow foliage"])
        url = post.call_args.args[0]
        request = post.call_args.kwargs
        self.assertNotIn("test-key", url)
        self.assertEqual(request["headers"]["x-goog-api-key"], "test-key")
        self.assertEqual(request["json"]["generationConfig"]["responseJsonSchema"], VisualObservationResult.model_json_schema())
        self.assertEqual(request["json"]["contents"][0]["parts"][1]["inlineData"]["mimeType"], "image/jpeg")
        self.assertEqual(client.last_metrics["eval_count"], 8)

    def test_draft_text_without_images(self):
        draft = {"crop": "tomato", "possible_causes": [], "missing_information": [], "follow_up_questions": []}
        post = Mock(return_value=response(draft))
        self.assertEqual(GeminiClient(api_key="test", post_fn=post).generate_structured("Compare", InvestigationDraft).crop, "tomato")
        self.assertEqual(len(post.call_args.kwargs["json"]["contents"][0]["parts"]), 1)

    def test_quota_access_and_server_errors(self):
        for status, expected in ((429, ModelInferenceError), (403, ModelConfigurationError), (500, ModelInferenceError)):
            post = Mock(return_value=response(status=status))
            with self.subTest(status=status), self.assertRaises(expected):
                GeminiClient(api_key="test", post_fn=post).generate_structured("x", VisualObservationResult)
            post.assert_called_once()

    def test_fail_closed_on_invalid_or_incomplete_data(self):
        for result, finish, expected in (({}, "STOP", MalformedModelOutputError), ({}, "MAX_TOKENS", ModelInferenceError)):
            with self.subTest(finish=finish), self.assertRaises(expected):
                GeminiClient(api_key="test", post_fn=Mock(return_value=response(result, finish=finish))).generate_structured("x", VisualObservationResult)

    def test_timeout_and_connection(self):
        for error, expected in ((httpx.ReadTimeout("test"), ModelTimeoutError), (httpx.ConnectTimeout("test"), ModelConnectionError)):
            with self.subTest(error=error), self.assertRaises(expected):
                GeminiClient(api_key="test", post_fn=Mock(side_effect=error)).generate_structured("x", VisualObservationResult)

    def test_invalid_images_no_request(self):
        post = Mock()
        for image in (b"not an image", "path.jpg", b"\xff\xd8\xff" + b"x" * (12 * 1024 * 1024)):
            with self.subTest(kind=type(image)), self.assertRaises(ModelConfigurationError):
                GeminiClient(api_key="test", post_fn=post).generate_structured("x", VisualObservationResult, images=[image])
        post.assert_not_called()


if __name__ == "__main__":
    unittest.main()


class PublicBetaProviderGuardTests(unittest.TestCase):
    def test_denied_guard_prevents_http(self):
        from contextlib import contextmanager
        @contextmanager
        def blocked():
            raise ModelInferenceError("quota")
            yield
        post = Mock()
        with self.assertRaises(ModelInferenceError):
            GeminiClient(api_key="test", post_fn=post, request_guard=blocked).generate_structured("x", VisualObservationResult)
        post.assert_not_called()

    def test_guard_runs_for_each_http_attempt_including_error(self):
        from contextlib import contextmanager
        events = []
        @contextmanager
        def guarded():
            events.append("reserve")
            try:
                yield
            finally:
                events.append("release")
        post = Mock(side_effect=httpx.ReadTimeout("sample"))
        with self.assertRaises(ModelTimeoutError):
            GeminiClient(api_key="test", post_fn=post, request_guard=guarded).generate_structured("x", VisualObservationResult)
        self.assertEqual(events, ["reserve", "release"])
        post.assert_called_once()

    def test_public_beta_input_cap_before_http(self):
        from contextlib import nullcontext
        post = Mock()
        with self.assertRaises(ModelConfigurationError):
            GeminiClient(api_key="test", post_fn=post, request_guard=nullcontext).generate_structured(
                "x", VisualObservationResult, images=[b"\xff\xd8\xff" + b"x" * (2*1024*1024)])
        post.assert_not_called()

    def test_public_beta_guard_requires_matching_consent_and_identity(self):
        import sys
        from unittest.mock import MagicMock
        from services.beta_model_guard import session_request_guard
        from services.public_beta import BetaLimits
        ui = MagicMock()
        db=MagicMock()
        db.backend="postgres"
        db._farmer_id="subject"
        ui.session_state={"database": db, "beta_assent": "other"}
        with patch.dict(sys.modules, {"streamlit":ui}), patch("services.auth.get_current_user", return_value={"id":"subject"}), patch("services.beta_model_guard.BetaLimits.load", return_value=BetaLimits(10,6,12,2,30)), patch("services.beta_model_guard.reserve_request") as reserve:
            with self.assertRaises(ModelConfigurationError):
                session_request_guard()
            reserve.assert_not_called()
            ui.session_state["beta_assent"]="subject"
            guard=session_request_guard()
            with guard():
                pass
            reserve.assert_called_once_with(db,BetaLimits(10,6,12,2,30))
