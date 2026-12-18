import copy
import json
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from app.ai import initialize_risk_model, predict_week_for_display, predict_week_risk

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "v4_risk_contract_cases.json"
_CASES = json.loads(_FIXTURES.read_text(encoding="utf-8"))["cases"]
_SAMPLE = _CASES[0]
_EMPTY_FIELDS = {"baseline_risk": None, "projected_risk": None, "factors": None}


class WeekRiskTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not initialize_risk_model():
            raise RuntimeError("Adult model coefficients did not load")

    def test_fixture_scores(self):
        for case in _CASES:
            with self.subTest(case=case["case_id"]):
                result = predict_week_risk(case["risk_input"], case["days"])
                self.assertEqual(set(result), set(case["expected_scores"]))
                for day_key, expected in case["expected_scores"].items():
                    self.assertEqual(
                        {field: result[day_key][field] for field in expected}, expected
                    )
                    self.assertIsInstance(result[day_key]["factors"], list)

    def test_input_is_not_modified(self):
        profile = copy.deepcopy(_SAMPLE["risk_input"])
        days = copy.deepcopy(_SAMPLE["days"])
        predict_week_risk(profile, days)
        self.assertEqual((profile, days), (_SAMPLE["risk_input"], _SAMPLE["days"]))

    def test_invalid_model_type_or_empty_schedule(self):
        self.assertIsNone(predict_week_risk({}, _SAMPLE["days"]))
        self.assertIsNone(predict_week_risk(_SAMPLE["risk_input"], []))

    def test_python_date_from_core(self):
        day = _SAMPLE["days"][0]
        result = predict_week_risk(
            _SAMPLE["risk_input"], [day | {"date": date.fromisoformat(day["date"])}]
        )
        self.assertEqual(result[day["date"]]["projected_risk"], 37)

    def test_no_adult_preload_keeps_child_model_available(self):
        child = _CASES[6]
        day_key = _SAMPLE["days"][0]["date"]
        with patch("app.ai.service._adult_model", None):
            adult_output = predict_week_risk(_SAMPLE["risk_input"], _SAMPLE["days"])
            child_output = predict_week_risk(child["risk_input"], child["days"])
        self.assertIsNone(adult_output[day_key]["projected_risk"])
        self.assertEqual(child_output[day_key]["projected_risk"], 46)

    def test_bad_coefficient_file_reports_not_ready(self):
        with tempfile.TemporaryDirectory() as directory, patch("app.ai.service._adult_model", None):
            bad_file = Path(directory) / "model.json"
            bad_file.write_text("{}", encoding="utf-8")
            self.assertFalse(initialize_risk_model(bad_file))

    def test_requests_do_not_load_the_coefficient_file(self):
        with patch("app.ai.service.Path.read_text", side_effect=AssertionError("request disk read")):
            result = predict_week_risk(_SAMPLE["risk_input"], _SAMPLE["days"])
        self.assertEqual(result["2026-12-22"]["baseline_risk"], 6)


class DisplayFallbackTest(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        if not initialize_risk_model():
            raise RuntimeError("Adult model coefficients did not load")

    async def test_success(self):
        result = await predict_week_for_display(_SAMPLE["risk_input"], _SAMPLE["days"])
        self.assertEqual(result["2026-12-22"]["projected_risk"], 37)

    async def test_none_falls_back_for_all_dates(self):
        with patch("app.ai.display.predict_week_risk", return_value=None):
            result = await predict_week_for_display(_SAMPLE["risk_input"], _SAMPLE["days"])
        self.assertEqual(result, {day["date"]: _EMPTY_FIELDS for day in _SAMPLE["days"]})

    async def test_exception_falls_back_without_logging_input(self):
        with (
            patch("app.ai.display.predict_week_risk", side_effect=ValueError("private fixture data")),
            self.assertLogs("app.ai.display", level="WARNING") as logs,
        ):
            result = await predict_week_for_display(_SAMPLE["risk_input"], _SAMPLE["days"])
        self.assertTrue(all(fields == _EMPTY_FIELDS for fields in result.values()))
        self.assertIn("ValueError", logs.output[0])
        self.assertNotIn("private fixture data", logs.output[0])

    async def test_only_missing_dates_get_the_fallback(self):
        data = {"baseline_risk": 0, "projected_risk": 0, "factors": ["확보"]}
        with patch("app.ai.display.predict_week_risk", return_value={"2026-12-22": data}):
            result = await predict_week_for_display(_SAMPLE["risk_input"], _SAMPLE["days"])
        self.assertEqual(result["2026-12-22"], data)
        self.assertEqual(result["2026-12-23"], _EMPTY_FIELDS)

    async def test_300_ms_window_falls_back_for_slow_prediction(self):
        def slow_prediction(profile, days):
            time.sleep(0.40)
            return predict_week_risk(profile, days)

        with (
            patch("app.ai.display.predict_week_risk", side_effect=slow_prediction),
            self.assertLogs("app.ai.display", level="WARNING") as logs,
        ):
            result = await predict_week_for_display(_SAMPLE["risk_input"], _SAMPLE["days"])
        self.assertTrue(all(fields == _EMPTY_FIELDS for fields in result.values()))
        self.assertIn("TimeoutError", logs.output[0])


if __name__ == "__main__":
    unittest.main()
