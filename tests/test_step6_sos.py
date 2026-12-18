from datetime import date, time

import pytest

from app.config import settings
from tests.conftest import concurrent_post
from tests.helpers import *  # noqa: F401,F403


def send_sos(client, token, household_id, key=None):
    return client.post(
        "/api/app/meal-check",
        headers=H(token, key or new_key()),
        json={"household_id": household_id, "check_status": "SOS"},
    )


def urgent_body(household_id=HH_D, reviewed=None, exception=True, reason="SOS_RESPONSE", institution=INST_LB_SINDANG):
    return {
        "household_id": household_id,
        "institution_id": institution,
        "reviewed_sos_log_id": reviewed,
        "eligibility_exception": exception,
        "reason_code": reason,
    }


def post_urgent(client, admin_token, body, key=None):
    return client.post("/api/admin/supports/urgent", headers=H(admin_token, key or new_key()), json=body)


def household_row(client, admin_token, household_id):
    rows = client.get("/api/admin/households", headers=H(admin_token)).json()
    return [row for row in rows if row["household_id"] == household_id][0]


def test_T27_sos_then_urgent_lunchbox_releases(client, events):
    token_d = login(client, USER_D)
    admin_token = login(client, ADMIN)
    sos = send_sos(client, token_d, HH_D)
    assert sos.status_code == 200, sos.text
    log_id = sos.json()["log_id"]
    assert sos.json()["sos_active"] is True
    assert [(channel, event) for channel, event, _ in events] == [("admin", "EMERGENCY_SOS")]
    row = household_row(client, admin_token, HH_D)
    assert (row["sos_category"], row["needs_follow_up"], row["active_sos_log_id"]) == (
        "URGENT_SUPPORT_NEEDED", False, log_id
    )
    events.clear()
    urgent = post_urgent(client, admin_token, urgent_body(reviewed=log_id))
    assert urgent.status_code == 200, urgent.text
    assert urgent.json()["schedule"]["status"] == "CONFIRMED"
    assert urgent.json()["sos_released"] is True
    assert urgent.json()["household"]["sos_active"] is False
    sent = {(channel, event) for channel, event, _ in events}
    assert ("admin", "SOS_RESOLVED") in sent
    assert (f"household:{HH_D}", "SOS_RESOLVED") in sent
    assert ("admin", "SCHEDULE_CHANGED") in sent
    audit = q("SELECT summary FROM audit_logs WHERE action_type = 'URGENT_LUNCHBOX_CREATED'")
    assert audit[0]["summary"] == "SOS_RESPONSE:EXCEPTION=1:SOS_RELEASED=1"


def test_T28_newer_sos_is_kept(client):
    token_d = login(client, USER_D)
    admin_token = login(client, ADMIN)
    first = send_sos(client, token_d, HH_D).json()["log_id"]
    second = send_sos(client, token_d, HH_D).json()["log_id"]
    assert second > first
    urgent = post_urgent(client, admin_token, urgent_body(reviewed=first))
    assert urgent.status_code == 200
    assert urgent.json()["sos_released"] is False
    row = household_row(client, admin_token, HH_D)
    assert row["sos_active"] is True
    assert row["sos_category"] == "FOLLOW_UP_NEEDED"
    assert row["needs_follow_up"] is True


def test_T29_urgent_blocked_cases(client, monkeypatch):
    admin_token = login(client, ADMIN)
    set_clock("2026-12-26T10:00:00+09:00")
    saturday = post_urgent(client, admin_token, urgent_body())
    assert (saturday.status_code, saturday.json()["detail"]["code"], saturday.json()["detail"]["reason"]) == (
        409, "URGENT_NOT_AVAILABLE", "NOT_WORKING_DAY"
    )
    set_clock("2026-12-22T10:30:00+09:00")
    monkeypatch.setattr(settings, "urgent_lunchbox_cutoff", time(10, 0))
    late = post_urgent(client, admin_token, urgent_body())
    assert late.json()["detail"]["reason"] == "AFTER_CUTOFF"
    monkeypatch.setattr(settings, "urgent_lunchbox_cutoff", None)
    created = post_urgent(client, admin_token, urgent_body())
    assert created.status_code == 200
    assert created.json()["deadline_info"] == "UNKNOWN"
    no_exception = post_urgent(client, admin_token, urgent_body(household_id=HH_B, exception=False, reason=None))
    assert (no_exception.status_code, no_exception.json()["detail"]["code"]) == (409, "ELIGIBILITY_EXCEPTION_REQUIRED")
    exception_without_reason = post_urgent(client, admin_token, urgent_body(household_id=HH_B, reason=None))
    assert exception_without_reason.json()["detail"]["code"] == "ELIGIBILITY_EXCEPTION_REQUIRED"


def test_urgent_slot_covered_idempotent_and_validation(client):
    admin_token = login(client, ADMIN)
    covered = post_urgent(client, admin_token, urgent_body(household_id=HH_A, exception=False, reason=None))
    assert (covered.status_code, covered.json()["detail"]["code"]) == (409, "SLOT_ALREADY_COVERED")
    assert covered.json()["detail"]["existing"]["service_type"] == "LUNCHBOX"
    key = new_key()
    first = post_urgent(client, admin_token, urgent_body(), key)
    again = post_urgent(client, admin_token, urgent_body(), key)
    assert again.status_code == 200
    assert again.json()["schedule"]["schedule_id"] == first.json()["schedule"]["schedule_id"]
    different = post_urgent(client, admin_token, urgent_body(reason="OTHER"), key)
    assert different.json()["detail"]["code"] == "IDEMPOTENCY_KEY_REUSED"
    no_key = client.post("/api/admin/supports/urgent", headers=H(admin_token), json=urgent_body())
    assert no_key.json()["detail"]["code"] == "IDEMPOTENCY_KEY_REQUIRED"
    assert post_urgent(client, admin_token, urgent_body(household_id=999)).status_code == 404
    assert post_urgent(client, admin_token, urgent_body(institution=INST_FM_SINDANG)).status_code == 404


def test_T30_urgent_cancel_rules(client):
    token_d = login(client, USER_D)
    admin_token = login(client, ADMIN)
    schedule_id = post_urgent(client, admin_token, urgent_body()).json()["schedule"]["schedule_id"]
    by_user = client.post(f"/api/app/schedules/{schedule_id}/cancel", headers=H(token_d))
    assert (by_user.status_code, by_user.json()["detail"]["code"]) == (409, "URGENT_CANCEL_NOT_ALLOWED")
    by_admin = client.post(f"/api/admin/schedules/{schedule_id}/cancel", headers=H(admin_token), json={})
    assert by_admin.status_code == 200
    checks = client.get("/api/admin/meal-checks", headers=H(admin_token)).json()
    assert [(item["household_id"], item["reason"]) for item in checks] == [(HH_D, "URGENT_CANCELLED")]
    assert checks[0]["today_risk"] is not None
    assert checks[0]["risk_band"] in ("LOW", "MEDIUM", "HIGH")


def test_T31_sos_with_confirmed_lunchbox_needs_follow_up(client):
    token_a = login(client, USER_A)
    admin_token = login(client, ADMIN)
    assert send_sos(client, token_a, HH_A).status_code == 200
    row = household_row(client, admin_token, HH_A)
    assert (row["sos_category"], row["needs_follow_up"]) == ("FOLLOW_UP_NEEDED", True)


def test_T32_sos_not_released_by_other_actions(client):
    token_d = login(client, USER_D)
    admin_token = login(client, ADMIN)
    send_sos(client, token_d, HH_D)
    good = client.post("/api/app/meal-check", headers=H(token_d), json={"household_id": HH_D, "check_status": "GOOD"})
    assert good.status_code == 200
    assert good.json()["sos_active"] is True
    set_clock("2026-12-21T11:40:00+09:00")
    attended = client.post(
        "/api/app/attendance",
        headers=H(token_d),
        json={"institution_id": INST_FM_SINDANG, "code": attendance_code(INST_FM_SINDANG, date(2026, 12, 21))},
    )
    assert attended.status_code == 200
    row = household_row(client, admin_token, HH_D)
    assert row["sos_active"] is True
    assert row["attended_after_sos"] is True
    future = client.post(
        "/api/admin/support-requests",
        headers=H(admin_token, new_key()),
        json={**body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-23"), "household_id": HH_A},
    )
    assert future.status_code == 200
    assert household_row(client, admin_token, HH_D)["sos_active"] is True


def test_T33_follow_up_rules(client):
    token_d = login(client, USER_D)
    admin_token = login(client, ADMIN)
    old_log = send_sos(client, token_d, HH_D).json()["log_id"]
    new_log = send_sos(client, token_d, HH_D).json()["log_id"]
    stale = client.post(
        f"/api/admin/households/{HH_D}/sos/{old_log}/follow-up", headers=H(admin_token), json={"outcome": "RESOLVED"}
    )
    assert (stale.status_code, stale.json()["detail"]["code"]) == (409, "SOS_NOT_LATEST_ACTIVE")
    wrong_household = client.post(
        f"/api/admin/households/{HH_A}/sos/{new_log}/follow-up", headers=H(admin_token), json={"outcome": "RESOLVED"}
    )
    assert wrong_household.status_code == 404
    path = f"/api/admin/households/{HH_D}/sos/{new_log}/follow-up"
    referred = client.post(path, headers=H(admin_token), json={"outcome": "REFERRED"})
    assert (referred.status_code, referred.json()["sos_active"]) == (200, True)
    resolved = client.post(path, headers=H(admin_token), json={"outcome": "RESOLVED"})
    assert (resolved.status_code, resolved.json()["sos_active"]) == (200, False)
    repeat = client.post(path, headers=H(admin_token), json={"outcome": "RESOLVED"})
    assert repeat.status_code == 200
    conflict = client.post(path, headers=H(admin_token), json={"outcome": "NO_CONTACT"})
    assert (conflict.status_code, conflict.json()["detail"]["code"]) == (409, "OUTCOME_CONFLICT")
    audit = q("SELECT count(*) AS n FROM audit_logs WHERE action_type = 'SOS_FOLLOW_UP' AND summary = 'RESOLVED'")
    assert audit[0]["n"] == 1


def test_follow_up_resolved_without_support_today(client, events):
    token_d = login(client, USER_D)
    admin_token = login(client, ADMIN)
    log_id = send_sos(client, token_d, HH_D).json()["log_id"]
    events.clear()
    done = client.post(
        f"/api/admin/households/{HH_D}/sos/{log_id}/follow-up", headers=H(admin_token), json={"outcome": "RESOLVED"}
    )
    assert done.status_code == 200
    assert {(channel, event) for channel, event, _ in events} == {
        ("admin", "SOS_RESOLVED"), (f"household:{HH_D}", "SOS_RESOLVED")
    }


@pytest.mark.anyio
async def test_T43_sos_concurrent_same_key(client, events):
    token_d = login(client, USER_D)
    key = new_key()
    body = {"household_id": HH_D, "check_status": "SOS"}
    responses = await concurrent_post("/api/app/meal-check", body, [H(token_d, key)] * 5)
    assert [response.status_code for response in responses] == [200] * 5
    assert len({response.json()["log_id"] for response in responses}) == 1
    assert sum(1 for response in responses if response.json()["deduplicated"] is False) == 1
    assert q("SELECT count(*) AS n FROM meal_logs WHERE household_id = 4 AND check_status = 'SOS'")[0]["n"] == 1
    assert q("SELECT count(*) AS n FROM audit_logs WHERE action_type = 'EMERGENCY_SOS'")[0]["n"] == 1
    assert q("SELECT count(*) AS n FROM unmet_need_logs WHERE need_type = 'SOS_EMERGENCY'")[0]["n"] == 1
    assert len([item for item in events if item[1] == "EMERGENCY_SOS"]) == 1
    fresh = send_sos(client, token_d, HH_D)
    assert fresh.json()["deduplicated"] is False


def test_sos_requires_key_and_own_household(client):
    token_d = login(client, USER_D)
    no_key = client.post("/api/app/meal-check", headers=H(token_d), json={"household_id": HH_D, "check_status": "SOS"})
    assert no_key.json()["detail"]["code"] == "IDEMPOTENCY_KEY_REQUIRED"
    other = client.post(
        "/api/app/meal-check", headers=H(token_d, new_key()), json={"household_id": HH_A, "check_status": "GOOD"}
    )
    assert other.status_code == 403
