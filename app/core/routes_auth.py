"""인증 경로: 로그인, 토큰 갱신."""

from fastapi import APIRouter, Depends
from starlette.concurrency import run_in_threadpool

from app import auth
from app.core.schemas import LoginIn
from app.core.schemas_out import LoginOut

router = APIRouter()


@router.post("/api/auth/login", response_model=LoginOut)
async def login(body: LoginIn):
    """명세 §10.1의 1번."""
    return await run_in_threadpool(auth.login, body.login_id, body.password)


@router.post("/api/app/auth/refresh", response_model=LoginOut)
async def refresh(user: auth.CurrentUser = Depends(auth.require_beneficiary)):
    """명세 §10.1의 2번."""
    return await run_in_threadpool(auth.refresh, user)
