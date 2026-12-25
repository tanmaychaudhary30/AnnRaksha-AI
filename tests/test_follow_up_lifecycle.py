"""Exercise the page's lifecycle with a simulated UI/model and real SQLite."""
import os
import runpy
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from services.database import Database
from services.investigation import InvestigationInput
from tools.model_client import ModelTimeoutError
from tools.schemas import InvestigationReport
from tools.weather import WeatherLocation


class RerunRequested(Exception):
    pass


class FollowUpLifecycleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Database(Path(temp.name) / "test.sqlite3")
        self.addCleanup(self.db.close)
        self.farmer_id = "test-farmer"
        self.db.ensure_farmer({
            "id": self.farmer_id, "email": "test@example.com", "name": "Test"
        })
        field = self.db.create_field(
            self.farmer_id, name="Test", crop="tomato", location="",
            area="", season="", growing_season="", details=""
        )
        self.investigation = InvestigationInput(
            crop="tomato", language="en", problem_description="Yellow leaves",
            symptom_progression="", affected_parts=("Leaves",),
            fertilizer_history="", irrigation_information="",
            additional_context="", image_bytes=(b"test-image",),
            image_names=("test.jpg",),
        )
        self.report = InvestigationReport(
            crop="tomato", observations=[], possible_causes=[],
            missing_information=["Irrigation history"],
            follow_up_questions=["How often do you water?"],
            diagnosis_status="inconclusive", expert_review_required=True,
            treatment_recommendation=None,
        )
        self.pending = {
            "id": "test-case", "farmer_id": self.farmer_id,
            "investigation": self.investigation, "report": self.report,
            "rounds": 0, "field_id": field["id"],
            "image_records": [("test.jpg", "image/jpeg", b"test-image")],
        }
        self.ui = MagicMock()
        self.ui.session_state = {
            "database": self.db, "farmer_id": self.farmer_id,
            "pending_follow_up": self.pending,
        }
        self.ui.rerun.side_effect = RerunRequested
        self.ui.button.return_value = False
        self.ui.checkbox.return_value = False
        self.ui.text_area.return_value = ""
        self.model = MagicMock(return_value=self.report)
        self.raw_soil = {}
        self.page = Path(__file__).resolve().parents[1] / "pages/new_investigation.py"

    def render(self, *, action=None, answer="", unknown=False, rerun=False):
        self.ui.text_area.return_value = answer
        self.ui.checkbox.return_value = unknown
        self.ui.form_submit_button.side_effect = lambda label, **kw: label == action
        with patch.dict(sys.modules, {
            "streamlit": self.ui, "components.layout": MagicMock(),
        }), patch("services.investigation.run_investigation", self.model), \
                patch("tools.model_client.GemmaClient"), \
                patch("components.soil.render_soil_inputs", return_value=self.raw_soil):
            if rerun:
                with self.assertRaises(RerunRequested):
                    runpy.run_path(str(self.page))
            else:
                runpy.run_path(str(self.page))

    def saved_cases(self):
        return self.db.list_investigations(self.farmer_id)

    def submit_initial(self, *, rerun, weather_location=None):
        self.ui.session_state.pop("pending_follow_up")
        field = self.db.list_fields(self.farmer_id)[0]
        options = ["en", field]
        if weather_location is not None:
            self.ui.session_state[f"intake_{self.farmer_id}_weather_results"] = (weather_location,)
            self.ui.session_state[f"intake_{self.farmer_id}_weather_generation"] = "test"
            options.append(weather_location)
        self.ui.selectbox.side_effect = options
        upload = MagicMock()
        upload.name = "test.jpg"
        upload.type = "image/jpeg"
        upload.getvalue.return_value = b"test-image"
        self.ui.file_uploader.return_value = [upload]
        self.ui.columns.return_value = [MagicMock()]
        self.ui.camera_input.return_value = None
        self.ui.multiselect.return_value = ["Leaves"]
        self.render(action="Submit investigation", answer="Yellow leaves", rerun=rerun)

    def test_cloud_submission_without_consent_never_calls_model(self):
        with patch.dict(os.environ, {"ANNRAKSHA_MODEL_BACKEND": "gemini"}):
            self.submit_initial(rerun=False)
        self.model.assert_not_called()
        self.assertEqual(self.saved_cases(), [])

    def test_selected_weather_location_forwarded_to_investigation(self):
        town = WeatherLocation(name="Sample Town", region="Uttar Pradesh", latitude=27.49, longitude=77.67)
        self.submit_initial(rerun=True, weather_location=town)
        self.assertEqual(self.model.call_args.args[0].weather_location, town)
        self.assertEqual(self.ui.session_state["pending_follow_up"]["investigation"].weather_location, town)

    def test_cloud_consent_blocks_investigation_even_with_selected_weather(self):
        town = WeatherLocation(name="Sample Town", region="Uttar Pradesh", latitude=27.49, longitude=77.67)
        with patch.dict(os.environ, {"ANNRAKSHA_MODEL_BACKEND": "gemini"}):
            self.submit_initial(rerun=False, weather_location=town)
        self.model.assert_not_called()
        self.assertEqual(self.saved_cases(), [])

    def test_switching_pending_local_case_to_cloud_does_not_send_data(self):
        with patch.dict(os.environ, {"ANNRAKSHA_MODEL_BACKEND": "gemini"}):
            self.render(action="Continue", answer="Every two days")
        self.model.assert_not_called()
        self.assertEqual(self.pending["rounds"], 0)

    def test_voice_follow_up_does_not_consume_round_or_call_investigation(self):
        self.pending["model_backend"] = "gemini"
        with patch.dict(os.environ, {"ANNRAKSHA_MODEL_BACKEND": "gemini"}), \
                patch("components.voice.handle_transcription") as voice:
            self.render(action="Transcribe recording", answer="Existing answer")
        voice.assert_called_once()
        self.assertEqual(voice.call_args.kwargs["current_text"], "Existing answer")
        self.model.assert_not_called()
        self.assertEqual(self.pending["rounds"], 0)
        self.assertEqual(self.saved_cases(), [])

    def test_initial_voice_does_not_submit_investigation(self):
        self.ui.session_state.pop("pending_follow_up")
        field = self.db.list_fields(self.farmer_id)[0]
        self.ui.selectbox.side_effect = ["hi", field]
        with patch.dict(os.environ, {"ANNRAKSHA_MODEL_BACKEND": "gemini"}), \
                patch("components.voice.handle_transcription") as voice:
            self.render(action="रिकॉर्डिंग को लिखें", answer="पहले से लिखा गया")
        voice.assert_called_once()
        self.assertEqual(voice.call_args.kwargs["language"], "hi")
        self.model.assert_not_called()
        self.assertNotIn("pending_follow_up", self.ui.session_state)
        self.assertEqual(self.saved_cases(), [])

    def test_soil_context_forwarded_and_retained_for_follow_up(self):
        self.raw_soil = {"source": "card_transcribed", "ph": "6.5"}
        self.submit_initial(rerun=True)
        self.assertEqual(self.model.call_args.args[0].soil.ph, 6.5)
        self.assertEqual(self.ui.session_state["pending_follow_up"]["investigation"].soil.ph, 6.5)
        self.render(action="Continue", answer="No changes", rerun=True)
        self.assertEqual(self.model.call_args.args[0].soil.ph, 6.5)

    def test_invalid_soil_prevents_case_and_model_call(self):
        self.raw_soil = {"source": "card_transcribed", "ph": "15"}
        self.submit_initial(rerun=False)
        self.model.assert_not_called()
        self.assertEqual(self.saved_cases(), [])
        self.assertNotIn("pending_follow_up", self.ui.session_state)

    def test_initial_report_with_questions_enters_pending_state(self):
        self.submit_initial(rerun=True)
        pending = self.ui.session_state["pending_follow_up"]
        self.assertEqual(pending["rounds"], 0)
        self.assertEqual(pending["farmer_id"], self.farmer_id)
        self.assertIs(pending["report"], self.report)
        self.assertEqual(self.saved_cases(), [])

    def test_initial_report_without_questions_saves_immediately(self):
        self.model.return_value = self.report.model_copy(update={
            "follow_up_questions": []
        })
        self.submit_initial(rerun=False)
        self.assertNotIn("pending_follow_up", self.ui.session_state)
        self.assertEqual(len(self.saved_cases()), 1)
        self.model.assert_called_once()

    def test_three_successful_answers_finalize_even_if_model_has_more_questions(self):
        for index in range(3):
            self.model.return_value = self.report.model_copy(update={
                "follow_up_questions": [f"Question {index + 2}?"]
            })
            self.render(action="Continue", answer=f"Answer {index + 1}",
                        rerun=index < 2)
            key = self.ui.text_area.call_args.kwargs["key"]
            self.assertEqual(key, f"investigation_follow_up_test-case_{index + 1}_answer")
            self.assertEqual(self.ui.checkbox.call_args.kwargs["key"],
                             f"investigation_follow_up_test-case_{index + 1}_unknown")
        self.assertEqual(self.model.call_count, 3)
        self.assertNotIn("pending_follow_up", self.ui.session_state)
        cases = self.saved_cases()
        self.assertEqual(len(cases), 1)
        case = cases[0]
        self.assertEqual(case["id"], self.ui.session_state["selected_investigation_id"])
        self.assertIn("Follow-up question: How often do you water?\nFollow-up answer: Answer 1",
                      case["additional_context"])
        self.assertIn("Follow-up question: Question 3?\nFollow-up answer: Answer 3",
                      case["additional_context"])
        self.assertEqual(case["report"].diagnosis_status, "inconclusive")
        self.assertTrue(case["report"].expert_review_required)
        self.assertEqual(case["report"].missing_information, self.report.missing_information)
        self.assertEqual(case["report"].follow_up_questions, ["Question 4?"])

    def test_manual_finalize_uses_existing_report_without_new_model_call(self):
        self.render(action="Finalize investigation", answer="Unsubmitted answer")
        self.model.assert_not_called()
        self.assertNotIn("pending_follow_up", self.ui.session_state)
        case = self.saved_cases()[0]
        self.assertEqual(case["additional_context"], "")
        self.assertEqual(case["report"], self.report)

    def test_natural_completion_saves_before_limit(self):
        self.model.return_value = self.report.model_copy(update={
            "follow_up_questions": [], "missing_information": []
        })
        self.render(action="Continue", answer="Daily")
        self.model.assert_called_once()
        self.assertEqual(len(self.saved_cases()), 1)
        self.assertNotIn("pending_follow_up", self.ui.session_state)

    def test_timeout_keeps_previous_report_and_round_available(self):
        self.model.side_effect = ModelTimeoutError("Timeout")
        self.render(action="Continue", answer="Daily")
        self.ui.error.assert_called_with("Timeout")
        self.assertEqual(self.pending["rounds"], 0)
        self.assertIs(self.pending["investigation"], self.investigation)
        self.assertIs(self.pending["report"], self.report)
        self.assertEqual(self.saved_cases(), [])

    def test_empty_answer_rejected_and_unknown_is_recorded(self):
        self.render(action="Continue", answer="  ")
        self.model.assert_not_called()
        self.render(action="Continue", unknown=True, rerun=True)
        self.assertIn("Follow-up answer: I don't know",
                      self.pending["investigation"].additional_context)
        self.assertEqual(self.pending["rounds"], 1)

    def test_database_failure_can_retry_without_inference(self):
        with patch.object(self.db, "create_investigation",
                          side_effect=sqlite3.OperationalError("locked")):
            self.render(action="Finalize investigation", rerun=True)
        self.assertTrue(self.pending["finalize_requested"])
        self.assertEqual(self.saved_cases(), [])
        self.ui.button.return_value = True
        self.render()
        self.assertEqual(len(self.saved_cases()), 1)
        self.model.assert_not_called()

    def test_legacy_session_cannot_save_unavailable_report(self):
        self.pending.pop("report")
        self.render()
        self.ui.warning.assert_called()
        self.assertEqual(self.saved_cases(), [])
        self.model.assert_not_called()


if __name__ == "__main__":
    unittest.main()
