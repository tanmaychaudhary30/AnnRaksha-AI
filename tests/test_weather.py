"""Offline provider contract, lifecycle and source-separation tests."""
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, Mock, patch

import httpx

from components.weather import render_town_search, select_weather_location
from services.database import Database
from services.investigation import InvestigationService, InvestigationInputError
from tools.schemas import InvestigationReport
from tools.weather import WeatherClient, WeatherError, WeatherLocation, FORECAST_URL, GEOCODING_URL
from test_investigation import FakeClient, FakeRAGIndex, make_input, make_evidence

NOW = datetime(2026, 12, 25, 7, 0, tzinfo=timezone.utc)
LOCATION = WeatherLocation(name="Mathura", region="Uttar Pradesh", latitude=27.49, longitude=77.67)


def payload():
    return {
        "latitude": 27.5, "longitude": 77.625,
        "timezone": "Asia/Kolkata", "utc_offset_seconds": 19800,
        "current_units": {"temperature_2m": "°C", "relative_humidity_2m": "%", "wind_speed_10m": "km/h"},
        "current": {"time": "2026-12-25T12:30", "temperature_2m": 19.5,
                    "relative_humidity_2m": 71, "wind_speed_10m": 9.2},
        "daily_units": {"temperature_2m_min": "°C", "temperature_2m_max": "°C", "precipitation_sum": "mm"},
        "daily": {"time": [f"2026-12-{day}" for day in range(22, 28)],
                  "temperature_2m_min": [10, 11, 9, 12, 13, 14],
                  "temperature_2m_max": [21, 22, 23, 24, 25, 26],
                  "precipitation_sum": [0, 1.2, 4.1, 0, 3.0, 2.2]},
    }


def http_response(body, url=FORECAST_URL, status=200):
    return httpx.Response(status, json=body, request=httpx.Request("GET", url))


def client(data=None, status=200):
    return WeatherClient(get_fn=Mock(return_value=http_response(data if data is not None else payload(), status=status)),
                         clock=lambda: NOW)


class WeatherTests(unittest.TestCase):
    def test_geocodes_indian_public_town_bounded(self):
        rows = [
            {"name": "Mathura", "admin1": "Uttar Pradesh", "latitude": 27.49, "longitude": 77.67, "country_code": "IN"},
            {"name": "Other", "latitude": 9.2, "longitude": 16.4, "country_code": "FR"},
            {"name": "Invalid", "latitude": None, "longitude": 77, "country_code": "IN"},
        ]
        get = Mock(return_value=http_response({"results": rows}, GEOCODING_URL))
        locations = WeatherClient(get_fn=get).search_locations("Mathura", "hi")
        self.assertEqual(locations, (LOCATION,))
        self.assertEqual(get.call_args.args[0], GEOCODING_URL)
        self.assertEqual(get.call_args.kwargs["params"]["countryCode"], "IN")
        self.assertEqual(get.call_args.kwargs["params"]["language"], "hi")
        self.assertEqual(get.call_args.kwargs["params"]["count"], 5)

    def test_invalid_query_does_not_call_network(self):
        get = Mock()
        for query in ("", "a", "x" * 81, "town\nprivate"):
            with self.subTest(query=query), self.assertRaises(WeatherError):
                WeatherClient(get_fn=get).search_locations(query)
        get.assert_not_called()

    def test_no_results_and_no_automatic_selection(self):
        get = Mock(return_value=http_response({}, GEOCODING_URL))
        self.assertEqual(WeatherClient(get_fn=get).search_locations("No town"), ())
        ui = MagicMock()
        ui.session_state = {"p_weather_results": (LOCATION,), "p_weather_generation": "1"}
        ui.selectbox.return_value = None
        with patch.dict(sys.modules, {"streamlit": ui}):
            self.assertIsNone(select_weather_location("p", "en"))
        self.assertIsNone(ui.selectbox.call_args.kwargs["options"][0])
        self.assertIn(LOCATION, ui.selectbox.call_args.kwargs["options"])

    def test_correct_weather_request_and_temporal_labels(self):
        api = client()
        result = api.fetch(LOCATION)
        self.assertEqual(result.temperature_c, 19.5)
        self.assertEqual(result.humidity_pct, 71)
        self.assertEqual(result.wind_kmh, 9.2)
        self.assertEqual([day.kind for day in result.daily],
                         ["recent_model_estimate"] * 3 + ["forecast"] * 3)
        self.assertEqual(result.daily[1].precipitation_mm, 1.2)
        self.assertEqual(result.valid_at.isoformat(), "2026-12-25T12:30:00+05:30")
        request = api._get.call_args
        self.assertEqual(request.args[0], FORECAST_URL)
        self.assertEqual(request.kwargs["params"]["past_days"], 3)
        self.assertEqual(request.kwargs["params"]["forecast_days"], 3)
        self.assertNotIn("apikey", request.kwargs["params"])
        self.assertFalse(request.kwargs["follow_redirects"])
        api._get.assert_called_once()

    def test_provider_errors_are_explicit_no_retry(self):
        for status in (400, 429, 503):
            api = client(status=status)
            with self.subTest(status=status), self.assertRaises(WeatherError):
                api.fetch(LOCATION)
            api._get.assert_called_once()
        get = Mock(side_effect=httpx.ReadTimeout("timeout"))
        with self.assertRaises(WeatherError):
            WeatherClient(get_fn=get).fetch(LOCATION)
        get.assert_called_once()

    def test_bad_weather_values_never_coerced_to_zero(self):
        for value in (None, "71", -2, 101, True):
            p = payload()
            p["current"]["relative_humidity_2m"] = value
            with self.subTest(value=value), self.assertRaises(WeatherError):
                client(p).fetch(LOCATION)

    def test_invalid_units_timestamps_grid_dates_and_lengths(self):
        variants = []
        for key, value in (("timezone", "GMT"), ("latitude", 1),
                           ("utc_offset_seconds", 0)):
            p = payload()
            p[key] = value
            variants.append(p)
        p = payload(); p["current_units"]["temperature_2m"] = "°F"; variants.append(p)
        p = payload(); p["current"]["time"] = "2026-12-24T12:30"; variants.append(p)
        p = payload(); p["current"]["time"] = "2026-12-25T15:30"; variants.append(p)
        p = payload(); p["daily"]["time"][4] = "2026-12-25"; variants.append(p)
        p = payload(); p["daily"]["precipitation_sum"].pop(); variants.append(p)
        p = payload(); p["daily"]["temperature_2m_min"][0] = 99; variants.append(p)
        p = payload(); p["daily"]["precipitation_sum"][0] = -3; variants.append(p)
        for index, p in enumerate(variants):
            with self.subTest(index=index), self.assertRaises(WeatherError):
                client(p).fetch(LOCATION)

    def test_search_ui_no_action_no_network(self):
        ui = MagicMock()
        ui.session_state = {}
        ui.form_submit_button.return_value = False
        with patch.dict(sys.modules, {"streamlit": ui}), patch("components.weather.WeatherClient") as api:
            render_town_search("owner", "en")
        api.assert_not_called()

    def test_failed_search_clears_previous_town(self):
        ui = MagicMock()
        ui.session_state = {"owner_weather_results": (LOCATION,)}
        ui.form_submit_button.return_value = True
        ui.text_input.return_value = "Other"
        with patch.dict(sys.modules, {"streamlit": ui}), patch("components.weather.WeatherClient") as api:
            api.return_value.search_locations.side_effect = WeatherError("offline")
            render_town_search("owner", "en")
        self.assertEqual(ui.session_state["owner_weather_results"], ())


class WeatherWorkflowTests(unittest.TestCase):
    def make_service(self, api=None, model=None):
        api = api or client()
        model = model or FakeClient()
        return InvestigationService(rag_index=FakeRAGIndex([make_evidence()]), model_client=model,
                                    weather_client=api), api, model

    def test_no_location_no_network_old_report_compatible(self):
        service, api, _ = self.make_service()
        report = service.investigate(make_input())
        self.assertEqual(report.weather.status, "not_requested")
        api._get.assert_not_called()
        legacy = report.model_dump()
        legacy.pop("weather")
        self.assertEqual(InvestigationReport.model_validate(legacy).weather.status, "not_requested")

    def test_location_context_separate_from_farmer_image_and_rag(self):
        service, api, model = self.make_service()
        case = replace(make_input(), weather_location=LOCATION)
        report = service.investigate(case)
        self.assertEqual(report.weather.status, "available")
        self.assertIn("WEATHER CONTEXT", model.calls[-1]["prompt"])
        self.assertIn('"humidity_pct":71.0', model.calls[-1]["prompt"])
        self.assertNotIn("Mathura", model.calls[-1]["prompt"])
        self.assertNotIn("77.67", model.calls[-1]["prompt"])
        self.assertNotIn("humidity_pct", service.rag_index.calls[0]["query"])
        self.assertEqual(len(report.observations), 3)
        self.assertTrue(report.expert_review_required)
        self.assertEqual(report.diagnosis_status, "inconclusive")
        self.assertTrue(any(step.role == "Weather Tool" for step in report.agent_trace))
        api._get.assert_called_once()

    def test_failure_keeps_investigation_and_no_fabricated_snapshot(self):
        service, api, model = self.make_service(api=client(status=429))
        report = service.investigate(replace(make_input(), weather_location=LOCATION))
        self.assertEqual(report.weather.status, "unavailable")
        self.assertIsNone(report.weather.snapshot)
        self.assertIn("unavailable or not requested", model.calls[-1]["prompt"])
        self.assertEqual(report.diagnosis_status, "inconclusive")
        api._get.assert_called_once()

    def test_follow_up_reuses_case_weather_without_network(self):
        for status in (200, 503):
            service, api, model = self.make_service(api=client(status=status))
            case = replace(make_input(), weather_location=LOCATION)
            original = service.investigate(case)
            updated = service.investigate(replace(case, additional_context="Watered yesterday."),
                                          prior_report=original)
            self.assertEqual(original.weather, updated.weather)
            api._get.assert_called_once()
            self.assertTrue(any("Reuse case weather" in s.action for s in updated.agent_trace))

    def test_invalid_input_never_fetches_weather(self):
        service, api, model = self.make_service()
        with self.assertRaises(InvestigationInputError):
            service.investigate(replace(make_input(image_bytes=()), weather_location=LOCATION))
        api._get.assert_not_called()
        self.assertFalse(model.calls)

    def test_weather_only_support_stays_weak_and_missing_source_removed(self):
        model = FakeClient()
        model.report.possible_causes[0].supporting_evidence = ["WEATHER CONTEXT: high humidity"]
        model.report.possible_causes[0].evidence_strength = "strong"
        service, _, _ = self.make_service(model=model)
        with_weather = service.investigate(replace(make_input(), weather_location=LOCATION))
        self.assertEqual(with_weather.possible_causes[0].evidence_strength, "weak")
        no_weather = service.investigate(make_input())
        self.assertEqual(no_weather.possible_causes[0].supporting_evidence, [])
        self.assertTrue(any("external weather claim removed" in note for note in no_weather.validation_notes))

    def test_database_round_trip_retains_original_snapshot(self):
        service, _, _ = self.make_service()
        report = service.investigate(replace(make_input(), weather_location=LOCATION))
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "case.sqlite3")
            try:
                farmer = db.ensure_farmer({"id": "demo", "email": "sample@example.com", "name": "Sample"})
                field = db.create_field(farmer["id"], name="Sample plot", crop="tomato",
                                        location="", area="", season="", growing_season="", details="")
                saved = db.create_investigation(farmer_id=farmer["id"], field_id=field["id"], crop="tomato",
                    problem_description="Sample", symptom_progression="", affected_parts=(),
                    fertilizer_history="", irrigation_information="", additional_context="", language="en",
                    report=report, image_records=[])
                self.assertEqual(saved["report"].weather, report.weather)
            finally:
                db.close()


if __name__ == "__main__":
    unittest.main()
