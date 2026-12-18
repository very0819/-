"""일정 집계, 필요 끼니, 식사 확인. 명세 §8.13, §8.14, N20~N23."""

from datetime import date, datetime, timedelta

from sqlalchemy import text

from app import sse
from app.core import clock, dates, risk
from app.core import settings as business
from app.core.audit import write_audit
from app.core.errors import ApiError
from app.core.locks import lock_household
from app.core.requests import schedule_out

OCCUPIED_STATUSES = ("CONFIRMED", "ATTENDED")
SLOT_STATUSES = ("PENDING", "CONFIRMED", "ATTENDED", "PLANNED")


def default_need(meal_slot: str) -> str:
    """필요 끼니 기본값: 아침 SELF, 점심·저녁 NEED. 명세 §8.14."""
    if meal_slot == "BREAKFAST":
        return "SELF"
    return "NEED"


def load_need_overrides(db, household_ids: list[int]) -> dict[int, dict[tuple[int, str], str]]:
    rows = db.execute(
        text(
            """
            SELECT household_id, weekday, meal_slot, need FROM household_meal_needs
            WHERE household_id = ANY(CAST(:household_ids AS BIGINT[]))
            """
        ),
        {"household_ids": list(household_ids)},
    ).all()
    overrides: dict[int, dict[tuple[int, str], str]] = {}
    for household_id, weekday, meal_slot, need in rows:
        overrides.setdefault(household_id, {})[(weekday, meal_slot)] = need
    return overrides


def _institution_view(row) -> dict | None:
    if row["institution_id"] is None:
        return None
    return {
        "institution_id": row["institution_id"],
        "name": row["institution_name"],
        "meal_slot": row["inst_meal_slot"],
        "meal_start": row["meal_start"],
        "meal_end": row["meal_end"],
        "apply_deadline_override": row["apply_deadline_override"],
        "cancel_deadline_override": row["cancel_deadline_override"],
    }


def get_support_schedules(db, household_ids: list[int], start_date: date, end_date: date) -> dict[int, dict]:
    """여러 가구의 날짜·끼니 일정을 한 번에 집계한다. 지원이 없는 날짜도 날짜 행을 만든다."""
    if not household_ids:
        return {}
    today = clock.business_today()
    now = clock.business_now()
    overrides = load_need_overrides(db, household_ids)
    schedule_rows = (
        db.execute(
            text(
                """
                SELECT s.schedule_id, s.household_id, s.service_type, s.institution_id, s.service_date, s.meal_slot,
                       s.status, s.is_urgent,
                       i.name AS institution_name, i.meal_slot AS inst_meal_slot, i.meal_start, i.meal_end,
                       i.apply_deadline_override, i.cancel_deadline_override
                FROM support_schedules s
                LEFT JOIN institutions i ON i.institution_id = s.institution_id
                WHERE s.household_id = ANY(CAST(:household_ids AS BIGINT[]))
                  AND s.service_date BETWEEN :start_date AND :end_date
                  AND s.status IN ('PENDING', 'CONFIRMED', 'ATTENDED', 'PLANNED')
                ORDER BY s.service_date, s.schedule_id
                """
            ),
            {"household_ids": list(household_ids), "start_date": start_date, "end_date": end_date},
        )
        .mappings()
        .all()
    )
    grouped: dict[tuple[int, date, str], list] = {}
    for row in schedule_rows:
        grouped.setdefault((row["household_id"], row["service_date"], row["meal_slot"]), []).append(row)
    day_count = (end_date - start_date).days + 1
    result = {}
    for household_id in household_ids:
        household_overrides = overrides.get(household_id, {})
        days = []
        for offset in range(day_count):
            day = start_date + timedelta(days=offset)
            slots = []
            for meal_slot in business.SLOTS:
                need = household_overrides.get((day.isoweekday(), meal_slot), default_need(meal_slot))
                slots.append(_build_slot(grouped.get((household_id, day, meal_slot), []), meal_slot, need, today, now))
            days.append(_day_summary(day, slots))
        result[household_id] = {
            "household_id": household_id,
            "start_date": start_date,
            "end_date": end_date,
            "denominator": len(business.SLOTS) * day_count,
            "days": days,
        }
    return result


def get_support_schedule(db, household_id: int, start_date: date, end_date: date) -> dict:
    """공용 함수: 홈, 관제, AI가 함께 쓴다. 명세 §8.14."""
    return get_support_schedules(db, [household_id], start_date, end_date)[household_id]


def _empty_slot_detail() -> dict:
    return {
        "schedule_id": None,
        "service_type": None,
        "institution_name": None,
        "status": None,
        "display_status": None,
        "delivery_date": None,
        "is_urgent": None,
        "can_cancel": None,
        "cancel_deadline": None,
        "deadline_info": None,
    }


def _slot_detail(row, today: date, now: datetime) -> dict:
    institution = _institution_view(row)
    out = schedule_out(row, institution, today, now)
    institution_name = None
    if row["service_type"] != "MEAL_CARD" and institution is not None:
        institution_name = institution["name"]
    return {
        "schedule_id": out["schedule_id"],
        "service_type": row["service_type"],
        "institution_name": institution_name,
        "status": out["status"],
        "display_status": out["display_status"],
        "delivery_date": out["delivery_date"],
        "is_urgent": row["is_urgent"],
        "can_cancel": out["can_cancel"],
        "cancel_deadline": out["cancel_deadline"],
        "deadline_info": out["deadline_info"],
    }


def _build_slot(rows: list, meal_slot: str, need: str, today: date, now: datetime) -> dict:
    """칸 상태는 위에서부터 먼저 해당하는 것. 명세 §8.14, I-38."""
    slot = {"meal_slot": meal_slot, "need": need, "slot_state": "GAP", "source": None}
    slot.update(_empty_slot_detail())
    occupied = [row for row in rows if row["status"] in OCCUPIED_STATUSES]
    if occupied:
        slot["slot_state"] = "COVERED_SERVICE"
        slot["source"] = "SERVICE"
        slot.update(_slot_detail(occupied[0], today, now))
        return slot
    if need == "SELF":
        slot["slot_state"] = "COVERED_SELF"
        slot["source"] = "SELF"
        return slot
    pending = [
        row
        for row in rows
        if row["status"] == "PENDING" and dates.base_date(row["service_type"], row["service_date"]) >= today
    ]
    if pending:
        slot["slot_state"] = "PENDING"
        slot.update(_slot_detail(pending[0], today, now))
        return slot
    planned = [row for row in rows if row["status"] == "PLANNED"]
    if planned:
        slot["slot_state"] = "PLANNED"
        slot.update(_slot_detail(planned[0], today, now))
    return slot


def _day_summary(day: date, slots: list[dict]) -> dict:
    states = [slot["slot_state"] for slot in slots]
    pending = states.count("PENDING")
    planned = states.count("PLANNED")
    gap = states.count("GAP")
    return {
        "date": day,
        "covered": states.count("COVERED_SERVICE") + states.count("COVERED_SELF"),
        "shortage": pending + planned + gap,
        "planned": planned,
        "pending": pending,
        "slots": slots,
    }


def resolve_range(start_date: date | None, end_date: date | None, default_days: int) -> tuple[date, date]:
    """N9·N10(기본 7일)·N29·N30(기본 14일)의 범위. I-44, I-47. 14일 초과·역순은 422 INVALID_RANGE."""
    today = clock.business_today()
    if start_date is None and end_date is None:
        start, end = today, today + timedelta(days=default_days - 1)
    elif end_date is None:
        start, end = start_date, start_date + timedelta(days=default_days - 1)
    elif start_date is None:
        start, end = today, end_date
    else:
        start, end = start_date, end_date
    if end < start or (end - start).days + 1 > business.SCHEDULE_QUERY_MAX_DAYS:
        raise ApiError(422, "INVALID_RANGE")
    return start, end


def get_meal_needs(db, household_id: int) -> dict:
    """N22. 행이 없으면 기본값이고 is_default=true."""
    exists = db.execute(
        text("SELECT 1 FROM households WHERE household_id = :household_id"), {"household_id": household_id}
    ).first()
    if exists is None:
        raise ApiError(404, "NOT_FOUND")
    overrides = load_need_overrides(db, [household_id]).get(household_id, {})
    grid = {}
    for weekday in range(1, 8):
        grid[str(weekday)] = {
            meal_slot: overrides.get((weekday, meal_slot), default_need(meal_slot)) for meal_slot in business.SLOTS
        }
    return {"household_id": household_id, "is_default": not overrides, "grid": grid}


def set_meal_needs(admin, household_id: int, grid: dict) -> tuple[dict, list]:
    """N23. 21칸이 모두 있어야 한다. 바뀐 칸만 감사 요약에 코드로 남긴다."""
    cells = []
    for weekday in range(1, 8):
        day_grid = grid.get(str(weekday))
        if not isinstance(day_grid, dict):
            raise ApiError(422, "VALIDATION_ERROR", message="21칸이 모두 필요합니다")
        for meal_slot in business.SLOTS:
            need = day_grid.get(meal_slot)
            if need not in ("NEED", "SELF"):
                raise ApiError(422, "VALIDATION_ERROR", message="21칸이 모두 필요합니다")
            cells.append((weekday, meal_slot, need))
    from app import database

    with database.new_session() as db, db.begin():
        if not lock_household(db, household_id):
            raise ApiError(404, "NOT_FOUND")
        before = get_meal_needs(db, household_id)["grid"]
        changed = [
            f"{weekday}:{meal_slot}:{need}"
            for weekday, meal_slot, need in cells
            if before[str(weekday)][meal_slot] != need
        ]
        db.execute(
            text("DELETE FROM household_meal_needs WHERE household_id = :household_id"),
            {"household_id": household_id},
        )
        for weekday, meal_slot, need in cells:
            db.execute(
                text(
                    """
                    INSERT INTO household_meal_needs (household_id, weekday, meal_slot, need)
                    VALUES (:household_id, :weekday, :meal_slot, :need)
                    """
                ),
                {"household_id": household_id, "weekday": weekday, "meal_slot": meal_slot, "need": need},
            )
        write_audit(
            db,
            actor_user_id=admin.user_id,
            actor_role="ADMIN",
            action_type="MEAL_NEED_CHANGED",
            target_table="households",
            target_id=household_id,
            summary=",".join(changed),
        )
        result = get_meal_needs(db, household_id)
    return result, []


def _meal_check_candidates(db, today: date, now: datetime) -> list[dict]:
    """(A) 출석 미확인, (B) 담당자가 취소한 긴급 도시락. 명세 §8.13."""
    rows = (
        db.execute(
            text(
                """
                SELECT s.schedule_id, s.household_id, s.service_type, s.service_date, s.meal_slot, s.check_attempts,
                       s.status, s.is_urgent, i.name AS institution_name, i.meal_slot AS inst_meal_slot,
                       i.meal_start, i.meal_end, h.masked_name, h.dong_name, h.has_contact_person, h.sos_active,
                       CASE WHEN s.status = 'CONFIRMED' THEN 'ATTENDANCE_MISSING' ELSE 'URGENT_CANCELLED' END AS reason
                FROM support_schedules s
                JOIN households h ON h.household_id = s.household_id
                LEFT JOIN institutions i ON i.institution_id = s.institution_id
                WHERE s.service_date = :today
                  AND (s.check_outcome IS NULL OR s.check_outcome = 'NO_CONTACT')
                  AND (
                      (s.service_type = 'FREE_MEAL' AND s.status = 'CONFIRMED'
                       AND NOT EXISTS (
                           SELECT 1 FROM meal_logs m
                           WHERE m.household_id = s.household_id AND m.log_type = 'CHECK' AND m.check_status = 'GOOD'
                             AND (m.created_at AT TIME ZONE 'Asia/Seoul')::date = :today))
                      OR
                      (s.is_urgent = TRUE AND s.status = 'CANCELLED'
                       AND EXISTS (SELECT 1 FROM users cu WHERE cu.user_id = s.cancelled_by AND cu.role = 'ADMIN'))
                  )
                ORDER BY s.schedule_id
                """
            ),
            {"today": today},
        )
        .mappings()
        .all()
    )
    candidates = []
    for row in rows:
        window_source = {
            "meal_slot": row["inst_meal_slot"] or business.LUNCHBOX_DEFAULT_MEAL_SLOT,
            "meal_start": row["meal_start"],
            "meal_end": row["meal_end"],
        }
        meal_end = dates.meal_window(window_source)[1]
        if row["reason"] == "ATTENDANCE_MISSING":
            status_row = {
                "status": row["status"],
                "service_type": row["service_type"],
                "service_date": row["service_date"],
            }
            if dates.display_status(status_row, today, now, meal_end) != "ATTENDANCE_UNCONFIRMED":
                continue
        candidate = dict(row)
        candidate["meal_end"] = meal_end
        candidates.append(candidate)
    return candidates


def list_meal_checks(db) -> list[dict]:
    """N20. 정렬: SOS 먼저 → 연락인 없는 가구 먼저 → today_risk 높은 순(null 맨 뒤) → household_id."""
    today = clock.business_today()
    now = clock.business_now()
    candidates = _meal_check_candidates(db, today, now)
    household_ids = sorted({candidate["household_id"] for candidate in candidates})
    inputs = risk.fetch_risk_inputs(db, household_ids)
    schedules = get_support_schedules(db, household_ids, today, today + timedelta(days=business.AI_WINDOW_DAYS - 1))
    values = {
        household_id: risk.today_values(inputs.get(household_id), schedules[household_id]["days"], today)
        for household_id in household_ids
    }
    items = []
    for candidate in candidates:
        value = values[candidate["household_id"]]
        items.append(
            {
                "schedule_id": candidate["schedule_id"],
                "household_id": candidate["household_id"],
                "masked_name": candidate["masked_name"],
                "dong_name": candidate["dong_name"],
                "reason": candidate["reason"],
                "institution_name": candidate["institution_name"],
                "meal_slot": candidate["meal_slot"],
                "meal_end": candidate["meal_end"],
                "has_contact_person": candidate["has_contact_person"],
                "sos_active": candidate["sos_active"],
                "today_risk": value["today_risk"],
                "risk_band": value["risk_band"],
                "check_attempts": candidate["check_attempts"],
            }
        )

    def sort_key(item: dict):
        risk_missing = item["today_risk"] is None
        return (
            0 if item["sos_active"] else 1,
            0 if not item["has_contact_person"] else 1,
            1 if risk_missing else 0,
            -(item["today_risk"] or 0),
            item["household_id"],
            item["schedule_id"],
        )

    items.sort(key=sort_key)
    return items


def record_meal_check_result(admin, schedule_id: int, outcome: str) -> tuple[dict, list]:
    """N21 결과 입력. 명세 §8.13, I-21."""
    from app import database

    today = clock.business_today()
    now = clock.business_now()
    events: list = []
    with database.new_session() as db, db.begin():
        found = (
            db.execute(
                text("SELECT household_id FROM support_schedules WHERE schedule_id = :schedule_id"),
                {"schedule_id": schedule_id},
            )
            .mappings()
            .first()
        )
        if found is None:
            raise ApiError(404, "NOT_FOUND")
        household_id = found["household_id"]
        lock_household(db, household_id)
        row = (
            db.execute(
                text("SELECT * FROM support_schedules WHERE schedule_id = :schedule_id"),
                {"schedule_id": schedule_id},
            )
            .mappings()
            .first()
        )
        if row["check_outcome"] in ("ATE", "NOT_EATEN"):
            if row["check_outcome"] == outcome:
                return _meal_check_result(row, False), []
            raise ApiError(409, "INVALID_STATE_TRANSITION")
        listed = [item for item in _meal_check_candidates(db, today, now) if item["schedule_id"] == schedule_id]
        if not listed:
            raise ApiError(409, "INVALID_STATE_TRANSITION")
        reason = listed[0]["reason"]
        new_status = row["status"]
        if outcome == "NO_CONTACT":
            attempts = row["check_attempts"] + 1
            db.execute(
                text(
                    """
                    UPDATE support_schedules
                    SET check_outcome = 'NO_CONTACT', check_attempts = :attempts, updated_at = CURRENT_TIMESTAMP
                    WHERE schedule_id = :schedule_id
                    """
                ),
                {"attempts": attempts, "schedule_id": schedule_id},
            )
            summary = f"NO_CONTACT:{attempts}"
            action_type = "MEAL_CHECK_ATTEMPT"
        else:
            if reason == "ATTENDANCE_MISSING":
                new_status = "NO_SHOW"
            db.execute(
                text(
                    """
                    UPDATE support_schedules
                    SET check_outcome = :outcome, check_resolved_at = :resolved_at, status = :status,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE schedule_id = :schedule_id
                    """
                ),
                {"outcome": outcome, "resolved_at": now, "status": new_status, "schedule_id": schedule_id},
            )
            summary = outcome
            action_type = "MEAL_CHECK_RESOLVED"
        write_audit(
            db,
            actor_user_id=admin.user_id,
            actor_role="ADMIN",
            action_type=action_type,
            target_table="support_schedules",
            target_id=schedule_id,
            summary=summary,
        )
        updated = (
            db.execute(
                text("SELECT * FROM support_schedules WHERE schedule_id = :schedule_id"),
                {"schedule_id": schedule_id},
            )
            .mappings()
            .first()
        )
        still_listed = outcome == "NO_CONTACT"
        change = "CANCELLED" if updated["status"] == "CANCELLED" else "NO_SHOW"
        events = sse.schedule_changed(
            household_id, updated["support_request_id"], [schedule_id], row["service_date"], row["service_date"], change
        )
    return _meal_check_result(updated, still_listed), events


def _meal_check_result(row, in_list: bool) -> dict:
    return {
        "schedule_id": row["schedule_id"],
        "status": row["status"],
        "check_outcome": row["check_outcome"],
        "check_attempts": row["check_attempts"],
        "in_list": in_list,
    }


def meal_check_household_ids(db) -> set[int]:
    """식사 확인 필요 목록에 있는 가구. 관제 행의 meal_check_needed."""
    today = clock.business_today()
    now = clock.business_now()
    return {candidate["household_id"] for candidate in _meal_check_candidates(db, today, now)}
