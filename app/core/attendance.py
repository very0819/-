"""출석 인증번호와 출석 처리(N19). 명세 §8.12."""

import hashlib
import hmac
import re
import threading
from datetime import date

from sqlalchemy import text

from app import database, sse
from app.config import settings
from app.core import approvals, clock, dates, institutions
from app.core import settings as business
from app.core.audit import write_audit
from app.core.errors import ApiError
from app.core.locks import lock_household

_attempt_lock = threading.Lock()
_wrong_attempts: dict[tuple[int, int, date], int] = {}


def reset_attempts() -> None:
    with _attempt_lock:
        _wrong_attempts.clear()


def attendance_code(institution_id: int, day: date) -> str:
    """기관·날짜마다 다른 4자리 인증번호. 저장하지 않는다."""
    digest = hmac.new(
        settings.attendance_code_secret.encode(),
        f"{institution_id}|{day.isoformat()}".encode(),
        hashlib.sha256,
    ).digest()
    number = int.from_bytes(digest[:4], "big") % (10**business.ATTENDANCE_CODE_DIGITS)
    return str(number).zfill(business.ATTENDANCE_CODE_DIGITS)


def _wrong_count(key: tuple) -> int:
    with _attempt_lock:
        return _wrong_attempts.get(key, 0)


def _add_wrong(key: tuple) -> None:
    with _attempt_lock:
        _wrong_attempts[key] = _wrong_attempts.get(key, 0) + 1


def record_attendance(user, institution_id: int, code: str) -> tuple[dict, list]:
    """N19 출석. 처리 순서는 명세 §8.12를 따른다."""
    if not re.fullmatch(r"\d{%d}" % business.ATTENDANCE_CODE_DIGITS, code or ""):
        raise ApiError(422, "INVALID_CODE_FORMAT")
    today = clock.business_today()
    now = clock.business_now()
    with database.new_session() as db, db.begin():
        institution = institutions.get_institution(db, institution_id)
        if institution is None or institution["service_type"] != "FREE_MEAL":
            raise ApiError(404, "NOT_FOUND")
        attempt_key = (user.user_id, institution_id, today)
        if _wrong_count(attempt_key) >= business.ATTENDANCE_MAX_WRONG:
            raise ApiError(429, "TOO_MANY_ATTEMPTS")
        if not dates.is_operating_day(institution, today):
            raise ApiError(409, "NOT_OPERATING_DAY")
        window_start, window_end = dates.meal_window(institution)
        if not (window_start <= now.timetz().replace(tzinfo=None) <= window_end):
            raise ApiError(409, "ATTENDANCE_WINDOW_CLOSED")
        if not hmac.compare_digest(code, attendance_code(institution_id, today)):
            _add_wrong(attempt_key)
            raise ApiError(409, "INVALID_CODE")
        household_id = user.household_id
        lock_household(db, household_id)
        meal_slot = institution["meal_slot"]
        occupied = (
            db.execute(
                text(
                    """
                    SELECT schedule_id, service_type, status, institution_id, is_walkin, support_request_id
                    FROM support_schedules
                    WHERE household_id = :household_id AND service_date = :today AND meal_slot = :meal_slot
                      AND status IN ('CONFIRMED', 'ATTENDED')
                    """
                ),
                {"household_id": household_id, "today": today, "meal_slot": meal_slot},
            )
            .mappings()
            .first()
        )
        superseded: list[dict] = []
        if occupied is not None:
            same_institution = occupied["service_type"] == "FREE_MEAL" and occupied["institution_id"] == institution_id
            if not same_institution:
                from app.core.requests import existing_out, find_occupied

                existing = find_occupied(db, household_id, today, meal_slot)
                raise ApiError(409, "SLOT_ALREADY_COVERED", existing=existing_out(existing))
            if occupied["status"] == "ATTENDED":
                return _result(occupied["schedule_id"], True, occupied["is_walkin"], institution), []
            db.execute(
                text(
                    """
                    UPDATE support_schedules SET status = 'ATTENDED', attended_at = :now, updated_at = CURRENT_TIMESTAMP
                    WHERE schedule_id = :schedule_id
                    """
                ),
                {"now": now, "schedule_id": occupied["schedule_id"]},
            )
            schedule_id = occupied["schedule_id"]
            walkin = False
            request_id = occupied["support_request_id"]
        else:
            schedule_id = db.execute(
                text(
                    """
                    INSERT INTO support_schedules (
                        household_id, service_type, institution_id, service_date, meal_slot, status, is_walkin,
                        attended_at
                    ) VALUES (
                        :household_id, 'FREE_MEAL', :institution_id, :today, :meal_slot, 'ATTENDED', TRUE, :now
                    ) RETURNING schedule_id
                    """
                ),
                {"household_id": household_id, "institution_id": institution_id, "today": today,
                 "meal_slot": meal_slot, "now": now},
            ).scalar_one()
            superseded = approvals.supersede_plans(db, household_id, [(today, meal_slot)])
            walkin = True
            request_id = None
        write_audit(
            db,
            actor_user_id=user.user_id,
            actor_role="BENEFICIARY",
            action_type="ATTENDANCE_RECORDED",
            target_table="support_schedules",
            target_id=schedule_id,
            summary=f"WALKIN={1 if walkin else 0}",
        )
    events = sse.schedule_changed(household_id, request_id, [schedule_id], today, today, "ATTENDED")
    events += approvals.superseded_events(household_id, request_id, superseded)
    return _result(schedule_id, False, walkin, institution), events


def _result(schedule_id: int, already: bool, is_walkin: bool, institution) -> dict:
    return {
        "schedule_id": schedule_id,
        "status": "ATTENDED",
        "already": already,
        "is_walkin": is_walkin,
        "meal_slot": institution["meal_slot"],
        "institution_name": institution["name"],
    }
