"""시연 스키마 자동 준비. DEMO_MODE=true이고 DEMO_AUTO_SEED=true일 때만 부른다. v5.3 V11, I-48.

앱이 SQL 파일을 실행하는 유일한 곳이다. 기본 스키마(public)는 건드리지 않는다.
"""

import logging
from pathlib import Path

import psycopg2
from psycopg2 import sql

from app import database
from app.config import settings

logger = logging.getLogger("app.demo")

DEMO_SCHEMA = "deundeun_demo_v52"
DEMO_PASSWORD = "Demo1234"
SEED_START_MARKER = "-- 1. 서울특별시 중구 15개 공식 행정동 코드"
SQL_DIR = Path(__file__).resolve().parents[1] / "deundeun_build" / "db"
ADVISORY_LOCK_KEY = 5201219


def seed_body(seed_text: str) -> str:
    """시드 파일에서 입력 구간(시작 표시 줄부터 끝까지)만 자른다. TRUNCATE와 자리표시자 검사는 빠진다."""
    start = seed_text.find(SEED_START_MARKER)
    if start < 0:
        raise RuntimeError("시드 파일에서 시작 표시 줄을 찾지 못했습니다")
    return seed_text[start:]


def _read_sql(file_name: str) -> str:
    return (SQL_DIR / file_name).read_text(encoding="utf-8")


def _schema_exists(cursor) -> bool:
    cursor.execute("SELECT to_regclass(%s)", (f"{DEMO_SCHEMA}.users",))
    return cursor.fetchone()[0] is not None


def _create_schema(cursor) -> None:
    cursor.execute("CREATE SCHEMA IF NOT EXISTS extensions")
    cursor.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto SCHEMA extensions")
    cursor.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(DEMO_SCHEMA)))
    cursor.execute(sql.SQL("SET LOCAL search_path TO {}, extensions").format(sql.Identifier(DEMO_SCHEMA)))
    cursor.execute(_read_sql("01_schema.sql"))
    cursor.execute(_read_sql("02_logic_and_views.sql"))
    cursor.execute(
        """
        CREATE TEMP TABLE _seed ON COMMIT DROP AS
        SELECT CAST(%(demo_date)s AS DATE) AS demo_date,
               CAST(%(enc_key)s AS TEXT) AS enc_key,
               CAST(%(demo_pw)s AS TEXT) AS demo_pw
        """,
        {
            "demo_date": settings.demo_now.date().isoformat(),
            "enc_key": settings.db_enc_key,
            "demo_pw": DEMO_PASSWORD,
        },
    )
    cursor.execute(seed_body(_read_sql("03_seed_demo.sql")))


def prepare_demo_schema() -> str:
    """시연 스키마가 없으면 만들고 시드를 넣는다. 있으면 그대로 쓴다. 결과는 'created' 또는 'reused'.

    한 트랜잭션이라 실패하면 아무것도 남지 않는다. 실패하면 예외를 내서 서버가 뜨지 않게 한다.
    """
    connection = database.get_engine().raw_connection()
    try:
        cursor = connection.cursor()
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", (ADVISORY_LOCK_KEY,))
        if _schema_exists(cursor):
            connection.commit()
            result = "reused"
        else:
            _create_schema(cursor)
            connection.commit()
            result = "created"
    except (psycopg2.Error, OSError, RuntimeError) as error:
        connection.rollback()
        raise RuntimeError(f"시연 DB 준비 실패: {type(error).__name__}: {error}") from error
    finally:
        connection.close()
    logger.info("시연 DB %s: %s", DEMO_SCHEMA, "생성" if result == "created" else "재사용")
    return result


def start_demo() -> str:
    """lifespan에서 부른다. 스키마를 준비하고 모든 연결이 그 스키마를 쓰게 한다."""
    from app.core import clock

    result = prepare_demo_schema()
    database.activate_demo_schema(DEMO_SCHEMA)
    clock.clear_holiday_cache()
    return result
