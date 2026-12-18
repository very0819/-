"""시스템 경로: 헬스 체크, 업무 시계(N25), 시연 시계 변경(N26)."""

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from starlette.concurrency import run_in_threadpool

from app import database
from app.auth import CurrentUser, require_admin
from app.config import settings
from app.core import clock
from app.core.audit import write_audit
from app.core.errors import ApiError
from app.core.schemas import ClockIn
from app.core.schemas_out import ClockOut, HealthOut

router = APIRouter()


def _check_database() -> bool:
    try:
        with database.new_session() as db:
            db.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


@router.get("/api/system/health", response_model=HealthOut)
async def health():
    """명세 §10.1의 12번."""
    if await run_in_threadpool(_check_database):
        return {"status": "ok"}
    return JSONResponse(status_code=503, content={"status": "unavailable"})


def _clock_out() -> dict:
    now = clock.business_now()
    return {
        "business_now": now,
        "business_today": now.date(),
        "demo_mode": bool(settings.demo_mode),
        "demo_auto_login": database.demo_active(),
    }


@router.get("/api/system/clock", response_model=ClockOut)
async def get_clock():
    """N25."""
    return _clock_out()


def _set_clock(admin: CurrentUser, body: ClockIn) -> dict:
    if not settings.demo_mode:
        raise ApiError(404, "NOT_FOUND")
    if body.business_now.tzinfo is None:
        raise ApiError(422, "VALIDATION_ERROR", message="시간대(+09:00)가 필요합니다")
    clock.set_business_now(body.business_now)
    with database.new_session() as db, db.begin():
        write_audit(
            db,
            actor_user_id=admin.user_id,
            actor_role="ADMIN",
            action_type="DEMO_CLOCK_CHANGED",
            target_table=None,
            target_id=None,
            summary=clock.business_now().strftime("%Y-%m-%dT%H:%M"),
        )
    return _clock_out()


@router.put("/api/admin/demo/clock", response_model=ClockOut)
async def put_demo_clock(body: ClockIn, admin: CurrentUser = Depends(require_admin)):
    """N26."""
    return await run_in_threadpool(_set_clock, admin, body)
