"""환경변수 → settings 객체. 값은 요청 때마다 settings.xxx로 읽는다."""

import os
from datetime import datetime, time

from dotenv import load_dotenv

load_dotenv(override=False)


def _text(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


def _flag(name: str, default: bool = False) -> bool:
    raw_value = os.environ.get(name)
    if raw_value is None:
        return default
    return raw_value.strip().lower() == "true"


def _required(name: str) -> str:
    value = _text(name)
    if not value:
        raise RuntimeError(f"필수 환경변수 없음: {name}")
    return value


def _origins() -> list[str]:
    configured = [item.strip() for item in _text("FRONTEND_ORIGINS").split(",") if item.strip()]
    always = ["http://localhost:3000", "http://localhost:5173"]
    return always + [item for item in configured if item not in always]


class Settings:
    """모듈 전역 설정. 테스트가 monkeypatch.setattr(settings, ...)로 바꿀 수 있다."""

    def __init__(self) -> None:
        self.database_url = _required("DATABASE_URL")
        self.database_require_ssl = _flag("DATABASE_REQUIRE_SSL", True)
        self.jwt_secret_key = _required("JWT_SECRET_KEY")
        self.jwt_algorithm = _text("JWT_ALGORITHM", "HS256") or "HS256"
        self.db_enc_key = _required("DB_ENC_KEY")
        self.ai_api_key = _text("AI_API_KEY") or None
        self.frontend_origins = _origins()
        self.attendance_code_secret = _required("ATTENDANCE_CODE_SECRET")
        self.beneficiary_token_ttl_days = int(_text("BENEFICIARY_TOKEN_TTL_DAYS", "30") or "30")
        self.admin_token_ttl_hours = int(_text("ADMIN_TOKEN_TTL_HOURS", "8") or "8")
        cutoff_text = _text("URGENT_LUNCHBOX_CUTOFF")
        self.urgent_lunchbox_cutoff: time | None = time.fromisoformat(cutoff_text) if cutoff_text else None
        self.demo_mode = _flag("DEMO_MODE", False)
        self.demo_now: datetime | None = None
        demo_now_text = _text("DEMO_NOW")
        if self.demo_mode and not demo_now_text:
            raise RuntimeError("필수 환경변수 없음: DEMO_NOW")
        if demo_now_text:
            parsed = datetime.fromisoformat(demo_now_text)
            if parsed.tzinfo is None:
                raise RuntimeError("DEMO_NOW에 시간대(+09:00)가 필요합니다")
            self.demo_now = parsed
        self.demo_auto_seed = _flag("DEMO_AUTO_SEED", False)


settings = Settings()
