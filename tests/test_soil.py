"""Soil Health Card input validation, provenance, isolation and persistence."""
from dataclasses import replace
from datetime import date
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from components.soil import render_soil_context, render_soil_inputs
from services.database import Database
from services.investigation import InvestigationService
from tools.schemas import InvestigationReport
from tools.soil import NUTRIENTS, NutrientReading, SoilInputError, parse_soil_input
from test_investigation import FakeClient, FakeRAGIndex, make_input, make_evidence
from pydantic import ValidationError

TODAY = date(2026, 12, 25)


def sample_raw():
    return {
        "source": "card_transcribed", "sample_date": date(2026, 11, 25),
        "texture": "loamy", "ph": "7.2", "ec_ds_m": "0.65", "oc_pct": "0.40",
        "nutrients": {
            "N": {"value": "220", "unit_choice": ("kg/ha", None), "rating": "low"},
            "P": {"value": "15", "unit_choice": ("kg/ha", "P2O5"), "rating": "medium"},
            "K": {"value": "275", "unit_choice": ("kg/ha", "not_stated"), "rating": None},
            "Zn": {"value": "", "unit_choice": None, "rating": "low"},
        },
    }


def sample():
    return parse_soil_input(sample_raw(), today=TODAY)


class SoilInputTests(unittest.TestCase):
    def test_blank_is_not_zero_and_not_a_sample(self):
        self.assertIsNone(parse_soil_input({}, today=TODAY))
        self.assertIsNone(parse_soil_input({"source": "not_provided", "ph": " "}, today=TODAY))

    def test_full_source_values_and_ratings_retained(self):
        data = sample()
        self.assertEqual(data.source, "card_transcribed")
        self.assertEqual(data.ph, 7.2)
        self.assertEqual(data.ec_ds_m, 0.65)
        self.assertEqual(data.oc_pct, 0.4)
        self.assertEqual(data.nutrients[1].basis, "P2O5")
        self.assertEqual(data.nutrients[1].value, 15)
        self.assertEqual(data.nutrients[2].basis, "not_stated")
        self.assertIsNone(data.nutrients[3].value)
        self.assertIsNone(data.nutrients[3].unit)
        review = data.review()
        self.assertEqual(review["reported_low_ratings"], ["N", "Zn"])
        self.assertEqual(len(review["recorded_parameters"]), 7)
        self.assertEqual(len(review["numeric_parameters"]), 6)
        self.assertEqual(review["sample_age_days_at_intake"], 30)
        self.assertFalse(review["record_verified_by_app"])

    def test_all_twelve_supported_without_inference(self):
        raw = sample_raw()
        raw["nutrients"] = {
            name: {"value": "1", "unit_choice": ("mg/kg", "not_stated" if name in {"P", "K"} else None)}
            for name in NUTRIENTS
        }
        review = parse_soil_input(raw, today=TODAY).review()
        self.assertEqual(len(review["numeric_parameters"]), 12)
        self.assertEqual(review["missing_parameters"], [])
        self.assertEqual(review["reported_low_ratings"], [])

    def test_zero_is_preserved(self):
        result = parse_soil_input({"source": "farmer_reported", "oc_pct": "0",
            "nutrients": {"N": {"value": "0", "unit_choice": ("kg/ha", None)}}}, today=TODAY)
        self.assertEqual(result.oc_pct, 0)
        self.assertEqual(result.nutrients[0].value, 0)
        self.assertIsNone(result.ph)

    def test_invalid_number_or_range_rejected(self):
        for field, text in (("ph", "-1"), ("ph", "14.1"), ("ph", "NaN"),
                            ("ec_ds_m", "inf"), ("oc_pct", "110"),
                            ("ph", "ND"), ("ec_ds_m", "<0.1"), ("oc_pct", "0,4")):
            with self.subTest(field=field, text=text), self.assertRaises(SoilInputError):
                parse_soil_input({"source": "card_transcribed", field: text}, today=TODAY)

    def test_invalid_nutrient_value_or_unit_rejected(self):
        for entry in (
            {"value": "12"}, {"value": "-1", "unit_choice": ("kg/ha", None)},
            {"value": "5", "unit_choice": ("mg/L", None)},
            {"value": "", "unit_choice": ("kg/ha", None)},
            {"value": "6", "unit_choice": ("kg/ha", "K2O")},
        ):
            with self.subTest(entry=entry), self.assertRaises(SoilInputError):
                parse_soil_input({"source": "card_transcribed", "nutrients": {"N": entry}}, today=TODAY)

    def test_p_k_chemical_basis_not_guessed(self):
        with self.assertRaises(SoilInputError):
            parse_soil_input({"source": "card_transcribed",
                              "nutrients": {"P": {"value": "9", "unit_choice": ("kg/ha", None)}}}, today=TODAY)
        for nutrient, basis in (("P", "P2O5"), ("K", "K2O"), ("P", "not_stated")):
            result = parse_soil_input({"source": "card_transcribed",
                "nutrients": {nutrient: {"value": "9", "unit_choice": ("kg/ha", basis)}}}, today=TODAY)
            self.assertEqual(result.nutrients[0].basis, basis)
            self.assertEqual(result.nutrients[0].value, 9)

    def test_source_required_if_any_data_entered(self):
        for raw in ({"ph": "7"}, {"texture": "loamy"}, {"sample_date": TODAY}):
            with self.assertRaises(SoilInputError):
                parse_soil_input(raw, today=TODAY)

    def test_empty_selected_source_not_claimed_as_measurement(self):
        with self.assertRaises(SoilInputError):
            parse_soil_input({"source": "card_transcribed"}, today=TODAY)

    def test_future_date_rejected_unknown_date_preserved(self):
        with self.assertRaises(SoilInputError):
            parse_soil_input({"source": "card_transcribed", "ph": "7",
                              "sample_date": date(2027, 1, 1)}, today=TODAY)
        result = parse_soil_input({"source": "farmer_reported", "texture": "sandy"}, today=TODAY)
        self.assertIsNone(result.review()["sample_age_days_at_intake"])
        self.assertEqual(result.review()["recorded_parameters"], [])

    def test_invalid_schema_and_duplicate_nutrients_rejected(self):
        with self.assertRaises(ValidationError):
            NutrientReading(nutrient="Mg", value=2, unit="kg/ha")
        from tools.soil import SoilSample
        raw = sample().model_dump()
        raw["nutrients"] += (raw["nutrients"][0],)
        with self.assertRaises(ValidationError):
            SoilSample.model_validate(raw)

    def test_ui_defaults_no_soil_and_no_unit(self):
        ui = MagicMock()
        ui.radio.return_value = "not_provided"
        ui.date_input.return_value = None
        ui.text_input.return_value = ""
        ui.selectbox.return_value = None
        ui.columns.side_effect = lambda *args, **kwargs: [MagicMock(), MagicMock(), MagicMock()]
        with patch.dict(sys.modules, {"streamlit": ui}):
            raw = render_soil_inputs("test", "en")
        self.assertIsNone(parse_soil_input(raw, today=TODAY))
        self.assertEqual(len(raw["nutrients"]), 9)
        self.assertIsNone(ui.date_input.call_args.kwargs["value"])

    def test_report_table_keeps_blank_values_and_reported_ratings(self):
        ui = MagicMock()
        with patch.dict(sys.modules, {"streamlit": ui}):
            render_soil_context(sample(), "en")
        rows = ui.dataframe.call_args.args[0]
        self.assertEqual(len(rows), 12)
        zn = next(row for row in rows if row["Parameter"] == "Zinc (Zn)")
        self.assertEqual(zn["Reported value"], "Not provided")
        self.assertEqual(zn["Reported rating"], "Low")
        p = next(row for row in rows if row["Parameter"] == "Phosphorus (P)")
        self.assertEqual(p["Reported value"], "15 kg/ha (P2O5)")


class SoilWorkflowTests(unittest.TestCase):
    def make_service(self, model=None):
        model = model or FakeClient()
        return InvestigationService(rag_index=FakeRAGIndex([make_evidence()]), model_client=model), model

    def test_legacy_no_soil_and_no_fake_measurement(self):
        service, model = self.make_service()
        report = service.investigate(make_input())
        self.assertIsNone(report.soil)
        self.assertIn("no structured soil sample supplied", model.calls[-1]["prompt"])
        legacy = report.model_dump()
        legacy.pop("soil")
        self.assertIsNone(InvestigationReport.model_validate(legacy).soil)

    def test_soil_provenance_separation_and_no_extra_model_call(self):
        service, model = self.make_service()
        case = replace(make_input(), soil=sample())
        report = service.investigate(case)
        self.assertEqual(report.soil, case.soil)
        self.assertEqual(len(model.calls), 2)
        self.assertIn('"source":"card_transcribed"', model.calls[-1]["prompt"])
        self.assertIn('"basis":"P2O5"', model.calls[-1]["prompt"])
        self.assertIn("reported_low_ratings", model.calls[-1]["prompt"])
        self.assertNotIn("P2O5", service.rag_index.calls[0]["query"])
        self.assertEqual(len(report.observations), 3)
        self.assertTrue(report.expert_review_required)
        self.assertEqual(report.diagnosis_status, "inconclusive")
        self.assertIsNone(report.treatment_recommendation)
        self.assertTrue(any(step.role == "Soil Tool" for step in report.agent_trace))

    def test_missing_soil_marker_removed_but_available_marker_retained(self):
        model = FakeClient()
        model.report.possible_causes[0].supporting_evidence = [
            "SOIL N: reported low", "SOIL B: purported low", "EVIDENCE 1: soil pH can matter"]
        model.report.possible_causes[0].evidence_strength = "moderate"
        service, _ = self.make_service(model)
        report = service.investigate(replace(make_input(), soil=sample()))
        cause = report.possible_causes[0]
        self.assertIn("SOIL N: reported low", cause.supporting_evidence)
        self.assertNotIn("SOIL B: purported low", cause.supporting_evidence)
        self.assertIn("EVIDENCE 1: soil pH can matter", cause.supporting_evidence)
        self.assertEqual(cause.evidence_strength, "weak")
        self.assertTrue(any("unsupported soil parameter" in note for note in report.validation_notes))

    def test_absent_soil_marker_rejected_and_rateless_source_weak(self):
        model = FakeClient()
        model.report.possible_causes[0].supporting_evidence = ["SOIL N: reported low"]
        model.report.possible_causes[0].evidence_strength = "strong"
        service, _ = self.make_service(model)
        report = service.investigate(make_input())
        self.assertEqual(report.possible_causes[0].supporting_evidence, [])
        self.assertEqual(report.possible_causes[0].evidence_strength, "weak")
        report = service.investigate(replace(make_input(), soil=sample()))
        self.assertEqual(report.possible_causes[0].evidence_strength, "weak")

    def test_numeric_soil_claim_not_displayed_as_supplied_reading(self):
        model = FakeClient()
        model.report.possible_causes[0].supporting_evidence = [
            "SOIL N: 900 kg/ha", "SOIL N: possible nutrient limitation (EVIDENCE 1)"]
        service, _ = self.make_service(model)
        report = service.investigate(replace(make_input(), soil=sample()))
        self.assertEqual(report.soil.nutrients[0].value, 220)
        self.assertNotIn("SOIL N: 900 kg/ha", report.possible_causes[0].supporting_evidence)
        self.assertIn("SOIL N: possible nutrient limitation (EVIDENCE 1)",
                      report.possible_causes[0].supporting_evidence)
        self.assertTrue(any("numeric soil-marked claim" in note for note in report.validation_notes))

    def test_follow_up_retains_original_soil_sample(self):
        service, model = self.make_service()
        case = replace(make_input(), soil=sample())
        original = service.investigate(case)
        updated = service.investigate(replace(case, additional_context="Watered recently."),
                                      prior_report=original)
        self.assertEqual(updated.soil, original.soil)
        self.assertEqual(len(model.calls), 3)

    def test_database_round_trip_preserves_soil_provenance(self):
        service, _ = self.make_service()
        report = service.investigate(replace(make_input(), soil=sample()))
        with tempfile.TemporaryDirectory() as directory:
            db = Database(Path(directory) / "case.sqlite3")
            try:
                farmer = db.ensure_farmer({"id": "demo", "email": "", "name": "Sample"})
                field = db.create_field(farmer["id"], name="Sample", crop="tomato",
                    location="", area="", season="", growing_season="", details="")
                saved = db.create_investigation(farmer_id=farmer["id"], field_id=field["id"], crop="tomato",
                    problem_description="Sample", symptom_progression="", affected_parts=(),
                    fertilizer_history="", irrigation_information="", additional_context="", language="en",
                    report=report, image_records=[])
                self.assertEqual(saved["report"].soil, report.soil)
            finally:
                db.close()


if __name__ == "__main__":
    unittest.main()
