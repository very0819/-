"""대기 목록·승인·거절·취소·supersede_plans. 명세 N3~N5, N7, N8, §8.5, I-12~I-15."""

from datetime import date

from sqlalchemy import text

from app import database, sse
from app.core import clock, dates, institutions
from app.core.audit import write_audit
from app.core.errors import ApiError
from app.core.locks import lock_household

TERMINAL_STATUSES = ("ATTENDED", "NO_SHOW", "CANCELLED", "REJECTED", "SUPERSEDED")


def supersede_plans(db, household_id: int, slots: list[tuple[date, str]]) -> list[dict]:
    """CONFIRMED·ATTENDED가 생긴 칸의 PLANNED를 같은 트랜잭션에서 SUPERSEDED로 바꾼다. 명세 §8.5 (d)."""
    if not slots:
        return []
    rows = (
        db.execute(
            text(
                """
                UPDATE support_schedules SET status = 'SUPERSEDED', updated_at = CURRENT_TIMESTAMP
                WHERE household_id = :household_id AND status = 'PLANNED'
                  AND (service_date, meal_slot) IN (
                      SELECT slot_date, slot_name
                      FROM unnest(
                          CAST(:slot_dates AS DATE[]),
                          CAST(:slot_names AS VARCHAR[])
                      ) AS t(slot_date, slot_name)
                  )
                RETURNING schedule_id, service_date, support_request_id
                """
            ),
            {
                "household_id": household_id,
                "slot_dates": [slot[0] for slot in slots],
                "slot_names": [slot[1] for slot in slots],
            },
        )
        .mappings()
        .all()
    )
    return [dict(row) for row in rows]


def superseded_events(household_id: int, support_request_id: int | None, superseded: list[dict]) -> list[tuple]:
    """한 처리에서 PLANNED가 SUPERSEDED로 바뀌면 본래 이벤트 뒤에 한 번 더 보낸다. I-15."""
    if not superseded:
        return []
    days = [row["service_date"] for row in superseded]
    return sse.schedule_changed(
        household_id, support_request_id, [row["schedule_id"] for row in superseded], min(days), max(days), "SUPERSEDED"
    )


def list_pending_requests(db) -> list[dict]:
    """N3. PENDING 회차가 하나 이상 있는 신청. 가장 이른 기준일 오름차순. I-28."""
    rows = (
        db.execute(
            text(
                """
                SELECT r.support_request_id, r.household_id, h.masked_name, r.service_type, r.request_type,
                       r.created_at, r.requester_role, s.service_date
                FROM support_requests r
                JOIN households h ON h.household_id = r.household_id
                JOIN support_schedules s ON s.support_request_id = r.support_request_id AND s.status = 'PENDING'
                ORDER BY r.support_request_id, s.service_date
                """
            )
        )
        .mappings()
        .all()
    )
    statuses = {
        (row["household_id"], row["service_type"]): row["status"]
        for row in db.execute(
            text("SELECT household_id, service_type, status FROM v_household_policy_eligibility")
        ).mappings()
    }
    grouped: dict[int, dict] = {}
    for row in rows:
        item = grouped.setdefault(
            row["support_request_id"],
            {
                "support_request_id": row["support_request_id"],
                "household_id": row["household_id"],
                "masked_name": row["masked_name"],
                "service_type": row["service_type"],
                "request_type": row["request_type"],
                "dates": [],
                "first_due_date": None,
                "created_at": clock.to_kst(row["created_at"]),
                "requester_role": row["requester_role"],
                "eligibility": statuses.get((row["household_id"], row["service_type"]), "UNKNOWN"),
                "warnings": [],
            },
        )
        item["dates"].append(row["service_date"])
        due = dates.base_date(row["service_type"], row["service_date"])
        if item["first_due_date"] is None or due < item["first_due_date"]:
            item["first_due_date"] = due
    items = list(grouped.values())
    for item in items:
        if item["eligibility"] == "UNKNOWN":
            item["warnings"].append({"code": "ELIGIBILITY_UNKNOWN"})
    items.sort(key=lambda item: (item["first_due_date"], item["support_request_id"]))
    return items


def _schedule_rows(db, support_request_id: int) -> list:
    return (
        db.execute(
            text(
                """
                SELECT * FROM support_schedules WHERE support_request_id = :support_request_id
                ORDER BY service_date, schedule_id
                """
            ),
            {"support_request_id": support_request_id},
        )
        .mappings()
        .all()
    )


def schedules_out(db, rows) -> list[dict]:
    from app.core.requests import schedule_out

    today = clock.business_today()
    now = clock.business_now()
    cache: dict[int | None, dict | None] = {}
    result = []
    for row in rows:
        institution_id = row["institution_id"]
        if institution_id not in cache:
            cache[institution_id] = institutions.get_institution(db, institution_id) if institution_id else None
        result.append(schedule_out(row, cache[institution_id], today, now))
    return result


def approve(admin, support_request_id: int) -> tuple[dict, list]:
    """N4 승인. 명세 §10.2 N4, I-12."""
    from app.core import households

    today = clock.business_today()
    now = clock.business_now()
    with database.new_session() as db, db.begin():
        request_row = (
            db.execute(
                text("SELECT household_id FROM support_requests WHERE support_request_id = :id"),
                {"id": support_request_id},
            )
            .mappings()
            .first()
        )
        if request_row is None:
            raise ApiError(404, "NOT_FOUND")
        household_id = request_row["household_id"]
        lock_household(db, household_id)
        rows = _schedule_rows(db, support_request_id)
        pending = [row for row in rows if row["status"] == "PENDING"]
        targets = [row for row in pending if dates.base_date(row["service_type"], row["service_date"]) >= today]
        confirmed_count = len([row for row in rows if row["status"] == "CONFIRMED"])
        if not targets:
            if not pending and confirmed_count >= 1:
                response = {
                    "support_request_id": support_request_id,
                    "schedules": schedules_out(db, rows),
                    "household": households.get_household_rows(db, [household_id])[0],
                    "already": True,
                }
                return response, []
            if pending:
                raise ApiError(409, "REQUEST_EXPIRED")
            raise ApiError(409, "INVALID_STATE_TRANSITION")
        failures = []
        for row in targets:
            occupied = db.execute(
                text(
                    """
                    SELECT 1 FROM support_schedules
                    WHERE household_id = :household_id AND service_date = :service_date AND meal_slot = :meal_slot
                      AND status IN ('CONFIRMED', 'ATTENDED')
                    """
                ),
                {"household_id": household_id, "service_date": row["service_date"], "meal_slot": row["meal_slot"]},
            ).first()
            if occupied is not None:
                failures.append(
                    {
                        "date": row["service_date"].isoformat(),
                        "meal_slot": row["meal_slot"],
                        "reason": "SLOT_ALREADY_COVERED",
                    }
                )
        if failures:
            raise ApiError(409, "SCHEDULE_CONFLICT", failed_dates=failures)
        target_ids = [row["schedule_id"] for row in targets]
        db.execute(
            text(
                """
                UPDATE support_schedules
                SET status = 'CONFIRMED', confirmed_by = :admin_id, confirmed_at = :now, updated_at = CURRENT_TIMESTAMP
                WHERE schedule_id = ANY(CAST(:ids AS BIGINT[]))
                """
            ),
            {"admin_id": admin.user_id, "now": now, "ids": target_ids},
        )
        superseded = supersede_plans(db, household_id, [(row["service_date"], row["meal_slot"]) for row in targets])
        write_audit(
            db,
            actor_user_id=admin.user_id,
            actor_role="ADMIN",
            action_type="SUPPORT_APPROVED",
            target_table="support_requests",
            target_id=support_request_id,
            summary=f"CONFIRMED:{len(targets)}",
        )
        response = {
            "support_request_id": support_request_id,
            "schedules": schedules_out(db, _schedule_rows(db, support_request_id)),
            "household": households.get_household_rows(db, [household_id])[0],
            "already": False,
        }
    target_days = [row["service_date"] for row in targets]
    events = sse.schedule_changed(
        household_id, support_request_id, target_ids, min(target_days), max(target_days), "APPROVED"
    )
    events += superseded_events(household_id, support_request_id, superseded)
    return response, events


def reject(admin, support_request_id: int, reason_code: str) -> tuple[dict, list]:
    """N5 거절. 만료된 것까지 PENDING 전부를 REJECTED로 바꾼다. I-13."""
    with database.new_session() as db, db.begin():
        request_row = (
            db.execute(
                text("SELECT household_id FROM support_requests WHERE support_request_id = :id"),
                {"id": support_request_id},
            )
            .mappings()
            .first()
        )
        if request_row is None:
            raise ApiError(404, "NOT_FOUND")
        household_id = request_row["household_id"]
        lock_household(db, household_id)
        rows = _schedule_rows(db, support_request_id)
        pending = [row for row in rows if row["status"] == "PENDING"]
        if not pending:
            if any(row["status"] == "REJECTED" for row in rows):
                result = {
                    "support_request_id": support_request_id,
                    "schedules": schedules_out(db, rows),
                    "already": True,
                }
                return result, []
            raise ApiError(409, "INVALID_STATE_TRANSITION")
        pending_ids = [row["schedule_id"] for row in pending]
        db.execute(
            text(
                """
                UPDATE support_schedules SET status = 'REJECTED', updated_at = CURRENT_TIMESTAMP
                WHERE schedule_id = ANY(CAST(:ids AS BIGINT[]))
                """
            ),
            {"ids": pending_ids},
        )
        write_audit(
            db,
            actor_user_id=admin.user_id,
            actor_role="ADMIN",
            action_type="SUPPORT_REJECTED",
            target_table="support_requests",
            target_id=support_request_id,
            summary=reason_code,
        )
        response = {
            "support_request_id": support_request_id,
            "schedules": schedules_out(db, _schedule_rows(db, support_request_id)),
            "already": False,
        }
    days = [row["service_date"] for row in pending]
    events = sse.schedule_changed(household_id, support_request_id, pending_ids, min(days), max(days), "REJECTED")
    return response, events


def cancel_schedule(actor, schedule_id: int, reason_code: str | None) -> tuple[dict, list]:
    """N7(수혜자)·N8(담당자) 취소. 명세 §8.4, I-14, I-35."""
    today = clock.business_today()
    now = clock.business_now()
    is_admin = actor.role == "ADMIN"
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
        if not is_admin and actor.household_id != household_id:
            raise ApiError(403, "FORBIDDEN")
        lock_household(db, household_id)
        row = (
            db.execute(
                text("SELECT * FROM support_schedules WHERE schedule_id = :schedule_id"), {"schedule_id": schedule_id}
            )
            .mappings()
            .first()
        )
        institution = institutions.get_institution(db, row["institution_id"]) if row["institution_id"] else None
        if row["status"] == "CANCELLED":
            return _cancel_result(row, institution, today, now, True), []
        if row["status"] in TERMINAL_STATUSES:
            raise ApiError(409, "INVALID_STATE_TRANSITION")
        if not is_admin:
            if row["is_urgent"]:
                raise ApiError(409, "URGENT_CANCEL_NOT_ALLOWED")
            deadline = dates.cancel_deadline(row["service_type"], institution, row["service_date"])
            if deadline is not None and now >= deadline:
                raise ApiError(409, "CANCEL_DEADLINE_PASSED")
        stored_reason = "USER_REQUEST" if not is_admin else reason_code
        db.execute(
            text(
                """
                UPDATE support_schedules
                SET status = 'CANCELLED', cancelled_by = :actor_id, cancelled_at = :now,
                    cancel_reason_code = :reason, updated_at = CURRENT_TIMESTAMP
                WHERE schedule_id = :schedule_id
                """
            ),
            {"actor_id": actor.user_id, "now": now, "reason": stored_reason, "schedule_id": schedule_id},
        )
        write_audit(
            db,
            actor_user_id=actor.user_id,
            actor_role=actor.role,
            action_type="SCHEDULE_CANCELLED",
            target_table="support_schedules",
            target_id=schedule_id,
            summary=stored_reason or "",
        )
        updated = (
            db.execute(
                text("SELECT * FROM support_schedules WHERE schedule_id = :schedule_id"), {"schedule_id": schedule_id}
            )
            .mappings()
            .first()
        )
        result = _cancel_result(updated, institution, today, now, False)
    events = sse.schedule_changed(
        household_id, row["support_request_id"], [schedule_id], row["service_date"], row["service_date"], "CANCELLED"
    )
    return result, events


def _cancel_result(row, institution, today, now, already: bool) -> dict:
    from app.core.requests import schedule_out

    out = schedule_out(row, institution, today, now)
    return {
        "schedule_id": row["schedule_id"],
        "status": row["status"],
        "display_status": out["display_status"],
        "already": already,
    }
