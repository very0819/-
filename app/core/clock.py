"""업무 시계. 명세 §3.6, 03_CONVENTIONS.md §5. datetime.now()는 이 파일에서만 쓴다."""

import threading
import time as time_module
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import text

from app import database
from app.config import settings
from app.core import settings as business

KST = ZoneInfo(business.BUSINESS_TZ_NAME)

_state_lock = threading.Lock()
_base_now: datetime | None = None
_base_monotonic: float = 0.0
_holidays: set[date] | None = None


def _initial_now() -> datetime | None:
    if settings.demo_now is None:
        return None
    return settings.demo_now.astimezone(KST)


def reset_clock() -> None:
    """DEMO_NOW로 되돌린다."""
    global _base_now, _base_monotonic
    with _state_lock:
        _base_now = _initial_now()
        _base_monotonic = time_module.monotonic()


def set_business_now(moment: datetime) -> None:
    """N26, 테스트. 기준 시각과 그때의 monotonic을 함께 저장한다."""
    global _base_now, _base_monotonic
    with _state_lock:
        _base_now = moment.astimezone(KST)
        _base_monotonic = time_module.monotonic()


def business_now() -> datetime:
    if not settings.demo_mode:
        return datetime.now(KST)
    with _state_lock:
        base_now = _base_now
        base_monotonic = _base_monotonic
    if base_now is None:
        return datetime.now(KST)
    return base_now + timedelta(seconds=time_module.monotonic() - base_monotonic)


def business_today() -> date:
    return business_now().date()


def to_kst(moment: datetime | None) -> datetime | None:
    if moment is None:
        return None
    if moment.tzinfo is None:
        return moment.replace(tzinfo=KST)
    return moment.astimezone(KST)


def holiday_set() -> set[date]:
    """holidays 표 전체. 처음 한 번 짧은 세션으로 읽고 캐시한다."""
    global _holidays
    cached = _holidays
    if cached is not None:
        return cached
    with database.new_session() as db:
        rows = db.execute(text("SELECT holiday_date FROM holidays")).all()
    loaded = {row[0] for row in rows}
    _holidays = loaded
    return loaded


def clear_holiday_cache() -> None:
    global _holidays
    _holidays = None


def is_holiday(day: date) -> bool:
    return day in holiday_set()


def is_work_day(day: date) -> bool:
    return day.isoweekday() in business.WORK_DAYS and not is_holiday(day)


def is_work_hours(moment: datetime) -> bool:
    local = to_kst(moment)
    if not is_work_day(local.date()):
        return False
    return business.WORK_START <= local.time() < business.WORK_END


def prev_work_day(day: date) -> date:
    """day보다 앞의 가장 가까운 근무일."""
    candidate = day - timedelta(days=1)
    while not is_work_day(candidate):
        candidate -= timedelta(days=1)
    return candidate


reset_clock()
