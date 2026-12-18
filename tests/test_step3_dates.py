from datetime import date

from app.core import dates
from tests.helpers import *  # noqa: F401,F403


def test_T04_policy_lists(client):
    token_a = login(client, USER_A)
    token_b = login(client, USER_B)
    token_c = login(client, USER_C)
    policies_a = client.get("/api/app/policies", headers=H(token_a)).json()
    assert [item["service_type"] for item in policies_a] == ["LUNCHBOX", "FREE_MEAL"]
    policies_b = client.get("/api/app/policies", headers=H(token_b)).json()
    assert "LUNCHBOX" not in [item["service_type"] for item in policies_b]
    policies_c = client.get("/api/app/policies", headers=H(token_c)).json()
    card = [item for item in policies_c if item["service_type"] == "MEAL_CARD"][0]
    assert card["eligibility"] == "UNKNOWN"
    assert [item["code"] for item in card["unknown_requirements"]] == ["MEAL_CARD_RISK"]
    assert card["unknown_requirements"][0]["how_to_confirm"]
    admin_view = client.get(f"/api/admin/households/{HH_B}/policies", headers=H(login(client, ADMIN))).json()
    assert {item["eligibility"] for item in admin_view} == {"ELIGIBLE", "INELIGIBLE"}
    assert [item["policy_id"] for item in admin_view] == sorted(item["policy_id"] for item in admin_view)


def test_T09_out_of_range(client):
    token = login(client, USER_D)
    once = client.post(
        "/api/app/support-requests", headers=H(token, new_key()), json=body_once("FREE_MEAL", INST_FM_SINDANG, "2026-12-28")
    )
    assert once.status_code == 422
    assert once.json()["detail"]["code"] == "OUT_OF_RANGE"
    recurring = client.post(
        "/api/app/support-requests",
        headers=H(token, new_key()),
        json=body_recurring("FREE_MEAL", INST_FM_SINDANG, "2026-12-22", "2027-01-04", [1, 2]),
    )
    assert recurring.status_code == 422
    assert recurring.json()["detail"]["code"] == "OUT_OF_RANGE"


def test_input_validation_order(client):
    token = login(client, USER_D)
    past = client.post(
        "/api/app/support-requests", headers=H(token, new_key()), json=body_once("FREE_MEAL", INST_FM_SINDANG, "2026-12-20")
    )
    assert past.json()["detail"]["code"] == "PAST_DATE"
    bad_repeat = {**body_once("FREE_MEAL", INST_FM_SINDANG, "2026-12-22"), "repeat_days": [1]}
    assert client.post("/api/app/support-requests", headers=H(token, new_key()), json=bad_repeat).json()["detail"][
        "code"
    ] == "INVALID_REPEAT_DAYS"
    empty_days = body_recurring("FREE_MEAL", INST_FM_SINDANG, "2026-12-22", "2026-12-23", [])
    assert client.post("/api/app/support-requests", headers=H(token, new_key()), json=empty_days).json()["detail"][
        "code"
    ] == "INVALID_REPEAT_DAYS"
    no_match = body_recurring("FREE_MEAL", INST_FM_SINDANG, "2026-12-22", "2026-12-23", [7])
    assert client.post("/api/app/support-requests", headers=H(token, new_key()), json=no_match).json()["detail"][
        "code"
    ] == "NO_MATCHING_DATES"
    no_key = client.post(
        "/api/app/support-requests", headers=H(token), json=body_once("FREE_MEAL", INST_FM_SINDANG, "2026-12-22")
    )
    assert no_key.status_code == 422
    assert no_key.json()["detail"]["code"] == "IDEMPOTENCY_KEY_REQUIRED"


def test_T11_delivery_date_and_deadline(client):
    token = login(client, USER_A)
    response = client.post(
        "/api/app/support-requests", headers=H(token, new_key()), json=body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-26")
    )
    assert response.status_code == 200, response.text
    schedule = response.json()["schedules"][0]
    assert schedule["delivery_date"] == "2026-12-24"
    assert schedule["cancel_deadline"] == "2026-12-23T18:00:00+09:00"
    assert schedule["deadline_info"] == "DEFAULT"


def test_delivery_date_function():
    dates_with_holiday = {
        date(2026, 12, 22): date(2026, 12, 22),
        date(2026, 12, 25): date(2026, 12, 24),
        date(2026, 12, 26): date(2026, 12, 24),
        date(2026, 12, 27): date(2026, 12, 24),
    }
    for meal_day, expected in dates_with_holiday.items():
        assert dates.delivery_date(meal_day) == expected


def test_T44_lunchbox_deadline_uses_delivery_date(client):
    token = login(client, USER_A)
    set_clock("2026-12-23T17:59:00+09:00")
    first = client.post(
        "/api/app/support-requests", headers=H(token, new_key()), json=body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-26")
    )
    assert first.status_code == 200
    assert first.json()["schedules"][0]["status"] == "PENDING"
    set_clock("2026-12-23T18:01:00+09:00")
    late = client.post(
        "/api/app/support-requests", headers=H(token, new_key()), json=body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-27")
    )
    assert late.status_code == 409
    assert {(item["date"], item["reason"]) for item in late.json()["detail"]["failed_dates"]} >= {
        ("2026-12-27", "APPLY_DEADLINE_PASSED")
    }
    set_clock("2026-12-24T19:00:00+09:00")
    evening = client.post(
        "/api/app/support-requests", headers=H(token, new_key()), json=body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-27")
    )
    assert evening.status_code == 409
    assert ("2026-12-27", "APPLY_DEADLINE_PASSED") in {
        (item["date"], item["reason"]) for item in evening.json()["detail"]["failed_dates"]
    }


def test_T45_seoul_rule_info_is_default(client):
    token = login(client, USER_A)
    q("UPDATE institutions SET operating_days = ARRAY[1,2,3,4,5,6]::SMALLINT[] WHERE institution_id = 2")
    items = client.get("/api/app/institutions?service_type=FREE_MEAL", headers=H(token)).json()
    sindang = [item for item in items if item["institution_id"] == INST_FM_SINDANG][0]
    assert sindang["info"]["operating_days"] == "DEFAULT"
    assert sindang["info"]["capacity"] == "UNKNOWN"
    assert sindang["info"]["urgent_cutoff"] == "UNKNOWN"
    assert dates.is_operating_day({"operating_days": [1, 2, 3, 4, 5, 6]}, date(2026, 12, 26)) is True


def test_institutions_sorted_by_distance_and_admin_links(client):
    token = login(client, USER_A)
    near_jungnim = client.get("/api/app/institutions?lat=37.5594&lng=126.9662", headers=H(token)).json()
    assert near_jungnim[0]["institution_id"] in (INST_LB_JUNGNIM, INST_FM_JUNGNIM)
    by_name = client.get("/api/app/institutions", headers=H(token)).json()
    assert [item["name"] for item in by_name] == sorted(item["name"] for item in by_name)
    admin_items = client.get("/api/admin/institutions", headers=H(login(client, ADMIN))).json()
    assert admin_items[0]["links"] == {"display_issued": False, "manage_issued": False}
