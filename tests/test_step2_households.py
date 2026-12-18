import re

from app.core import households
from tests.helpers import *  # noqa: F401,F403

REGISTER_BODY = {
    "full_name": "홍길동",
    "phone": "010-0000-0000",
    "detail_address": "서울특별시 중구 테스트로 1",
    "medical_note": None,
    "dong_name": "신당동",
    "household_type": "ELDERLY_ALONE",
    "age": 78,
    "household_size": 1,
    "recognized_income": None,
    "has_mobility_issue": True,
    "disability_severity": "NONE",
    "has_child_meal_risk": None,
    "has_contact_person": False,
    "voucher_balance": 0,
    "monthly_voucher_limit": 150000,
    "income_band": None,
    "self_rated_health": None,
}


def test_T47_register_household(client):
    token = login(client, ADMIN)
    response = client.post("/api/admin/households", headers=H(token), json=REGISTER_BODY)
    assert response.status_code == 200, response.text
    assert response.headers["Cache-Control"] == "no-store"
    body = response.json()
    assert re.fullmatch(r"dd\d{6}", body["login_id"])
    assert body["masked_name"] == "홍*동"
    assert len(body["initial_password"]) == 10
    assert not set(body["initial_password"]) & set("0O1lI")
    dong = q("SELECT center_lat, center_lng FROM admin_dongs WHERE adm_dong_name = '신당동'")[0]
    assert (body["lat"], body["lng"]) == (dong["center_lat"], dong["center_lng"])
    household = q("SELECT lat, lng, household_size_verified, voucher_balance_verified FROM households "
                  "WHERE household_id = :id", id=body["household_id"])[0]
    assert (household["lat"], household["lng"]) == (dong["center_lat"], dong["center_lng"])
    assert household["household_size_verified"] is True
    assert household["voucher_balance_verified"] is True
    assert login(client, body["login_id"], body["initial_password"])
    policies = q("SELECT status FROM v_household_policy_eligibility WHERE household_id = :id", id=body["household_id"])
    assert len(policies) == 3
    assert q("SELECT 1 FROM audit_logs WHERE action_type = 'HOUSEHOLD_REGISTERED'")
    second = client.post("/api/admin/households", headers=H(token), json=REGISTER_BODY).json()
    assert second["household_id"] != body["household_id"]
    assert second["login_id"] != body["login_id"]


def test_T47_register_invalid_dong_and_missing_coordinates(client):
    token = login(client, ADMIN)
    bad_dong = client.post("/api/admin/households", headers=H(token), json={**REGISTER_BODY, "dong_name": "강남동"})
    assert bad_dong.status_code == 422
    assert bad_dong.json()["detail"]["code"] == "INVALID_DONG"
    q("UPDATE admin_dongs SET center_lat = NULL, center_lng = NULL WHERE adm_dong_name = '명동'")
    missing = client.post("/api/admin/households", headers=H(token), json={**REGISTER_BODY, "dong_name": "명동"})
    assert missing.status_code == 409
    assert missing.json()["detail"]["code"] == "DONG_COORDINATES_MISSING"
    assert q("SELECT count(*) AS n FROM households")[0]["n"] == 4


def test_register_rejects_extra_and_skips_balance_flag(client):
    token = login(client, ADMIN)
    extra = client.post("/api/admin/households", headers=H(token), json={**REGISTER_BODY, "login_id": "mine"})
    assert extra.status_code == 422
    without_balance = {key: value for key, value in REGISTER_BODY.items() if key != "voucher_balance"}
    created = client.post("/api/admin/households", headers=H(token), json=without_balance).json()
    flag = q("SELECT voucher_balance_verified FROM households WHERE household_id = :id", id=created["household_id"])
    assert flag[0]["voucher_balance_verified"] is False


def test_mask_name_rules():
    assert households.mask_name("김철") == "김*"
    assert households.mask_name("김영철") == "김*철"
    assert households.mask_name("남궁민수아") == "남***아"


def test_T48_reset_password(client):
    admin_token = login(client, ADMIN)
    old_token = login(client, USER_A)
    response = client.post(f"/api/admin/households/{HH_A}/reset-password", headers=H(admin_token))
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    body = response.json()
    assert body["token_version"] == 2
    stale = client.post("/api/app/auth/refresh", headers=H(old_token))
    assert stale.status_code == 401
    assert stale.json()["detail"]["code"] == "TOKEN_REVOKED"
    old_login = client.post("/api/auth/login", json={"login_id": USER_A, "password": TEST_PASSWORD})
    assert old_login.status_code == 401
    assert login(client, USER_A, body["new_password"])
    assert q("SELECT 1 FROM audit_logs WHERE action_type = 'PASSWORD_RESET'")
    assert client.post("/api/admin/households/999/reset-password", headers=H(admin_token)).status_code == 404


def test_T39_profile_view_and_audit_failure(client, monkeypatch):
    token = login(client, ADMIN)
    response = client.get(f"/api/admin/households/{HH_A}/profile", headers=H(token))
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.json()["full_name"] == "김영철"
    assert response.json()["phone"] == "010-2345-6789"
    before = q("SELECT count(*) AS n FROM audit_logs WHERE action_type = 'PROFILE_VIEW'")[0]["n"]
    assert before == 2

    def failing_audit(*args, **kwargs):
        raise RuntimeError("audit down")

    monkeypatch.setattr(households, "write_audit", failing_audit)
    failed = client.get(f"/api/admin/households/{HH_A}/profile", headers=H(token))
    assert failed.status_code == 500
    assert "김영철" not in failed.text
    assert "010-2345-6789" not in failed.text


def test_audit_log_list_has_names(client):
    token = login(client, ADMIN)
    client.get(f"/api/admin/households/{HH_A}/profile", headers=H(token))
    rows = client.get("/api/admin/audit-logs", headers=H(token)).json()
    assert len(rows) <= 50
    latest = rows[0]
    assert set(latest) == {
        "audit_id", "actor_user_id", "actor_role", "action_type", "target_table", "target_id",
        "summary", "created_at", "actor_name", "target_label",
    }
    assert latest["actor_name"] == "중구청 복지담당자"
    assert latest["target_label"] == "김*철"
