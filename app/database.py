"""엔진·세션. 서비스는 db.execute(text(...), {...})를 직접 쓴다."""

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

_engine = None
_Session = sessionmaker(autoflush=False, expire_on_commit=False)
_demo_schema: str | None = None
_demo_listener = None


def configure_engine(url: str, *, require_ssl: bool) -> None:
    """엔진을 만든다. 바인딩 값이 예외 메시지에 찍히지 않게 hide_parameters=True. 명세 §3.3."""
    global _engine
    _engine = create_engine(
        url,
        pool_size=5,
        max_overflow=2,
        pool_pre_ping=True,
        connect_args={"sslmode": "require" if require_ssl else "disable"},
        hide_parameters=True,
        echo=False,
    )
    _Session.configure(bind=_engine)


def is_configured() -> bool:
    return _engine is not None


def get_engine():
    return _engine


def new_session() -> Session:
    return _Session()


def demo_active() -> bool:
    return _demo_schema is not None


def demo_schema() -> str | None:
    return _demo_schema


def activate_demo_schema(schema: str) -> None:
    """시연 전용 스키마를 모든 연결의 search_path 앞에 둔다. STEP 10."""
    global _demo_schema, _demo_listener
    from psycopg2 import sql
    from sqlalchemy import event

    deactivate_demo_schema()
    _demo_schema = schema

    def _set_search_path(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute(sql.SQL("SET search_path TO {}, extensions").format(sql.Identifier(schema)))
        cursor.close()
        dbapi_connection.commit()

    _demo_listener = _set_search_path
    event.listen(_engine, "connect", _demo_listener)
    _engine.dispose()


def deactivate_demo_schema() -> None:
    global _demo_schema, _demo_listener
    if _demo_listener is not None and _engine is not None:
        from sqlalchemy import event

        event.remove(_engine, "connect", _demo_listener)
        _engine.dispose()
    _demo_schema = None
    _demo_listener = None
