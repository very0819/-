import asyncio
import time

import app.ai as ai_module
from app.core import risk
from tests.helpers import *  # noqa: F401,F403


def control_rows(client):
    return client.get("/api/admin/households", headers=H(login(client, ADMIN))).json()


def day_of(schedule_json, iso_date):
    return [day for day in schedule_json["days"] if day["date"] == iso_date][0]


def test_control_list_risk_seed_values_and_order(client):
    rows = control_rows(client)
    assert [row["household_id"] for row in rows] == [4, 3, 1, 2]
    by_id = {row["household_id"]: row for row in rows}
    assert [(by_id[i]["baseline_risk"], by_id[i]["today_risk"], by_id[i]["risk_band"]) for i in (1, 2, 3, 4)] == [
        (22, 42, "MEDIUM"), (16, 40, "MEDIUM"), (30, 86, "HIGH"), (67, 90, "HIGH")
    ]
    for row in rows:
        assert not OLD_RISK & set(row)
        assert len(row["today_slots"]) == 3
        assert len(row["week_days"]) == 7
    assert by_id[1]["next_support_date"] == "2026-12-21"
    assert by_id[4]["next_support_date"] is None
    assert by_id[4]["uncovered_meals_7d"] == 14
    assert by_id[1]["has_contact_person"] is True
    assert by_id[4]["has_contact_person"] is False


def test_schedule_risk_columns_and_window(client):
    token = login(client, USER_A)
    response = client.get("/api/app/schedule?start_date=2026-12-21&end_date=2026-12-30", headers=H(token))
    assert response.status_code == 200
    body = response.json()
    assert body["denominator"] == 30
    first = day_of(body, "2026-12-21")
    assert (first["baseline_risk"], first["projected_risk"], first["risk_band"]) == (22, 42, "MEDIUM")
    assert first["factors"] == ["연령대·가구원 수·주관적 건강 상태 반영", "저녁 식사 미확보"]
    assert day_of(body, "2026-12-22")["projected_risk"] == 77
    assert day_of(body, "2026-12-22")["risk_band"] == "HIGH"
    outside = day_of(body, "2026-12-28")
    assert (outside["baseline_risk"], outside["projected_risk"], outside["factors"], outside["risk_band"]) == (
        None, None, None, "UNKNOWN"
    )
    for day in body["days"]:
        assert RISK_DAY_KEYS <= set(day)


def test_schedule_default_range_and_invalid_range(client):
    token = login(client, USER_A)
    default = client.get("/api/app/schedule", headers=H(token)).json()
    assert (default["start_date"], default["end_date"], default["denominator"]) == ("2026-12-21", "2026-12-27", 21)
    start_only = client.get("/api/app/schedule?start_date=2026-12-22", headers=H(token)).json()
    assert start_only["end_date"] == "2026-12-28"
    too_long = client.get("/api/app/schedule?start_date=2026-12-21&end_date=2027-01-04", headers=H(token))
    assert (too_long.status_code, too_long.json()["detail"]["code"]) == (422, "INVALID_RANGE")
    reversed_range = client.get("/api/app/schedule?start_date=2026-12-23&end_date=2026-12-22", headers=H(token))
    assert reversed_range.json()["detail"]["code"] == "INVALID_RANGE"
    past = client.get("/api/app/schedule?start_date=2026-12-19&end_date=2026-12-20", headers=H(token))
    assert past.status_code == 200
    assert past.json()["days"][0]["risk_band"] == "UNKNOWN"


def test_confirmed_lunchbox_lowers_that_day(client):
    admin_token = login(client, ADMIN)
    created = client.post(
        "/api/admin/support-requests",
        headers=H(admin_token, new_key()),
        json={**body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-22"), "household_id": HH_A},
    )
    assert created.status_code == 200
    schedule = client.get(f"/api/admin/households/{HH_A}/schedule", headers=H(admin_token)).json()
    day = day_of(schedule, "2026-12-22")
    assert (day["projected_risk"], day["risk_band"]) == (42, "MEDIUM")
    assert day_of(schedule, "2026-12-23")["projected_risk"] == 77
    lunch = [slot for slot in day["slots"] if slot["meal_slot"] == "LUNCH"][0]
    assert lunch["slot_state"] == "COVERED_SERVICE"
    assert lunch["service_type"] == "LUNCHBOX"
    assert lunch["can_cancel"] is True
    gap = [slot for slot in day["slots"] if slot["meal_slot"] == "DINNER"][0]
    assert gap["schedule_id"] is None
    assert client.get("/api/admin/households/999/schedule", headers=H(admin_token)).status_code == 404


def test_T34_meal_needs_default_and_change(client):
    token = login(client, USER_A)
    admin_token = login(client, ADMIN)
    schedule = client.get("/api/app/schedule", headers=H(token)).json()
    assert [day["slots"][0]["slot_state"] for day in schedule["days"]] == ["COVERED_SELF"] * 7
    assert schedule["denominator"] == 21
    needs = client.get(f"/api/admin/households/{HH_A}/meal-needs", headers=H(admin_token)).json()
    assert needs["is_default"] is True
    assert needs["grid"]["1"] == {"BREAKFAST": "SELF", "LUNCH": "NEED", "DINNER": "NEED"}
    grid = needs["grid"]
    for weekday in ("1", "2", "3", "4", "5"):
        grid[weekday]["LUNCH"] = "SELF"
    saved = client.put(f"/api/admin/households/{HH_A}/meal-needs", headers=H(admin_token), json={"grid": grid})
    assert saved.status_code == 200
    assert saved.json()["is_default"] is False
    audit = q("SELECT summary FROM audit_logs WHERE action_type = 'MEAL_NEED_CHANGED'")
    assert audit[0]["summary"] == "1:LUNCH:SELF,2:LUNCH:SELF,3:LUNCH:SELF,4:LUNCH:SELF,5:LUNCH:SELF"
    after = client.get("/api/app/schedule", headers=H(token)).json()
    tuesday = day_of(after, "2026-12-22")
    assert [slot["slot_state"] for slot in tuesday["slots"] if slot["meal_slot"] == "LUNCH"] == ["COVERED_SELF"]
    monday_lunch = [slot for slot in day_of(after, "2026-12-21")["slots"] if slot["meal_slot"] == "LUNCH"][0]
    assert monday_lunch["slot_state"] == "COVERED_SERVICE"
    incomplete = {key: value for key, value in grid.items() if key != "7"}
    bad = client.put(f"/api/admin/households/{HH_A}/meal-needs", headers=H(admin_token), json={"grid": incomplete})
    assert (bad.status_code, bad.json()["detail"]["code"]) == (422, "VALIDATION_ERROR")


def test_T35_good_check_does_not_fill_gap(client):
    token = login(client, USER_D)
    client.post("/api/app/meal-check", headers=H(token), json={"household_id": HH_D, "check_status": "GOOD"})
    schedule = client.get("/api/app/schedule", headers=H(token)).json()
    lunch = [slot for slot in schedule["days"][0]["slots"] if slot["meal_slot"] == "LUNCH"][0]
    assert lunch["slot_state"] == "GAP"


def test_pending_beats_planned_and_expired_pending_is_gap(client):
    token_a = login(client, USER_A)
    created = client.post(
        "/api/app/support-requests", headers=H(token_a, new_key()), json=body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-22")
    )
    assert created.status_code == 200
    first = client.get("/api/app/schedule", headers=H(token_a)).json()
    lunch = [slot for slot in day_of(first, "2026-12-22")["slots"] if slot["meal_slot"] == "LUNCH"][0]
    assert lunch["slot_state"] == "PENDING"
    assert day_of(first, "2026-12-22")["pending"] == 1
    set_clock("2026-12-23T10:00:00+09:00")
    later = client.get("/api/app/schedule?start_date=2026-12-22&end_date=2026-12-22", headers=H(token_a)).json()
    expired = [slot for slot in later["days"][0]["slots"] if slot["meal_slot"] == "LUNCH"][0]
    assert expired["slot_state"] == "GAP"


def test_T26_meal_check_list_flow(client):
    token_b = login(client, USER_B)
    admin_token = login(client, ADMIN)
    set_clock("2026-12-21T13:20:00+09:00")
    assert client.get("/api/admin/meal-checks", headers=H(admin_token)).json() == []
    set_clock("2026-12-21T13:40:00+09:00")
    listed = client.get("/api/admin/meal-checks", headers=H(admin_token)).json()
    assert [(item["household_id"], item["reason"]) for item in listed] == [(HH_B, "ATTENDANCE_MISSING")]
    assert listed[0]["schedule_id"] == 2
    assert listed[0]["meal_end"] == "13:00:00"
    row = [row for row in control_rows(client) if row["household_id"] == HH_B][0]
    assert row["meal_check_needed"] is True
    assert client.get("/api/app/schedule", headers=H(token_b)).json()["days"][0]["slots"][1]["display_status"] == (
        "ATTENDANCE_UNCONFIRMED"
    )
    no_contact = client.post("/api/admin/meal-checks/2/result", headers=H(admin_token), json={"outcome": "NO_CONTACT"})
    assert no_contact.status_code == 200
    assert (no_contact.json()["status"], no_contact.json()["check_attempts"], no_contact.json()["in_list"]) == (
        "CONFIRMED", 1, True
    )
    assert len(client.get("/api/admin/meal-checks", headers=H(admin_token)).json()) == 1
    not_eaten = client.post("/api/admin/meal-checks/2/result", headers=H(admin_token), json={"outcome": "NOT_EATEN"})
    assert (not_eaten.json()["status"], not_eaten.json()["check_outcome"], not_eaten.json()["in_list"]) == (
        "NO_SHOW", "NOT_EATEN", False
    )
    assert client.get("/api/admin/meal-checks", headers=H(admin_token)).json() == []
    assert [row for row in control_rows(client) if row["household_id"] == HH_B][0]["today_not_eaten"] is True
    same = client.post("/api/admin/meal-checks/2/result", headers=H(admin_token), json={"outcome": "NOT_EATEN"})
    assert same.status_code == 200
    other = client.post("/api/admin/meal-checks/2/result", headers=H(admin_token), json={"outcome": "ATE"})
    assert (other.status_code, other.json()["detail"]["code"]) == (409, "INVALID_STATE_TRANSITION")
    assert client.post("/api/admin/meal-checks/1/result", headers=H(admin_token), json={"outcome": "ATE"}).status_code == 409
    assert q("SELECT 1 FROM audit_logs WHERE action_type = 'MEAL_CHECK_ATTEMPT' AND summary = 'NO_CONTACT:1'")
    assert q("SELECT 1 FROM audit_logs WHERE action_type = 'MEAL_CHECK_RESOLVED' AND summary = 'NOT_EATEN'")


def test_T26_good_check_removes_from_list(client):
    token_b = login(client, USER_B)
    admin_token = login(client, ADMIN)
    client.post("/api/app/meal-check", headers=H(token_b), json={"household_id": HH_B, "check_status": "GOOD"})
    set_clock("2026-12-21T13:40:00+09:00")
    assert client.get("/api/admin/meal-checks", headers=H(admin_token)).json() == []


def test_meal_check_sorting(client):
    admin_token = login(client, ADMIN)
    q(
        """INSERT INTO support_requests (household_id, requested_by, requester_role, service_type, request_type,
               institution_id, start_date, end_date, meal_slot, client_request_id, request_hash)
           VALUES (4, 5, 'BENEFICIARY', 'FREE_MEAL', 'ONCE', 2, '2026-12-21', '2026-12-21', 'LUNCH',
                   gen_random_uuid(), 'x')"""
    )
    q(
        """INSERT INTO support_schedules (support_request_id, household_id, service_type, institution_id,
               service_date, meal_slot, status)
           SELECT support_request_id, 4, 'FREE_MEAL', 2, '2026-12-21', 'LUNCH', 'CONFIRMED'
           FROM support_requests WHERE household_id = 4"""
    )
    set_clock("2026-12-21T13:40:00+09:00")
    listed = client.get("/api/admin/meal-checks", headers=H(admin_token)).json()
    assert [item["household_id"] for item in listed] == [HH_D, HH_B]


def test_T36_old_risk_columns_untouched(client):
    snapshot_sql = "SELECT household_id, risk_score, risk_level, predicted_d_day FROM households ORDER BY household_id"
    before = q(snapshot_sql)
    token_d = login(client, USER_D)
    admin_token = login(client, ADMIN)
    log_id = client.post(
        "/api/app/meal-check", headers=H(token_d, new_key()), json={"household_id": HH_D, "check_status": "SOS"}
    ).json()["log_id"]
    client.post(
        "/api/admin/supports/urgent",
        headers=H(admin_token, new_key()),
        json={"household_id": HH_D, "institution_id": 1, "reviewed_sos_log_id": log_id,
              "eligibility_exception": True, "reason_code": "SOS_RESPONSE"},
    )
    client.post(
        "/api/app/support-requests", headers=H(login(client, USER_A), new_key()),
        json=body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-22"),
    )
    assert q(snapshot_sql) == before


def test_T42_repeated_no_show(client):
    for offset in (1, 3):
        q(
            """INSERT INTO support_schedules (household_id, service_type, institution_id, service_date, meal_slot, status)
               VALUES (3, 'FREE_MEAL', 2, DATE '2026-12-21' - :offset, 'LUNCH', 'NO_SHOW')""",
            offset=offset,
        )
    row = [row for row in control_rows(client) if row["household_id"] == HH_C][0]
    assert row["repeated_no_show"] is True
    assert [row for row in control_rows(client) if row["household_id"] == HH_D][0]["repeated_no_show"] is False
    q("UPDATE support_schedules SET service_date = DATE '2026-12-01' WHERE status = 'NO_SHOW' AND service_date < '2026-12-20'")
    assert [row for row in control_rows(client) if row["household_id"] == HH_C][0]["repeated_no_show"] is False


def assert_ai_columns_null(home_json):
    assert len(home_json["week"]["days"]) == 7
    for day in home_json["week"]["days"]:
        assert (day["baseline_risk"], day["projected_risk"], day["factors"], day["risk_band"]) == (
            None, None, None, "UNKNOWN"
        )


def test_T50_ai_missing_slow_or_raising(client, monkeypatch):
    token = login(client, USER_A)
    assert client.get(f"/api/app/home/{HH_A}", headers=H(token)).json()["week"]["days"][0]["projected_risk"] == 42
    monkeypatch.setattr(risk, "predict_week_for_display", None)
    missing = client.get(f"/api/app/home/{HH_A}", headers=H(token))
    assert missing.status_code == 200
    assert_ai_columns_null(missing.json())
    monkeypatch.undo()

    async def raising(risk_input, days):
        raise RuntimeError("boom")

    monkeypatch.setattr(risk, "predict_week_for_display", raising)
    failed = client.get(f"/api/app/home/{HH_A}", headers=H(token))
    assert failed.status_code == 200
    assert_ai_columns_null(failed.json())
    monkeypatch.undo()

    def slow(risk_input, days):
        time.sleep(0.4)
        return {}

    monkeypatch.setattr(ai_module, "predict_week_risk", slow)
    started = time.monotonic()
    timed_out = client.get(f"/api/app/schedule", headers=H(token))
    assert timed_out.status_code == 200
    assert time.monotonic() - started < 1.5
    assert all(day["risk_band"] == "UNKNOWN" and day["projected_risk"] is None for day in timed_out.json()["days"])


def test_invalid_ai_values_become_null(client, monkeypatch):
    token = login(client, USER_A)

    async def bad_values(risk_input, days):
        return {days[0]["date"]: {"baseline_risk": 150, "projected_risk": "7", "factors": []}}

    monkeypatch.setattr(risk, "predict_week_for_display", bad_values)
    day = client.get(f"/api/app/home/{HH_A}", headers=H(token)).json()["week"]["days"][0]
    assert (day["baseline_risk"], day["projected_risk"], day["factors"], day["risk_band"]) == (None, None, None, "UNKNOWN")


def test_risk_band_thresholds():
    assert [risk.risk_band("ADULT", value) for value in (0, 34, 35, 69, 70, 100)] == [
        "LOW", "LOW", "MEDIUM", "MEDIUM", "HIGH", "HIGH"
    ]
    assert [risk.risk_band("CHILD", value) for value in (0, 39, 40, 79, 80, 100)] == [
        "LOW", "LOW", "MEDIUM", "MEDIUM", "HIGH", "HIGH"
    ]
    assert risk.risk_band("ADULT", None) == "UNKNOWN"
    assert risk.risk_band(None, 50) == "UNKNOWN"
