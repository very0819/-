import hashlib
import hmac
import os
import secrets
import uuid
from datetime import date, datetime
from pathlib import Path

import pytest
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
_env = {**dotenv_values(ROOT / ".env"), **os.environ}
PROD_URL = (_env.get("DATABASE_URL") or "").strip()
TEST_URL = (_env.get("TEST_DATABASE_URL") or "").strip()
if not TEST_URL or TEST_URL == PROD_URL:
    pytest.exit("TEST_DATABASE_URL이 비어 있거나 DATABASE_URL과 같습니다. 테스트를 시작하지 않습니다.", returncode=2)

TEST_ENC_KEY = "t" + secrets.token_urlsafe(24)
TEST_PASSWORD = "t" + secrets.token_urlsafe(12)
os.environ.update(
    {
        "DATABASE_URL": TEST_URL,
        "DATABASE_REQUIRE_SSL": "false",
        "JWT_SECRET_KEY": secrets.token_urlsafe(32),
        "ATTENDANCE_CODE_SECRET": secrets.token_urlsafe(32),
        "DB_ENC_KEY": TEST_ENC_KEY,
        "DEMO_MODE": "true",
        "DEMO_NOW": "2026-12-21T10:00:00+09:00",
        "DEMO_AUTO_SEED": "false",
        "URGENT_LUNCHBOX_CUTOFF": "",
    }
)

ADMIN, USER_A, USER_B, USER_C, USER_D = "admin_junggu", "user_a", "user_b", "user_c", "user_d"
HH_A, HH_B, HH_C, HH_D = 1, 2, 3, 4
INST_LB_SINDANG, INST_FM_SINDANG, INST_LB_JUNGNIM, INST_FM_JUNGNIM = 1, 2, 3, 4
OLD_RISK = {"risk_score", "risk_level", "predicted_d_day"}
RISK_DAY_KEYS = {"baseline_risk", "projected_risk", "factors", "risk_band"}


def new_key() -> str:
    return str(uuid.uuid4())


def H(token: str, idem: str | None = None) -> dict:
    headers = {"Authorization": f"Bearer {token}"}
    if idem:
        headers["Idempotency-Key"] = idem
    return headers


def set_clock(iso: str) -> None:
    from app.core import clock

    clock.set_business_now(datetime.fromisoformat(iso))


def login(client, login_id: str, password: str | None = None) -> str:
    response = client.post("/api/auth/login", json={"login_id": login_id, "password": password or TEST_PASSWORD})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def q(_sql: str, **params) -> list[dict]:
    """테스트 DB 직접 조회·변경(사전 데이터, 검증용). 앱 코드에서는 쓰지 않는다."""
    from sqlalchemy import text

    from app import database

    with database.get_engine().begin() as conn:
        result = conn.execute(text(_sql), params)
        return [dict(row) for row in result.mappings()] if result.returns_rows else []


def attendance_code(institution_id: int, day: date) -> str:
    secret = os.environ["ATTENDANCE_CODE_SECRET"]
    digest = hmac.new(secret.encode(), f"{institution_id}|{day.isoformat()}".encode(), hashlib.sha256).digest()
    return str(int.from_bytes(digest[:4], "big") % 10000).zfill(4)


def body_once(service_type, institution_id, day, meal_slot="LUNCH", place_id=None) -> dict:
    return {
        "service_type": service_type,
        "request_type": "ONCE",
        "institution_id": institution_id,
        "place_id": place_id,
        "start_date": day,
        "end_date": day,
        "repeat_days": [],
        "meal_slot": meal_slot,
    }


def body_recurring(service_type, institution_id, start, end, days, meal_slot="LUNCH") -> dict:
    return {
        "service_type": service_type,
        "request_type": "RECURRING",
        "institution_id": institution_id,
        "place_id": None,
        "start_date": start,
        "end_date": end,
        "repeat_days": days,
        "meal_slot": meal_slot,
    }
