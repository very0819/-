"""기관 링크 경로(N16~N18). 기관 계정은 없고 링크 토큰만 쓴다."""

from fastapi import APIRouter, Response
from starlette.concurrency import run_in_threadpool

from app.core import links
from app.core.schemas import CapacityIn
from app.core.schemas_out import DisplayPageOut, ManageOut

router = APIRouter()


@router.get("/api/inst/display/{token}", response_model=DisplayPageOut)
async def display(token: str, response: Response):
    """N16."""
    response.headers["Cache-Control"] = "no-store"
    return await run_in_threadpool(links.display_page, token)


@router.get("/api/inst/manage/{token}", response_model=ManageOut)
async def manage(token: str, response: Response):
    """N17."""
    response.headers["Cache-Control"] = "no-store"
    return await run_in_threadpool(links.manage_view, token)


@router.put("/api/inst/manage/{token}/capacity", response_model=ManageOut)
async def capacity(token: str, body: CapacityIn, response: Response):
    """N18. 정원은 0 이상의 정수 또는 null."""
    response.headers["Cache-Control"] = "no-store"
    if body.capacity_per_slot is not None and body.capacity_per_slot < 0:
        from app.core.errors import ApiError

        raise ApiError(422, "VALIDATION_ERROR", message="정원은 0 이상이어야 합니다")
    return await run_in_threadpool(links.set_capacity, token, body.capacity_per_slot)
