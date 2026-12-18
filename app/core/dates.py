"""날짜 범위, 배송일, 마감, 운영일, 배식 시간, 정보 상태. 명세 §7.2, §8.1~§8.4, §8.18."""

from datetime import date, datetime, time, timedelta

from app.core import clock
from app.core import settings as business
from app.core.errors import ApiError


def build_dates(request_type: str, start_date: date, end_date: date, repeat_days: list[int], today: date) -> list[date]:
    """회차를 만들 날짜 목록. 검사 순서는 I-05(형식 → 반복 요일 → 지난 날짜 → 범위 밖 → 해당 날짜 없음)."""
    if request_type == "ONCE":
        if start_date != end_date:
            raise ApiError(422, "VALIDATION_ERROR", message="단건 신청은 시작일과 종료일이 같아야 합니다")
        if repeat_days:
            raise ApiError(422, "INVALID_REPEAT_DAYS")
        if start_date < today:
            raise ApiError(422, "PAST_DATE")
        if start_date > today + timedelta(days=business.ONCE_RANGE_DAYS):
            raise ApiError(422, "OUT_OF_RANGE")
        return [start_date]
    if start_date > end_date:
        raise ApiError(422, "VALIDATION_ERROR", message="시작일이 종료일보다 늦습니다")
    invalid_days = (
        not repeat_days
        or len(set(repeat_days)) != len(repeat_days)
        or any(day < 1 or day > 7 for day in repeat_days)
    )
    if invalid_days:
        raise ApiError(422, "INVALID_REPEAT_DAYS")
    if start_date < today or end_date < today:
        raise ApiError(422, "PAST_DATE")
    last_allowed = today + timedelta(days=business.RECURRING_RANGE_DAYS)
    if start_date > last_allowed or end_date > last_allowed:
        raise ApiError(422, "OUT_OF_RANGE")
    dates = []
    cursor = start_date
    while cursor <= end_date:
        if cursor.isoweekday() in repeat_days:
            dates.append(cursor)
        cursor += timedelta(days=1)
    if not dates:
        raise ApiError(422, "NO_MATCHING_DATES")
    return dates


def delivery_date(service_date: date) -> date:
    """도시락 배송일. 근무일이면 같은 날, 아니면 앞의 가장 가까운 근무일. 명세 §8.3."""
    if clock.is_work_day(service_date):
        return service_date
    return clock.prev_work_day(service_date)


def _at(day: date, moment: time) -> datetime:
    return datetime.combine(day, moment, tzinfo=clock.KST)


def operating_days(institution) -> tuple[int, ...]:
    days = institution["operating_days"]
    if days is None:
        return business.DEFAULT_OPERATING_DAYS
    return tuple(days)


def is_operating_day(institution, day: date) -> bool:
    """운영 요일이고 공휴일이 아닌 날. 명세 §8.2."""
    return day.isoweekday() in operating_days(institution) and not clock.is_holiday(day)


def meal_window(institution) -> tuple[time, time]:
    default_start, default_end = business.DEFAULT_MEAL_WINDOW[institution["meal_slot"]]
    start = institution["meal_start"] or default_start
    end = institution["meal_end"] or default_end
    return start, end


def apply_deadline(service_type: str, institution, service_date: date) -> datetime | None:
    """신청 마감. 명세 §8.4."""
    if service_type == "LUNCHBOX":
        override = institution["apply_deadline_override"] if institution is not None else None
        day = delivery_date(service_date) - timedelta(days=1)
        return _at(day, override or business.LUNCHBOX_DEADLINE_TIME)
    if service_type == "FREE_MEAL":
        override = institution["apply_deadline_override"]
        start, _ = meal_window(institution)
        return _at(service_date, override or start)
    return None


def cancel_deadline(service_type: str, institution, service_date: date) -> datetime | None:
    """수혜자 취소 마감. 명세 §8.4."""
    if service_type == "LUNCHBOX":
        override = institution["cancel_deadline_override"] if institution is not None else None
        day = delivery_date(service_date) - timedelta(days=1)
        return _at(day, override or business.LUNCHBOX_DEADLINE_TIME)
    if service_type == "FREE_MEAL":
        override = institution["cancel_deadline_override"]
        day = service_date - timedelta(days=1)
        return _at(day, override or business.FREE_MEAL_CANCEL_TIME)
    return None


def base_date(service_type: str, service_date: date) -> date:
    """만료 판단의 기준일. LUNCHBOX는 배송일."""
    if service_type == "LUNCHBOX":
        return delivery_date(service_date)
    return service_date


def display_status(row, today: date, now: datetime, meal_end: time | None = None) -> str:
    """저장 상태에 계산 상태(EXPIRED, ATTENDANCE_UNCONFIRMED)를 반영한다. 명세 §7.2."""
    status = row["status"]
    if status == "PENDING" and base_date(row["service_type"], row["service_date"]) < today:
        return "EXPIRED"
    if (
        status == "CONFIRMED"
        and row["service_type"] == "FREE_MEAL"
        and row["service_date"] == today
        and meal_end is not None
    ):
        limit = _at(today, meal_end) + timedelta(minutes=business.MEAL_CHECK_GRACE_MINUTES)
        if now > limit:
            return "ATTENDANCE_UNCONFIRMED"
    return status


def operating_days_info(institution) -> str:
    if institution["operating_days"] is None or institution["data_source"] == "SEOUL_RULE":
        return "DEFAULT"
    return "CONFIRMED"


def meal_window_info(institution) -> str:
    missing = institution["meal_start"] is None or institution["meal_end"] is None
    if missing or institution["data_source"] == "SEOUL_RULE":
        return "DEFAULT"
    return "CONFIRMED"


def capacity_info(institution) -> str:
    if institution["capacity_per_slot"] is None:
        return "UNKNOWN"
    return "CONFIRMED"


def apply_deadline_info(institution) -> str:
    if institution is not None and institution["apply_deadline_override"] is not None:
        return "CONFIRMED"
    return "DEFAULT"


def cancel_deadline_info(institution) -> str:
    if institution is not None and institution["cancel_deadline_override"] is not None:
        return "CONFIRMED"
    return "DEFAULT"


def urgent_cutoff_time(institution) -> time | None:
    from app.config import settings

    if institution is not None and institution["urgent_cutoff_override"] is not None:
        return institution["urgent_cutoff_override"]
    return settings.urgent_lunchbox_cutoff


def urgent_cutoff_info(institution) -> str:
    if urgent_cutoff_time(institution) is not None:
        return "CONFIRMED"
    return "UNKNOWN"
