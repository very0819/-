from tests.helpers import *  # noqa: F401,F403  반드시 맨 위: 환경변수를 먼저 넣는다
from tests import helpers

import asyncio

import httpx
import psycopg2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url

from app import database

database.configure_engine(helpers.TEST_URL, require_ssl=False)

from app import auth, sse  # noqa: E402
from app.core import attendance, clock  # noqa: E402
from app.main import app  # noqa: E402

SEED_SRC = helpers.ROOT / "deundeun_build" / "db" / "03_seed_demo.sql"
SEED_TEST = helpers.ROOT / "tests" / "sql" / "03_seed_test.sql"


def _write_test_seed() -> None:
    sql = SEED_SRC.read_text(encoding="utf-8")
    sql = sql.replace("'__SET_DB_ENC_KEY__'", f"'{helpers.TEST_ENC_KEY}'")
    sql = sql.replace("'__SET_DEMO_PASSWORD__'", f"'{helpers.TEST_PASSWORD}'")
    assert "'__SET_" not in sql
    SEED_TEST.parent.mkdir(parents=True, exist_ok=True)
    SEED_TEST.write_text(sql, encoding="utf-8")


def reseed() -> None:
    dsn = make_url(helpers.TEST_URL).set(drivername="postgresql").render_as_string(hide_password=False)
    conn = psycopg2.connect(dsn, sslmode="disable")
    try:
        with conn, conn.cursor() as cur:
            cur.execute(SEED_TEST.read_text(encoding="utf-8"))
    finally:
        conn.close()


_write_test_seed()


@pytest.fixture(scope="session")
def client():
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def fresh_state():
    reseed()
    clock.clear_holiday_cache()
    clock.reset_clock()
    auth.reset_login_limits()
    sse.reset_subscribers()
    attendance.reset_attempts()
    helpers.set_clock("2026-12-21T10:00:00+09:00")
    yield


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def events(monkeypatch):
    """publish_event 호출을 기록한다."""
    sent = []

    async def _record(channel, event, data):
        sent.append((channel, event, data))

    monkeypatch.setattr(sse, "publish_event", _record)
    return sent


async def concurrent_post(path: str, json_body: dict, headers_list: list[dict]) -> list[httpx.Response]:
    """같은 요청을 동시에 보낸다(T17, T24, T43). 요청한 쪽 주소는 127.0.0.1이다."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as async_client:
        return await asyncio.gather(*[async_client.post(path, json=json_body, headers=h) for h in headers_list])
