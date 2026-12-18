from datetime import date

from tests.helpers import *  # noqa: F401,F403

TODAY = date(2026, 12, 21)


def attend(client, token, institution_id=INST_FM_SINDANG, code=None, day=TODAY):
    return client.post(
        "/api/app/attendance",
        headers=H(token),
        json={"institution_id": institution_id, "code": code or attendance_code(institution_id, day)},
    )


def test_T19_card_plan_superseded_by_walkin(client):
    token = login(client, USER_C)
    plan = client.post(
        "/api/app/support-requests",
        headers=H(token, new_key()),
        json=body_once("MEAL_CARD", None, "2026-12-22"),
    )
    assert plan.status_code == 200
    assert {"code": "LOW_BALANCE"} in plan.json()["warnings"]
    plan_id = plan.json()["schedules"][0]["schedule_id"]
    set_clock("2026-12-22T11:40:00+09:00")
    response = attend(client, token, day=date(2026, 12, 22))
    assert response.status_code == 200, response.text
    assert response.json()["is_walkin"] is True
    assert q("SELECT status FROM support_schedules WHERE schedule_id = :id", id=plan_id)[0]["status"] == "SUPERSEDED"


def test_T20_reserved_attendance_and_repeat(client):
    token = login(client, USER_B)
    set_clock("2026-12-21T11:40:00+09:00")
    first = attend(client, token)
    assert first.status_code == 200, first.text
    assert (first.json()["status"], first.json()["already"], first.json()["is_walkin"]) == ("ATTENDED", False, False)
    second = attend(client, token)
    assert second.status_code == 200
    assert second.json()["already"] is True
    assert q("SELECT attended_at FROM support_schedules WHERE schedule_id = 2")[0]["attended_at"] is not None
    assert q("SELECT count(*) AS n FROM audit_logs WHERE action_type = 'ATTENDANCE_RECORDED'")[0]["n"] == 1


def test_T21_walkin_ignores_capacity(client):
    q("UPDATE institutions SET capacity_per_slot = 0 WHERE institution_id = 2")
    set_clock("2026-12-21T11:40:00+09:00")
    response = attend(client, login(client, USER_D))
    assert response.status_code == 200
    assert response.json()["is_walkin"] is True
    assert response.json()["institution_name"].startswith("신당종합사회복지관")
    row = q("SELECT status, is_walkin, support_request_id FROM support_schedules WHERE household_id = 4")
    assert (row[0]["status"], row[0]["is_walkin"], row[0]["support_request_id"]) == ("ATTENDED", True, None)


def test_T22_slot_covered_by_lunchbox(client):
    set_clock("2026-12-21T11:40:00+09:00")
    response = attend(client, login(client, USER_A))
    assert response.status_code == 409
    detail = response.json()["detail"]
    assert detail["code"] == "SLOT_ALREADY_COVERED"
    assert detail["existing"]["service_type"] == "LUNCHBOX"
    assert detail["existing"]["meal_slot"] == "LUNCH"
    assert detail["existing"]["institution_name"].startswith("신당종합사회복지관")


def test_T23_window_holiday_and_too_many_attempts(client):
    token = login(client, USER_D)
    set_clock("2026-12-21T13:40:00+09:00")
    closed = attend(client, token)
    assert (closed.status_code, closed.json()["detail"]["code"]) == (409, "ATTENDANCE_WINDOW_CLOSED")
    set_clock("2026-12-25T11:40:00+09:00")
    holiday = attend(client, token, day=date(2026, 12, 25))
    assert (holiday.status_code, holiday.json()["detail"]["code"]) == (409, "NOT_OPERATING_DAY")
    set_clock("2026-12-21T11:40:00+09:00")
    wrong = "0000" if attendance_code(INST_FM_SINDANG, TODAY) != "0000" else "1111"
    for _ in range(5):
        response = attend(client, token, code=wrong)
        assert (response.status_code, response.json()["detail"]["code"]) == (409, "INVALID_CODE")
    sixth = attend(client, token)
    assert (sixth.status_code, sixth.json()["detail"]["code"]) == (429, "TOO_MANY_ATTEMPTS")


def test_attendance_input_errors(client):
    token = login(client, USER_D)
    set_clock("2026-12-21T11:40:00+09:00")
    bad_format = client.post("/api/app/attendance", headers=H(token), json={"institution_id": 2, "code": "12a4"})
    assert (bad_format.status_code, bad_format.json()["detail"]["code"]) == (422, "INVALID_CODE_FORMAT")
    not_free_meal = attend(client, token, institution_id=INST_LB_SINDANG, code="1234")
    assert not_free_meal.status_code == 404
    assert attend(client, token, institution_id=99, code="1234").status_code == 404


def test_T25_links_and_capacity(client):
    admin_token = login(client, ADMIN)
    manage = client.post(
        f"/api/admin/institutions/{INST_FM_SINDANG}/links", headers=H(admin_token), json={"kind": "MANAGE"}
    )
    display = client.post(
        f"/api/admin/institutions/{INST_FM_SINDANG}/links", headers=H(admin_token), json={"kind": "DISPLAY"}
    )
    assert manage.status_code == 200
    assert manage.json()["page_path"] == f"/inst/manage/{manage.json()['token']}"
    manage_token = manage.json()["token"]
    display_token = display.json()["token"]
    assert q("SELECT count(*) AS n FROM institution_links WHERE token_hash = :token", token=manage_token)[0]["n"] == 0
    changed = client.put(f"/api/inst/manage/{manage_token}/capacity", json={"capacity_per_slot": 20})
    assert changed.status_code == 200
    assert changed.json()["capacity_info_status"] == "CONFIRMED"
    assert client.get(f"/api/inst/manage/{manage_token}").json()["capacity_per_slot"] == 20
    audit = q("SELECT actor_role, summary FROM audit_logs WHERE action_type = 'CAPACITY_CHANGED'")
    assert (audit[0]["actor_role"], audit[0]["summary"]) == ("INSTITUTION_LINK", "20")
    wrong_kind = client.put(f"/api/inst/manage/{display_token}/capacity", json={"capacity_per_slot": 5})
    assert (wrong_kind.status_code, wrong_kind.json()["detail"]["code"]) == (401, "INVALID_LINK")
    reissued = client.post(
        f"/api/admin/institutions/{INST_FM_SINDANG}/links", headers=H(admin_token), json={"kind": "MANAGE"}
    )
    assert reissued.json()["token"] != manage_token
    old = client.put(f"/api/inst/manage/{manage_token}/capacity", json={"capacity_per_slot": 5})
    assert old.status_code == 401
    cleared = client.put(f"/api/inst/manage/{reissued.json()['token']}/capacity", json={"capacity_per_slot": None})
    assert cleared.json()["capacity_info_status"] == "UNKNOWN"
    negative = client.put(f"/api/inst/manage/{reissued.json()['token']}/capacity", json={"capacity_per_slot": -1})
    assert negative.status_code == 422


def test_display_page(client):
    admin_token = login(client, ADMIN)
    display = client.post(
        f"/api/admin/institutions/{INST_FM_SINDANG}/links", headers=H(admin_token), json={"kind": "DISPLAY"}
    ).json()["token"]
    page = client.get(f"/api/inst/display/{display}")
    assert page.status_code == 200
    assert page.headers["Cache-Control"] == "no-store"
    body = page.json()
    assert body["code"] == attendance_code(INST_FM_SINDANG, TODAY)
    assert body["is_operating_day"] is True
    assert body["demo_notice"] is True
    assert (body["meal_start"], body["meal_end"]) == ("11:30:00", "13:00:00")
    set_clock("2026-12-25T10:00:00+09:00")
    holiday = client.get(f"/api/inst/display/{display}").json()
    assert holiday["code"] is None
    assert holiday["message"] == "오늘은 운영하지 않는 날입니다"
    assert client.get("/api/inst/display/not-a-token").status_code == 401
