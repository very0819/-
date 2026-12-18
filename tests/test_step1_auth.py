import jwt

from app import auth
from tests.helpers import *  # noqa: F401,F403


def test_T01_login_roles_and_claims(client):
    admin_login = client.post("/api/auth/login", json={"login_id": ADMIN, "password": TEST_PASSWORD}).json()
    user_login = client.post("/api/auth/login", json={"login_id": USER_A, "password": TEST_PASSWORD}).json()
    assert admin_login["role"] == "ADMIN"
    assert admin_login["household_id"] is None
    assert user_login["household_id"] == HH_A
    admin_claims = jwt.decode(admin_login["access_token"], options={"verify_signature": False})
    user_claims = jwt.decode(user_login["access_token"], options={"verify_signature": False})
    assert admin_claims["exp"] - admin_claims["iat"] == 8 * 3600
    assert user_claims["exp"] - user_claims["iat"] == 30 * 86400
    assert admin_claims["tv"] == 1
    assert isinstance(admin_claims["sub"], str)


def test_T02_refresh_then_force_logout(client):
    token = login(client, USER_A)
    admin_token = login(client, ADMIN)
    refreshed = client.post("/api/app/auth/refresh", headers=H(token))
    assert refreshed.status_code == 200
    assert refreshed.json()["access_token"]
    forced = client.post(f"/api/admin/households/{HH_A}/force-logout", headers=H(admin_token))
    assert forced.status_code == 200
    assert forced.json()["token_version"] == 2
    after = client.post("/api/app/auth/refresh", headers=H(token))
    assert after.status_code == 401
    assert after.json()["detail"]["code"] == "TOKEN_REVOKED"
    audit = q("SELECT 1 FROM audit_logs WHERE action_type = 'FORCE_LOGOUT'")
    assert audit


def test_T03_other_household_home_forbidden(client):
    token = login(client, USER_A)
    response = client.get(f"/api/app/home/{HH_B}", headers=H(token))
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "FORBIDDEN"


def test_auth_errors(client):
    assert client.get("/api/app/schedule").json()["detail"]["code"] == "UNAUTHORIZED"
    assert client.get("/api/admin/households", headers=H(login(client, USER_A))).status_code == 403
    garbage = client.get("/api/admin/households", headers=H("not.a.token"))
    assert garbage.status_code == 401


def test_validation_error_hides_input(client):
    response = client.post("/api/auth/login", json={"login_id": ADMIN, "password": TEST_PASSWORD, "extra": 1})
    assert response.status_code == 422
    assert response.json() == {"detail": {"code": "VALIDATION_ERROR", "message": "입력 형식 오류"}}


def test_health(client):
    response = client.get("/api/system/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_T41_clock_endpoint_and_demo_toggle(client, monkeypatch):
    from app.config import settings

    admin_token = login(client, ADMIN)
    clock_response = client.get("/api/system/clock")
    assert clock_response.json()["demo_mode"] is True
    changed = client.put(
        "/api/admin/demo/clock", headers=H(admin_token), json={"business_now": "2026-12-21T11:40:00+09:00"}
    )
    assert changed.status_code == 200
    assert changed.json()["business_now"].startswith("2026-12-21T11:4")
    assert q("SELECT 1 FROM audit_logs WHERE action_type = 'DEMO_CLOCK_CHANGED'")
    monkeypatch.setattr(settings, "demo_mode", False)
    off = client.put(
        "/api/admin/demo/clock", headers=H(admin_token), json={"business_now": "2026-12-21T11:40:00+09:00"}
    )
    assert off.status_code == 404


def test_T49_login_lockout(client, monkeypatch):
    for _ in range(5):
        response = client.post("/api/auth/login", json={"login_id": USER_A, "password": "wrong"})
        assert response.status_code == 401
        assert response.json()["detail"]["code"] == "UNAUTHORIZED"
    locked = client.post("/api/auth/login", json={"login_id": USER_A, "password": TEST_PASSWORD})
    assert locked.status_code == 429
    assert locked.json()["detail"]["code"] == "TOO_MANY_ATTEMPTS"
    base = auth._mono()
    monkeypatch.setattr(auth, "_mono", lambda: base + 601)
    assert client.post("/api/auth/login", json={"login_id": USER_A, "password": TEST_PASSWORD}).status_code == 200
    unknown = client.post("/api/auth/login", json={"login_id": "no_such_user", "password": "x"})
    assert unknown.status_code == 401
    assert unknown.json()["detail"]["code"] == "UNAUTHORIZED"
