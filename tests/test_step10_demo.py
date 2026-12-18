import asyncio

import httpx
import jwt
import pytest
from sqlalchemy import text

from app import database, demo_bootstrap
from app.main import app
from tests.helpers import *  # noqa: F401,F403


@pytest.fixture
def demo_schema():
    """테스트가 만든 시연 스키마를 반드시 지우고 원래 연결로 되돌린다."""
    yield demo_bootstrap.DEMO_SCHEMA
    database.deactivate_demo_schema()
    with database.get_engine().begin() as connection:
        connection.execute(text(f"DROP SCHEMA IF EXISTS {demo_bootstrap.DEMO_SCHEMA} CASCADE"))


def schema_exists() -> bool:
    return q("SELECT to_regnamespace(:name) IS NOT NULL AS present", name=demo_bootstrap.DEMO_SCHEMA)[0]["present"]


def test_T64_seed_body_cuts_input_section():
    seed_text = (demo_bootstrap.SQL_DIR / "03_seed_demo.sql").read_text(encoding="utf-8")
    body = demo_bootstrap.seed_body(seed_text)
    assert body.startswith(demo_bootstrap.SEED_START_MARKER)
    assert "TRUNCATE" not in body
    assert "__SET_" not in body
    assert "INSERT INTO users" in body
    with pytest.raises(RuntimeError):
        demo_bootstrap.seed_body("SELECT 1;")


def test_T65_prepare_creates_once_and_leaves_public_alone(demo_schema):
    public_users_before = q("SELECT user_id, password_hash FROM users ORDER BY user_id")
    assert schema_exists() is False
    assert demo_bootstrap.prepare_demo_schema() == "created"
    assert demo_bootstrap.prepare_demo_schema() == "reused"
    counts = q(
        f"""SELECT (SELECT count(*) FROM {demo_schema}.users) AS users,
                   (SELECT count(*) FROM {demo_schema}.households) AS households,
                   (SELECT count(*) FROM {demo_schema}.support_schedules) AS schedules"""
    )[0]
    assert (counts["users"], counts["households"], counts["schedules"]) == (5, 4, 3)
    assert q("SELECT user_id, password_hash FROM users ORDER BY user_id") == public_users_before
    views = q("SELECT count(*) AS n FROM pg_views WHERE schemaname = 'public' AND viewname LIKE 'v\\_%'")
    assert views[0]["n"] == 4
    first_date = q(f"SELECT min(service_date) AS day FROM {demo_schema}.support_schedules")[0]["day"]
    assert first_date.isoformat() == "2026-12-21"


def test_T66_demo_login_and_token_isolation(client, demo_schema):
    normal_token = login(client, USER_A)
    demo_bootstrap.start_demo()
    assert database.demo_active() is True
    response = client.post("/api/auth/login", json={"login_id": USER_A, "password": demo_bootstrap.DEMO_PASSWORD})
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "FORBIDDEN"

    async def local_calls():
        transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 50000))
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as local:
            clock_response = await local.get("/api/system/clock")
            assert clock_response.json()["demo_auto_login"] is True
            results = {}
            for login_id in (ADMIN, USER_A, USER_B, USER_C, USER_D):
                reply = await local.post(
                    "/api/auth/login", json={"login_id": login_id, "password": demo_bootstrap.DEMO_PASSWORD}
                )
                results[login_id] = reply
            token = results[USER_A].json()["access_token"]
            home = await local.get(f"/api/app/home/{HH_A}", headers=H(token))
            admin_token = results[ADMIN].json()["access_token"]
            profile = await local.get(f"/api/admin/households/{HH_A}/profile", headers=H(admin_token))
            old_secret = await local.get(f"/api/app/home/{HH_A}", headers=H(normal_token))
            return results, home, profile, old_secret, token

    results, home, profile, old_secret, demo_token = asyncio.run(local_calls())
    assert {login_id: reply.status_code for login_id, reply in results.items()} == {
        ADMIN: 200, USER_A: 200, USER_B: 200, USER_C: 200, USER_D: 200
    }
    assert home.status_code == 200
    assert home.json()["week"]["days"][0]["projected_risk"] == 42
    assert profile.json()["full_name"] == "김영철"
    assert old_secret.status_code == 401
    with pytest.raises(jwt.InvalidSignatureError):
        jwt.decode(demo_token, __import__("os").environ["JWT_SECRET_KEY"], algorithms=["HS256"])


def test_T67_local_only_access(client, demo_schema):
    assert client.get("/api/system/health").status_code == 200
    demo_bootstrap.start_demo()
    blocked = client.get("/api/system/health")
    assert (blocked.status_code, blocked.json()["detail"]["code"]) == (403, "FORBIDDEN")

    async def local_health():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as local:
            return await local.get("/api/system/health")

    assert asyncio.run(local_health()).status_code == 200
    database.deactivate_demo_schema()
    assert client.get("/api/system/health").status_code == 200


def test_T68_failed_preparation_leaves_nothing(monkeypatch, tmp_path, demo_schema):
    broken_dir = tmp_path / "db"
    broken_dir.mkdir()
    for name in ("01_schema.sql", "02_logic_and_views.sql"):
        (broken_dir / name).write_text((demo_bootstrap.SQL_DIR / name).read_text(encoding="utf-8"), encoding="utf-8")
    (broken_dir / "03_seed_demo.sql").write_text(
        "-- 1. 서울특별시 중구 15개 공식 행정동 코드\nINSERT INTO no_such_table VALUES (1);\n", encoding="utf-8"
    )
    monkeypatch.setattr(demo_bootstrap, "SQL_DIR", broken_dir)
    with pytest.raises(RuntimeError) as failure:
        demo_bootstrap.prepare_demo_schema()
    assert "시연 DB 준비 실패" in str(failure.value)
    assert schema_exists() is False
    assert database.demo_active() is False


def test_T69_web_files_served_only_when_present(client, monkeypatch, tmp_path):
    import app.main as main_module

    monkeypatch.setattr(main_module, "WEB_DIR", tmp_path)
    assert client.get("/").status_code == 404
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>든든한끼</html>", encoding="utf-8")
    (tmp_path / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    root = client.get("/")
    assert root.status_code == 200
    assert "든든한끼" in root.text
    assert client.get("/inst/display/abc").text == root.text
    assert client.get("/assets/app.js").text == "console.log(1)"
    assert client.get("/assets/../index.html").status_code in (404, 200)
    assert client.get("/assets/%2e%2e/index.html").status_code == 404
    assert client.get("/api/system/health").json() == {"status": "ok"}
