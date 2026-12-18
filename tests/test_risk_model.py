"""R01~R07. 위험 지수 모듈 단독 시험(unittest). DB·FastAPI·pytest를 import하지 않는다."""

import asyncio
import copy
import json
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

import app.ai as ai_module

DATA_PATH = Path(__file__).resolve().parents[1] / "DeundeunHankki_Risk_Data.json"
DATA = json.loads(DATA_PATH.read_text(encoding="utf-8"))
FIXTURES = {fixture["case_id"]: fixture for fixture in DATA["fixtures"]}


def write_temp_json(content: str) -> str:
    handle = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8")
    handle.write(content)
    handle.close()
    return handle.name


class RiskModelTestCase(unittest.TestCase):
    def setUp(self):
        self.assertTrue(ai_module.initialize_risk_model())

    def tearDown(self):
        ai_module.initialize_risk_model()


class TestR01Initialize(RiskModelTestCase):
    def test_R01_initialize_variants(self):
        self.assertTrue(ai_module.initialize_risk_model())
        coefficients_only = write_temp_json(json.dumps(DATA["adult_model"]))
        self.assertTrue(ai_module.initialize_risk_model(coefficients_only))
        self.assertFalse(ai_module.initialize_risk_model("C:/no/such/path.json"))
        missing_health = copy.deepcopy(DATA["adult_model"])
        del missing_health["features"]["self_rated_health"]["5"]
        self.assertFalse(ai_module.initialize_risk_model(write_temp_json(json.dumps(missing_health))))
        not_a_number = copy.deepcopy(DATA["adult_model"])
        not_a_number["intercept"] = float("nan")
        self.assertFalse(ai_module.initialize_risk_model(write_temp_json(json.dumps(not_a_number))))


class TestR02Fixtures(RiskModelTestCase):
    def test_R02_all_fixtures(self):
        checked_dates = 0
        for fixture in DATA["fixtures"]:
            result = ai_module.predict_week_risk(fixture["risk_input"], fixture["days"])
            expected = fixture["expected_scores"]
            self.assertEqual(set(result), set(expected), fixture["case_id"])
            for date_key, expected_value in expected.items():
                value = result[date_key]
                self.assertEqual(set(value), {"baseline_risk", "projected_risk", "factors"})
                self.assertEqual(
                    (value["baseline_risk"], value["projected_risk"]),
                    (expected_value[0], expected_value[1]) if isinstance(expected_value, (list, tuple))
                    else (expected_value["baseline_risk"], expected_value["projected_risk"]),
                    f"{fixture['case_id']} {date_key}",
                )
                factors = value["factors"]
                if factors is not None:
                    self.assertTrue(factors)
                    self.assertTrue(all(isinstance(item, str) for item in factors))
                checked_dates += 1
        self.assertEqual(checked_dates, 84)


class TestR03NamedCases(RiskModelTestCase):
    def predict(self, case_id):
        fixture = FIXTURES[case_id]
        return ai_module.predict_week_risk(fixture["risk_input"], fixture["days"]), fixture

    def test_R03_named_cases(self):
        for case_id, sequence in (
            ("adult_income_unknown_pending", 37),
            ("adult_income_unknown_approved", 2),
            ("adult_income_unknown_cancelled_gap", 37),
        ):
            result, _ = self.predict(case_id)
            self.assertEqual(result["2026-12-22"]["baseline_risk"], 6, case_id)
            self.assertEqual(result["2026-12-22"]["projected_risk"], sequence, case_id)
            for date_key, value in result.items():
                if date_key != "2026-12-22":
                    self.assertEqual(value["projected_risk"], 2, f"{case_id} {date_key}")
        result, _ = self.predict("adult_partial_schedule")
        self.assertIsNone(result["2026-12-23"]["projected_risk"])
        self.assertEqual(result["2026-12-23"]["baseline_risk"], 6)
        result, _ = self.predict("adult_health_unknown")
        for value in result.values():
            self.assertIsNone(value["baseline_risk"])
            self.assertIsNone(value["projected_risk"])
            self.assertEqual(value["factors"][0], "주관적 건강 상태 확인 필요")
        for case_id in ("child_verified_zero_voucher", "child_unknown_voucher"):
            result, fixture = self.predict(case_id)
            first_date = fixture["days"][0]["date"]
            self.assertEqual((result[first_date]["baseline_risk"], result[first_date]["projected_risk"]), (30, 46))
        result, fixture = self.predict("child_zero_is_score")
        first_date = fixture["days"][0]["date"]
        self.assertEqual((result[first_date]["baseline_risk"], result[first_date]["projected_risk"]), (0, 0))


class TestR04Inputs(RiskModelTestCase):
    def test_R04_input_handling(self):
        fixture = copy.deepcopy(FIXTURES["adult_income_unknown_pending"])
        before_input = copy.deepcopy(fixture["risk_input"])
        before_days = copy.deepcopy(fixture["days"])
        ai_module.predict_week_risk(fixture["risk_input"], fixture["days"])
        self.assertEqual(fixture["risk_input"], before_input)
        self.assertEqual(fixture["days"], before_days)
        other_type = dict(fixture["risk_input"], risk_model_type="OTHER")
        self.assertIsNone(ai_module.predict_week_risk(other_type, fixture["days"]))
        bad_dates = [{"date": "2026-12-2", "slots": []}, {"date": None, "slots": []}]
        self.assertIsNone(ai_module.predict_week_risk(fixture["risk_input"], bad_dates))
        mixed = [dict(fixture["days"][0], date="2026-12-2"), fixture["days"][1]]
        result = ai_module.predict_week_risk(fixture["risk_input"], mixed)
        self.assertEqual(list(result), [fixture["days"][1]["date"]])
        for bad_value in (True, "3"):
            changed = dict(fixture["risk_input"], age_band=bad_value)
            result = ai_module.predict_week_risk(changed, fixture["days"])
            self.assertIsNone(result[fixture["days"][0]["date"]]["baseline_risk"])
        object_dates = [dict(fixture["days"][0], date=date(2026, 12, 22))]
        result = ai_module.predict_week_risk(fixture["risk_input"], object_dates)
        self.assertIn("2026-12-22", result)


class TestR05Display(RiskModelTestCase):
    def display(self, fixture):
        return asyncio.run(ai_module.predict_week_for_display(fixture["risk_input"], fixture["days"]))

    def test_R05_display_adapter(self):
        fixture = FIXTURES["adult_income_unknown_pending"]
        direct = ai_module.predict_week_risk(fixture["risk_input"], fixture["days"])
        self.assertEqual(self.display(fixture), direct)
        first_date = fixture["days"][0]["date"]
        partial = {first_date: direct[first_date]}
        with mock.patch("app.ai.predict_week_risk", lambda risk_input, days: partial):
            result = self.display(fixture)
        self.assertEqual(result[first_date], direct[first_date])
        for date_key, value in result.items():
            if date_key != first_date:
                self.assertEqual(value, {"baseline_risk": None, "projected_risk": None, "factors": None})
        empty_value = {"baseline_risk": None, "projected_risk": None, "factors": None}

        def raises(risk_input, days):
            raise RuntimeError("boom")

        def slow(risk_input, days):
            time.sleep(0.6)
            return direct

        for replacement in (lambda risk_input, days: None, raises):
            with mock.patch("app.ai.predict_week_risk", replacement):
                result = self.display(fixture)
            self.assertTrue(all(value == empty_value for value in result.values()))
        async def timed_display():
            started = time.monotonic()
            value = await ai_module.predict_week_for_display(fixture["risk_input"], fixture["days"])
            return value, time.monotonic() - started

        with mock.patch("app.ai.predict_week_risk", slow):
            result, elapsed = asyncio.run(timed_display())
        self.assertLess(elapsed, 0.45)
        self.assertTrue(all(value == empty_value for value in result.values()))


class TestR06Logging(RiskModelTestCase):
    def test_R06_warning_log(self):
        fixture = FIXTURES["adult_income_unknown_pending"]

        def raises(risk_input, days):
            raise RuntimeError("boom")

        with mock.patch("app.ai.predict_week_risk", raises):
            with self.assertLogs("app.ai", "WARNING") as captured:
                asyncio.run(ai_module.predict_week_for_display(fixture["risk_input"], fixture["days"]))
        self.assertEqual(len(captured.output), 1)
        line = captured.output[0]
        self.assertIn("error_type=", line)
        self.assertIn("elapsed_ms=", line)
        self.assertNotIn("household_id", line)
        self.assertNotIn("age_band", line)


class TestR07NoModel(RiskModelTestCase):
    def test_R07_missing_model(self):
        self.assertFalse(ai_module.initialize_risk_model("C:/no/such/path.json"))
        adult = FIXTURES["adult_income_unknown_pending"]
        result = ai_module.predict_week_risk(adult["risk_input"], adult["days"])
        first = result[adult["days"][0]["date"]]
        self.assertIsNone(first["baseline_risk"])
        self.assertEqual(first["factors"][0], "성인 위험도 계산 준비 중")
        child = FIXTURES["child_verified_zero_voucher"]
        result = ai_module.predict_week_risk(child["risk_input"], child["days"])
        first = result[child["days"][0]["date"]]
        self.assertEqual((first["baseline_risk"], first["projected_risk"]), (30, 46))


if __name__ == "__main__":
    unittest.main()
