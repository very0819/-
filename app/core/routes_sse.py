"""SSE 스트림 경로. 명세 §3.5, §10.1의 11번."""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from app import sse
from app.auth import CurrentUser, require_admin, require_beneficiary, require_household

router = APIRouter()

_HEADERS = {"Cache-Control": "no-store", "X-Accel-Buffering": "no", "Connection": "keep-alive"}


@router.get("/api/sse/admin")
async def sse_admin(request: Request, admin: CurrentUser = Depends(require_admin)):
    """관제 이벤트 스트림."""
    generator = sse.stream("admin", admin.exp, request.is_disconnected)
    return StreamingResponse(generator, media_type="text/event-stream", headers=_HEADERS)


@router.get("/api/sse/app/{household_id}")
async def sse_app(household_id: int, request: Request, user: CurrentUser = Depends(require_beneficiary)):
    """본인 가구 이벤트 스트림."""
    require_household(user, household_id)
    generator = sse.stream(f"household:{household_id}", user.exp, request.is_disconnected)
    return StreamingResponse(generator, media_type="text/event-stream", headers=_HEADERS)
