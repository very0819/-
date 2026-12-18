import pytest

from tests.conftest import concurrent_post
from tests.helpers import *  # noqa: F401,F403


def post_app(client, token, body, key=None):
    return client.post("/api/app/support-requests", headers=H(token, key or new_key()), json=body)


def failed_set(response):
    return {(item["date"], item["reason"]) for item in response.json()["detail"]["failed_dates"]}


def test_T05_free_meal_once_confirmed(client):
    response = post_app(client, login(client, USER_D), body_once("FREE_MEAL", INST_FM_SINDANG, "2026-12-21"))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["schedules"][0]["status"] == "CONFIRMED"
    assert body["deduplicated"] is False
    assert body["institution"]["name"].startswith("신당종합사회복지관")
    assert {"code": "ELIGIBILITY_UNKNOWN"} in body["warnings"]
    assert q("SELECT 1 FROM audit_logs WHERE action_type = 'SUPPORT_REQUEST_CREATED'")


def test_T06_same_request_after_deadline(client):
    token = login(client, USER_D)
    set_clock("2026-12-21T12:00:00+09:00")
    response = post_app(client, token, body_once("FREE_MEAL", INST_FM_SINDANG, "2026-12-21"))
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "SCHEDULE_CONFLICT"
    assert ("2026-12-21", "APPLY_DEADLINE_PASSED") in failed_set(response)


def test_T07_recurring_holiday_rolls_back(client):
    token = login(client, USER_A)
    body = body_recurring("FREE_MEAL", INST_FM_SINDANG, "2026-12-22", "2027-01-03", [1, 3, 5], "LUNCH")
    response = post_app(client, token, body)
    assert response.status_code == 409
    assert ("2026-12-25", "HOLIDAY") in failed_set(response)
    assert q("SELECT count(*) AS n FROM support_schedules")[0]["n"] == 3


def test_T08_recurring_free_meal_four_rows(client):
    token = login(client, USER_D)
    body = body_recurring("FREE_MEAL", INST_FM_SINDANG, "2026-12-21", "2026-12-30", [1, 3])
    response = post_app(client, token, body)
    assert response.status_code == 200, response.text
    assert [item["service_date"] for item in response.json()["schedules"]] == [
        "2026-12-21", "2026-12-23", "2026-12-28", "2026-12-30"
    ]
    assert {item["status"] for item in response.json()["schedules"]} == {"CONFIRMED"}


def test_T10_lunchbox_pending_then_duplicate(client):
    token = login(client, USER_A)
    first = post_app(client, token, body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-22"))
    assert first.status_code == 200
    assert first.json()["schedules"][0]["status"] == "PENDING"
    second = post_app(client, token, body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-22"))
    assert second.status_code == 409
    assert ("2026-12-22", "SLOT_PENDING_EXISTS") in failed_set(second)


def test_T12_lunchbox_dinner_not_provided(client):
    response = post_app(
        client, login(client, USER_A), body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-22", meal_slot="DINNER")
    )
    assert response.status_code == 409
    assert ("2026-12-22", "MEAL_NOT_PROVIDED") in failed_set(response)


def test_T13_approve_makes_confirmed(client):
    token = login(client, USER_A)
    admin_token = login(client, ADMIN)
    created = post_app(client, token, body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-22")).json()
    approved = client.post(
        "/api/admin/supports/approve", headers=H(admin_token), json={"support_request_id": created["support_request_id"]}
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["already"] is False
    assert approved.json()["schedules"][0]["status"] == "CONFIRMED"
    row = q("SELECT confirmed_by FROM support_schedules WHERE schedule_id = :id", id=created["schedules"][0]["schedule_id"])
    assert row[0]["confirmed_by"] == 1
    schedule = client.get("/api/app/schedule?start_date=2026-12-22&end_date=2026-12-22", headers=H(token)).json()
    lunch = [slot for slot in schedule["days"][0]["slots"] if slot["meal_slot"] == "LUNCH"][0]
    assert lunch["slot_state"] == "COVERED_SERVICE"
    again = client.post(
        "/api/admin/supports/approve", headers=H(admin_token), json={"support_request_id": created["support_request_id"]}
    )
    assert again.status_code == 200
    assert again.json()["already"] is True


def test_T14_approve_conflicts_with_confirmed_slot(client):
    token = login(client, USER_A)
    admin_token = login(client, ADMIN)
    created = post_app(client, token, body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-23")).json()
    free_meal = post_app(client, token, body_once("FREE_MEAL", INST_FM_SINDANG, "2026-12-23"))
    assert free_meal.status_code == 200
    approved = client.post(
        "/api/admin/supports/approve", headers=H(admin_token), json={"support_request_id": created["support_request_id"]}
    )
    assert approved.status_code == 409
    assert approved.json()["detail"]["code"] == "SCHEDULE_CONFLICT"


def test_T15_expired_rows_stay_pending(client):
    token = login(client, USER_A)
    admin_token = login(client, ADMIN)
    created = post_app(client, token, body_recurring("LUNCHBOX", INST_LB_SINDANG, "2026-12-22", "2026-12-24", [2, 3, 4]))
    assert created.status_code == 200, created.text
    request_id = created.json()["support_request_id"]
    set_clock("2026-12-23T10:00:00+09:00")
    approved = client.post("/api/admin/supports/approve", headers=H(admin_token), json={"support_request_id": request_id})
    assert approved.status_code == 200, approved.text
    by_date = {item["service_date"]: item for item in approved.json()["schedules"]}
    assert by_date["2026-12-22"]["status"] == "PENDING"
    assert by_date["2026-12-22"]["display_status"] == "EXPIRED"
    assert by_date["2026-12-23"]["status"] == "CONFIRMED"
    assert by_date["2026-12-24"]["status"] == "CONFIRMED"
    set_clock("2026-12-26T10:00:00+09:00")
    expired = post_app(client, token, body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-27"))
    assert expired.status_code in (200, 409)


def test_approve_all_expired_and_reject_idempotent(client):
    token = login(client, USER_A)
    admin_token = login(client, ADMIN)
    created = post_app(client, token, body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-22")).json()
    request_id = created["support_request_id"]
    set_clock("2026-12-23T10:00:00+09:00")
    expired = client.post("/api/admin/supports/approve", headers=H(admin_token), json={"support_request_id": request_id})
    assert expired.status_code == 409
    assert expired.json()["detail"]["code"] == "REQUEST_EXPIRED"
    rejected = client.post(
        "/api/admin/supports/reject", headers=H(admin_token), json={"support_request_id": request_id, "reason_code": "OTHER"}
    )
    assert rejected.status_code == 200
    assert rejected.json()["schedules"][0]["status"] == "REJECTED"


def test_T16_reject_twice(client):
    token = login(client, USER_A)
    admin_token = login(client, ADMIN)
    request_id = post_app(client, token, body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-22")).json()["support_request_id"]
    payload = {"support_request_id": request_id, "reason_code": "INELIGIBLE"}
    first = client.post("/api/admin/supports/reject", headers=H(admin_token), json=payload)
    second = client.post("/api/admin/supports/reject", headers=H(admin_token), json=payload)
    assert (first.status_code, first.json()["already"]) == (200, False)
    assert (second.status_code, second.json()["already"]) == (200, True)
    assert q("SELECT 1 FROM audit_logs WHERE action_type = 'SUPPORT_REJECTED' AND summary = 'INELIGIBLE'")


@pytest.mark.anyio
async def test_T17_idempotency_concurrent(client):
    token = login(client, USER_D)
    key = new_key()
    body = body_once("FREE_MEAL", INST_FM_SINDANG, "2026-12-21")
    responses = await concurrent_post("/api/app/support-requests", body, [H(token, key)] * 5)
    assert [response.status_code for response in responses] == [200] * 5
    assert sum(1 for response in responses if response.json()["deduplicated"] is False) == 1
    assert q("SELECT count(*) AS n FROM support_requests WHERE household_id = 4")[0]["n"] == 1
    different = post_app(client, token, body_once("FREE_MEAL", INST_FM_SINDANG, "2026-12-22"), key)
    assert different.status_code == 409
    assert different.json()["detail"]["code"] == "IDEMPOTENCY_KEY_REUSED"


def test_T18_cancel_after_deadline(client):
    token = login(client, USER_A)
    admin_token = login(client, ADMIN)
    created = post_app(client, token, body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-22")).json()
    client.post(
        "/api/admin/supports/approve", headers=H(admin_token), json={"support_request_id": created["support_request_id"]}
    )
    schedule_id = created["schedules"][0]["schedule_id"]
    set_clock("2026-12-21T18:01:00+09:00")
    user_cancel = client.post(f"/api/app/schedules/{schedule_id}/cancel", headers=H(token))
    assert user_cancel.status_code == 409
    assert user_cancel.json()["detail"]["code"] == "CANCEL_DEADLINE_PASSED"
    admin_cancel = client.post(
        f"/api/admin/schedules/{schedule_id}/cancel", headers=H(admin_token), json={"reason_code": "OTHER"}
    )
    assert admin_cancel.status_code == 200
    assert admin_cancel.json()["status"] == "CANCELLED"
    again = client.post(f"/api/admin/schedules/{schedule_id}/cancel", headers=H(admin_token), json={})
    assert again.json()["already"] is True


def test_cancel_by_other_household_forbidden_and_card_no_deadline(client):
    token_c = login(client, USER_C)
    token_a = login(client, USER_A)
    plan = post_app(client, token_c, body_once("MEAL_CARD", None, "2026-12-22", meal_slot="DINNER"))
    assert plan.status_code == 200
    assert {"code": "LOW_BALANCE"} in plan.json()["warnings"]
    schedule_id = plan.json()["schedules"][0]["schedule_id"]
    assert client.post(f"/api/app/schedules/{schedule_id}/cancel", headers=H(token_a)).status_code == 403
    set_clock("2026-12-22T20:00:00+09:00")
    cancelled = client.post(f"/api/app/schedules/{schedule_id}/cancel", headers=H(token_c))
    assert cancelled.status_code == 200
    assert q("SELECT cancel_reason_code FROM support_schedules WHERE schedule_id = :id", id=schedule_id)[0][
        "cancel_reason_code"
    ] == "USER_REQUEST"


@pytest.mark.anyio
async def test_T24_capacity_concurrent(client):
    q("UPDATE institutions SET capacity_per_slot = 1 WHERE institution_id = 2")
    token_d = login(client, USER_D)
    token_c = login(client, USER_C)
    q("UPDATE households SET age = 70 WHERE household_id = 3")
    body = body_once("FREE_MEAL", INST_FM_SINDANG, "2026-12-22")
    responses = await concurrent_post(
        "/api/app/support-requests", body, [H(token_d, new_key()), H(token_c, new_key())]
    )
    assert sorted(response.status_code for response in responses) == [200, 409]
    failed = [response for response in responses if response.status_code == 409][0]
    assert ("2026-12-22", "CAPACITY_FULL") in failed_set(failed)


def test_T24_capacity_null_is_unlimited(client):
    response = post_app(client, login(client, USER_D), body_once("FREE_MEAL", INST_FM_SINDANG, "2026-12-22"))
    assert response.status_code == 200


def test_T38_after_hours(client):
    set_clock("2026-12-21T19:00:00+09:00")
    lunchbox = post_app(client, login(client, USER_A), body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-23"))
    assert lunchbox.status_code == 200
    assert lunchbox.json()["schedules"][0]["status"] == "PENDING"
    assert {"code": "AFTER_HOURS_QUEUED"} in lunchbox.json()["warnings"]
    free_meal = post_app(client, login(client, USER_D), body_once("FREE_MEAL", INST_FM_SINDANG, "2026-12-23"))
    assert free_meal.json()["schedules"][0]["status"] == "CONFIRMED"


def test_admin_create_lunchbox_confirmed_and_pending_list(client):
    admin_token = login(client, ADMIN)
    body = {**body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-23"), "household_id": HH_A}
    admin_created = client.post("/api/admin/support-requests", headers=H(admin_token, new_key()), json=body)
    assert admin_created.status_code == 200, admin_created.text
    assert admin_created.json()["schedules"][0]["status"] == "CONFIRMED"
    post_app(client, login(client, USER_A), body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-22"))
    pending = client.get("/api/admin/support-requests?status=PENDING", headers=H(admin_token)).json()
    assert len(pending) == 1
    assert pending[0]["first_due_date"] == "2026-12-22"
    assert pending[0]["eligibility"] == "ELIGIBLE"
    missing = client.post(
        "/api/admin/support-requests", headers=H(admin_token, new_key()), json={**body, "household_id": 999}
    )
    assert missing.status_code == 404


def test_ineligible_and_institution_validation(client):
    token_b = login(client, USER_B)
    ineligible = post_app(client, token_b, body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-22"))
    assert ineligible.status_code == 409
    assert ineligible.json()["detail"]["code"] == "INELIGIBLE"
    wrong_type = post_app(client, token_b, body_once("FREE_MEAL", INST_LB_SINDANG, "2026-12-22"))
    assert wrong_type.status_code == 404
    no_institution = post_app(client, token_b, body_once("FREE_MEAL", None, "2026-12-22"))
    assert no_institution.status_code == 422


def test_card_plan_duplicate(client):
    token_c = login(client, USER_C)
    plan = post_app(client, token_c, body_once("MEAL_CARD", None, "2026-12-23"))
    assert plan.status_code == 200
    assert plan.json()["schedules"][0]["status"] == "PLANNED"
    assert plan.json()["schedules"][0]["delivery_date"] is None
    assert plan.json()["schedules"][0]["cancel_deadline"] is None
    duplicate = post_app(client, token_c, body_once("MEAL_CARD", None, "2026-12-23"))
    assert ("2026-12-23", "PLAN_ALREADY_EXISTS") in failed_set(duplicate)


def test_N29_history(client):
    token = login(client, USER_A)
    post_app(client, token, body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-22"))
    history = client.get("/api/app/schedules", headers=H(token)).json()
    assert history["start_date"] == "2026-12-21"
    assert history["end_date"] == "2027-01-03"
    assert [item["service_date"] for item in history["items"]] == ["2026-12-21", "2026-12-22"]
    assert history["items"][0]["requester_role"] == "ADMIN"
    only_end = client.get("/api/app/schedules?end_date=2026-12-22", headers=H(token)).json()
    assert only_end["start_date"] == "2026-12-21"
    too_long = client.get("/api/app/schedules?start_date=2026-12-21&end_date=2027-01-10", headers=H(token))
    assert too_long.status_code == 422
    assert too_long.json()["detail"]["code"] == "INVALID_RANGE"
