"""Offline audio request, consent, and safe readout tests."""
import base64
import io
import json
import sys
import unittest
import wave
from unittest.mock import MagicMock, Mock, patch

from components.voice import handle_transcription, prepare_voice_text, report_readout, speech_html
from services.voice import append_transcript, checked_wav, transcribe_recording
from tools.model_client import GeminiClient, GemmaClient, ModelConfigurationError, ModelInferenceError
from tools.schemas import SpeechTranscript, InvestigationReport
from test_hosted_model_client import response
from test_investigation import VALID_REPORT


def sample_wav(frames=1600, rate=16000, channels=1):
    stream = io.BytesIO()
    with wave.open(stream, "wb") as wav:
        wav.setnchannels(channels)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(b"\0\0" * frames * channels)
    return stream.getvalue()


class VoiceTests(unittest.TestCase):
    def test_hosted_audio_only_and_hindi_transcript(self):
        audio = sample_wav()
        post = Mock(return_value=response({"transcript": "पत्ते पीले हो रहे हैं।"}))
        client = GeminiClient(api_key="test", post_fn=post)
        self.assertEqual(transcribe_recording(audio, "hi", consent=True, client=client),
                         "पत्ते पीले हो रहे हैं।")
        parts = post.call_args.kwargs["json"]["contents"][0]["parts"]
        self.assertEqual(len(parts), 2)
        self.assertIn("Hindi", parts[0]["text"])
        self.assertEqual(parts[1]["inlineData"]["mimeType"], "audio/wav")
        self.assertEqual(base64.b64decode(parts[1]["inlineData"]["data"]), audio)
        post.assert_called_once()

    def test_no_consent_no_request(self):
        post = Mock()
        with self.assertRaises(ModelConfigurationError):
            transcribe_recording(sample_wav(), "en", consent=False,
                                 client=GeminiClient(api_key="test", post_fn=post))
        post.assert_not_called()

    def test_local_never_falls_back_to_cloud(self):
        chat = Mock()
        with self.assertRaises(ModelConfigurationError):
            transcribe_recording(sample_wav(), "en", consent=True,
                                 client=GemmaClient(chat_fn=chat))
        chat.assert_not_called()

    def test_invalid_recordings_and_bounds(self):
        for data in (b"", b"not WAV", sample_wav()[:-2], sample_wav(rate=44100),
                     sample_wav(channels=2), sample_wav(frames=960001)):
            with self.subTest(size=len(data)), self.assertRaises(ModelConfigurationError):
                checked_wav(data)
        self.assertEqual(checked_wav(sample_wav()), sample_wav())

    def test_audio_cannot_be_combined_with_photos(self):
        post = Mock()
        with self.assertRaises(ModelConfigurationError):
            GeminiClient(api_key="test", post_fn=post).generate_structured(
                "x", SpeechTranscript, audio=sample_wav(), images=[b"\xff\xd8\xfffixture"])
        post.assert_not_called()

    def test_empty_or_excessive_transcript_rejected(self):
        for value in ("   ", "a" * 4001):
            with self.subTest(length=len(value)), self.assertRaises(ModelInferenceError):
                transcribe_recording(sample_wav(), "en", consent=True,
                                     client=GeminiClient(api_key="test", post_fn=Mock(
                                         return_value=response({"transcript": value}))))

    def test_append_retains_typed_context(self):
        self.assertEqual(append_transcript("Already typed", "New speech"), "Already typed\nNew speech")

    def test_ui_consent_required_before_client_creation(self):
        ui = MagicMock()
        with patch.dict(sys.modules, {"streamlit": ui}), patch("components.voice.create_model_client") as client:
            handle_transcription(Mock(), False, key="field", current_text="Text", language="en")
        client.assert_not_called()
        ui.rerun.assert_not_called()

    def test_ui_transcript_queued_not_submitted_then_applied(self):
        ui = MagicMock()
        ui.session_state = {"field": "Typed"}
        audio = Mock()
        audio.getvalue.return_value = sample_wav()
        with patch.dict(sys.modules, {"streamlit": ui}), patch("components.voice.create_model_client"), \
                patch("components.voice.transcribe_recording", return_value="Spoken"):
            handle_transcription(audio, True, key="field", current_text="Typed", language="en")
            self.assertEqual(ui.session_state["field"], "Typed")
            self.assertEqual(ui.session_state["field_voice_update"], "Typed\nSpoken")
            ui.rerun.assert_called_once()
            prepare_voice_text("field", "en")
            self.assertEqual(ui.session_state["field"], "Typed\nSpoken")
            self.assertFalse(ui.session_state["field_voice_consent"])

    def test_ui_transcription_failure_preserves_text(self):
        ui = MagicMock()
        ui.session_state = {"field": "Typed"}
        with patch.dict(sys.modules, {"streamlit": ui}), patch("components.voice.create_model_client"), \
                patch("components.voice.transcribe_recording", side_effect=ModelInferenceError("Unavailable")):
            handle_transcription(Mock(), True, key="field", current_text="Typed", language="hi")
        self.assertEqual(ui.session_state, {"field": "Typed"})
        ui.rerun.assert_not_called()

    def test_speech_text_cannot_escape_json_script(self):
        attack = "</script><script>alert(1)</script>\u2028 हिंदी"
        html = speech_html(attack, "hi")
        self.assertNotIn(attack, html)
        self.assertNotIn("<script>alert", html)
        raw = html.split('id="voice-data">', 1)[1].split("</script>", 1)[0]
        self.assertEqual(json.loads(raw), {"text": attack, "language": "hi-IN"})
        self.assertIn("localService===true", html)

    def test_readout_retains_uncertainty_and_no_treatment(self):
        report = InvestigationReport.model_validate(VALID_REPORT)
        english = report_readout(report, "en")
        hindi = report_readout(report, "hi")
        self.assertIn("No confirmed diagnosis", english)
        self.assertIn("Expert review is required", english)
        self.assertIn("रोग की पुष्टि नहीं हुई", hindi)
        self.assertIn("विशेषज्ञ", hindi)


if __name__ == "__main__":
    unittest.main()
