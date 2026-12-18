"""오류 응답. 명세 §10.0, 03_CONVENTIONS.md §4."""

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import InterfaceError, OperationalError


class ApiError(Exception):
    """업무 오류. {"detail": {...}} 모양으로 내보내고 값이 None인 칸은 넣지 않는다."""

    def __init__(
        self,
        status: int,
        code: str,
        *,
        message: str | None = None,
        reason: str | None = None,
        failed_dates: list | None = None,
        existing: dict | None = None,
    ):
        super().__init__(code)
        self.status = status
        self.code = code
        self.message = message
        self.reason = reason
        self.failed_dates = failed_dates
        self.existing = existing

    def detail(self) -> dict:
        body = {
            "code": self.code,
            "message": self.message,
            "reason": self.reason,
            "failed_dates": self.failed_dates,
            "existing": self.existing,
        }
        return {key: value for key, value in body.items() if value is not None}


async def api_error_handler(request: Request, error: ApiError) -> JSONResponse:
    return JSONResponse(status_code=error.status, content={"detail": error.detail()})


async def validation_error_handler(request: Request, error: RequestValidationError) -> JSONResponse:
    """Pydantic 오류 목록을 그대로 내보내지 않는다(비밀번호가 input으로 되돌아온다)."""
    return JSONResponse(
        status_code=422,
        content={"detail": {"code": "VALIDATION_ERROR", "message": "입력 형식 오류"}},
    )


async def db_unavailable_handler(request: Request, error: Exception) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": {"code": "DB_UNAVAILABLE"}})


def register_handlers(app) -> None:
    app.add_exception_handler(ApiError, api_error_handler)
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(OperationalError, db_unavailable_handler)
    app.add_exception_handler(InterfaceError, db_unavailable_handler)
