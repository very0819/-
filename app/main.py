"""앱 생성, lifespan, 미들웨어, CORS, 예외 처리기, 라우터 등록, 웹 파일(STEP 10). 명세 §3."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool

from app import database, demo_bootstrap
from app.config import settings
from app.core import risk, routes_admin, routes_app, routes_auth, routes_inst, routes_sse, routes_system
from app.core.errors import register_handlers

logger = logging.getLogger("app.main")

WEB_DIR = Path(__file__).resolve().parent / "web"
LOCAL_HOSTS = ("127.0.0.1", "::1")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """시작 때 엔진을 만들고(이미 있으면 그대로) 위험 모델을 읽고, 시연 자동 준비를 한다."""
    if not database.is_configured():
        database.configure_engine(settings.database_url, require_ssl=settings.database_require_ssl)
    if risk.initialize_risk_model is not None:
        if not risk.initialize_risk_model():
            logger.warning("risk model not loaded: adult baseline will be null")
    if settings.demo_mode and settings.demo_auto_seed:
        await run_in_threadpool(demo_bootstrap.start_demo)
    yield


app = FastAPI(title="든든한끼 코어 백엔드", lifespan=lifespan)


@app.middleware("http")
async def local_only_in_demo_schema(request: Request, call_next):
    """시연 스키마를 쓰는 동안은 이 PC(127.0.0.1, ::1)에서 온 요청만 받는다. v5.3 V11."""
    if database.demo_active():
        host = request.client.host if request.client is not None else None
        if host not in LOCAL_HOSTS:
            return JSONResponse(status_code=403, content={"detail": {"code": "FORBIDDEN"}})
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.frontend_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
)

register_handlers(app)

app.include_router(routes_system.router)
app.include_router(routes_auth.router)
app.include_router(routes_admin.router)
app.include_router(routes_app.router)
app.include_router(routes_inst.router)
app.include_router(routes_sse.router)


def _index_file() -> Path | None:
    index = WEB_DIR / "index.html"
    return index if index.is_file() else None


@app.get("/", include_in_schema=False)
async def web_index():
    """app/web/index.html이 있을 때만 프론트를 같은 주소에서 준다. v5.3 V12."""
    index = _index_file()
    if index is None:
        return JSONResponse(status_code=404, content={"detail": {"code": "NOT_FOUND"}})
    return FileResponse(index, headers={"Cache-Control": "no-store"})


@app.get("/inst/{page_path:path}", include_in_schema=False)
async def web_inst_page(page_path: str):
    """기관 표시·관리 화면 경로(/inst/display/{token})도 같은 index.html이 맡는다."""
    index = _index_file()
    if index is None:
        return JSONResponse(status_code=404, content={"detail": {"code": "NOT_FOUND"}})
    return FileResponse(index, headers={"Cache-Control": "no-store"})


@app.get("/assets/{asset_path:path}", include_in_schema=False)
async def web_asset(asset_path: str):
    assets_dir = (WEB_DIR / "assets").resolve()
    target = (assets_dir / asset_path).resolve()
    if assets_dir not in target.parents or not target.is_file():
        return JSONResponse(status_code=404, content={"detail": {"code": "NOT_FOUND"}})
    return FileResponse(target)
