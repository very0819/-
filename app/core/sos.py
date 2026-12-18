"""식사 체크·SOS·후속 처리·긴급 도시락. 명세 §8.10, §8.11, §10.1의 8·9번, N6."""

from datetime import datetime

from sqlalchemy import text

from app import database, sse
from app.core import approvals, clock, dates, institutions, policies
from app.core.audit import write_audit
from app.core.errors import ApiError
from app.core.locks import lock_household
from app.core.requests import (
    build_response,
    existing_out,
    find_by_key,
    find_occupied,
    request_hash,
    schedule_out,
    validate_key,
)


def latest_sos_log_id(db, household_id: int) -> int | None:
    """같은 가구의 CHECK·SOS 행 가운데 log_id가 가장 큰 것."""
    return db.execute(
        text(
            """
            SELECT MAX(log_id) FROM meal_logs
            WHERE household_id = :household_id AND log_type = 'CHECK' AND check_status = 'SOS'
            """
        ),
        {"household_id": household_id},
    ).scalar_one()


def sos_category(db, household_id: int, sos_active: bool) -> str | None:
    """sos_active일 때만 계산한다. 오늘 CONFIRMED·ATTENDED가 있으면 후속 확인 필요. 명세 §8.11."""
    if not sos_active:
        return None
    covered = db.execute(
        text(
            """
            SELECT 1 FROM support_schedules
            WHERE household_id = :household_id AND service_date = :today AND status IN ('CONFIRMED', 'ATTENDED')
            LIMIT 1
            """
        ),
        {"household_id": household_id, "today": clock.business_today()},
    ).first()
    return "FOLLOW_UP_NEEDED" if covered is not None else "URGENT_SUPPORT_NEEDED"


def record_meal_check(user, household_id: int, check_status: str, idempotency_key: str | None) -> tuple[dict, list]:
    """식사 체크·SOS 접수. 명세 §10.1의 8번, §9.2."""
    from app.auth import require_household

    require_household(user, household_id)
    key = validate_key(idempotency_key) if check_status == "SOS" else None
    now = clock.business_now()
    with database.new_session() as db, db.begin():
        if not lock_household(db, household_id):
            raise ApiError(404, "NOT_FOUND")
        log_id = db.execute(
            text(
                """
                INSERT INTO meal_logs (household_id, log_type, check_status, request_id, created_at)
                VALUES (:household_id, 'CHECK', :check_status, CAST(:key AS UUID), :created_at)
                ON CONFLICT (household_id, request_id) DO NOTHING
                RETURNING log_id
                """
            ),
            {"household_id": household_id, "check_status": check_status, "key": key, "created_at": now},
        ).scalar_one_or_none()
        deduplicated = log_id is None
        if deduplicated:
            log_id = db.execute(
                text(
                    "SELECT log_id FROM meal_logs "
                    "WHERE household_id = :household_id AND request_id = CAST(:key AS UUID)"
                ),
                {"household_id": household_id, "key": key},
            ).scalar_one()
        household = (
            db.execute(
                text("SELECT sos_active, masked_name, dong_name FROM households WHERE household_id = :household_id"),
                {"household_id": household_id},
            )
            .mappings()
            .first()
        )
    events: list = []
    if check_status == "SOS" and not deduplicated:
        events = sse.emergency_sos(log_id, household_id, household["masked_name"], household["dong_name"])
    result = {
        "log_id": log_id,
        "household_id": household_id,
        "check_status": check_status,
        "sos_active": household["sos_active"],
        "deduplicated": deduplicated,
    }
    return result, events


def follow_up(admin, household_id: int, log_id: int, outcome: str) -> tuple[dict, list]:
    """SOS 후속 처리. 검사 순서는 명세 §8.11, I-22."""
    with database.new_session() as db, db.begin():
        if not lock_household(db, household_id):
            raise ApiError(404, "NOT_FOUND")
        log = db.execute(
            text(
                """
                SELECT log_id FROM meal_logs
                WHERE log_id = :log_id AND household_id = :household_id AND log_type = 'CHECK' AND check_status = 'SOS'
                """
            ),
            {"log_id": log_id, "household_id": household_id},
        ).first()
        if log is None:
            raise ApiError(404, "NOT_FOUND")
        household = (
            db.execute(
                text("SELECT sos_active FROM households WHERE household_id = :household_id"),
                {"household_id": household_id},
            )
            .mappings()
            .first()
        )
        resolved = db.execute(
            text(
                """
                SELECT 1 FROM audit_logs
                WHERE action_type = 'SOS_FOLLOW_UP' AND target_table = 'meal_logs' AND target_id = :log_id
                  AND summary = 'RESOLVED'
                LIMIT 1
                """
            ),
            {"log_id": log_id},
        ).first()
        if resolved is not None:
            if outcome == "RESOLVED":
                return _follow_up_result(db, household_id, log_id, outcome), []
            raise ApiError(409, "OUTCOME_CONFLICT")
        if log_id != latest_sos_log_id(db, household_id) or not household["sos_active"]:
            raise ApiError(409, "SOS_NOT_LATEST_ACTIVE")
        write_audit(
            db,
            actor_user_id=admin.user_id,
            actor_role="ADMIN",
            action_type="SOS_FOLLOW_UP",
            target_table="meal_logs",
            target_id=log_id,
            summary=outcome,
        )
        events: list = []
        if outcome == "RESOLVED":
            db.execute(
                text(
                    "UPDATE households SET sos_active = FALSE, updated_at = CURRENT_TIMESTAMP "
                    "WHERE household_id = :id"
                ),
                {"id": household_id},
            )
            events = sse.sos_resolved(household_id, log_id)
        result = _follow_up_result(db, household_id, log_id, outcome)
    return result, events


def _follow_up_result(db, household_id: int, log_id: int, outcome: str) -> dict:
    sos_active = db.execute(
        text("SELECT sos_active FROM households WHERE household_id = :household_id"), {"household_id": household_id}
    ).scalar_one()
    category = sos_category(db, household_id, sos_active)
    return {
        "household_id": household_id,
        "log_id": log_id,
        "outcome": outcome,
        "sos_active": sos_active,
        "needs_follow_up": category == "FOLLOW_UP_NEEDED",
    }


def create_urgent(admin, body, idempotency_key: str | None) -> tuple[dict, list]:
    """N6 긴급 도시락. 검사 순서는 I-23, 명세 §8.10, §8.11 ①."""
    from app.core import households

    key = validate_key(idempotency_key)
    digest = request_hash(body.model_dump(mode="json"))
    today = clock.business_today()
    now = clock.business_now()
    with database.new_session() as db, db.begin():
        household = db.execute(
            text("SELECT household_id FROM households WHERE household_id = :household_id"),
            {"household_id": body.household_id},
        ).first()
        if household is None:
            raise ApiError(404, "NOT_FOUND")
        institution = institutions.get_institution(db, body.institution_id)
        if institution is None or institution["service_type"] != "LUNCHBOX" or not institution["is_active"]:
            raise ApiError(404, "NOT_FOUND")
        existing = find_by_key(db, admin.user_id, key)
        if existing is not None:
            return _urgent_replay(db, existing, digest, institution), []
        lock_household(db, body.household_id)
        existing = find_by_key(db, admin.user_id, key)
        if existing is not None:
            return _urgent_replay(db, existing, digest, institution), []
        if not clock.is_work_day(today):
            raise ApiError(409, "URGENT_NOT_AVAILABLE", reason="NOT_WORKING_DAY")
        cutoff = dates.urgent_cutoff_time(institution)
        if cutoff is not None and now >= datetime.combine(today, cutoff, tzinfo=clock.KST):
            raise ApiError(409, "URGENT_NOT_AVAILABLE", reason="AFTER_CUTOFF")
        policy = policies.get_policy_status(db, body.household_id, "LUNCHBOX")
        needs_exception = policy["status"] != "ELIGIBLE"
        if (needs_exception and not body.eligibility_exception) or (
            body.eligibility_exception and body.reason_code is None
        ):
            raise ApiError(409, "ELIGIBILITY_EXCEPTION_REQUIRED")
        meal_slot = institution["meal_slot"]
        occupied = find_occupied(db, body.household_id, today, meal_slot)
        if occupied is not None:
            raise ApiError(409, "SLOT_ALREADY_COVERED", existing=existing_out(occupied))
        request_id = db.execute(
            text(
                """
                INSERT INTO support_requests (
                    household_id, requested_by, requester_role, service_type, request_type, institution_id,
                    start_date, end_date, repeat_days, meal_slot, is_urgent, eligibility_exception, reason_code,
                    client_request_id, request_hash, created_at
                ) VALUES (
                    :household_id, :requested_by, 'ADMIN', 'LUNCHBOX', 'ONCE', :institution_id, :today, :today,
                    '{}'::SMALLINT[], :meal_slot, TRUE, :exception, :reason_code, CAST(:key AS UUID), :digest, :now
                ) RETURNING support_request_id
                """
            ),
            {
                "household_id": body.household_id,
                "requested_by": admin.user_id,
                "institution_id": body.institution_id,
                "today": today,
                "meal_slot": meal_slot,
                "exception": body.eligibility_exception,
                "reason_code": body.reason_code,
                "key": key,
                "digest": digest,
                "now": now,
            },
        ).scalar_one()
        schedule_id = db.execute(
            text(
                """
                INSERT INTO support_schedules (
                    support_request_id, household_id, service_type, institution_id, service_date, meal_slot, status,
                    is_urgent, confirmed_by, confirmed_at
                ) VALUES (
                    :request_id, :household_id, 'LUNCHBOX', :institution_id, :today, :meal_slot, 'CONFIRMED', TRUE,
                    :admin_id, :now
                ) RETURNING schedule_id
                """
            ),
            {
                "request_id": request_id,
                "household_id": body.household_id,
                "institution_id": body.institution_id,
                "today": today,
                "meal_slot": meal_slot,
                "admin_id": admin.user_id,
                "now": now,
            },
        ).scalar_one()
        superseded = approvals.supersede_plans(db, body.household_id, [(today, meal_slot)])
        sos_active = db.execute(
            text("SELECT sos_active FROM households WHERE household_id = :household_id"),
            {"household_id": body.household_id},
        ).scalar_one()
        released = (
            body.reviewed_sos_log_id is not None
            and sos_active
            and body.reviewed_sos_log_id == latest_sos_log_id(db, body.household_id)
        )
        if released:
            db.execute(
                text(
                    "UPDATE households SET sos_active = FALSE, updated_at = CURRENT_TIMESTAMP "
                    "WHERE household_id = :id"
                ),
                {"id": body.household_id},
            )
        write_audit(
            db,
            actor_user_id=admin.user_id,
            actor_role="ADMIN",
            action_type="URGENT_LUNCHBOX_CREATED",
            target_table="support_schedules",
            target_id=schedule_id,
            summary=f"{body.reason_code or ''}:EXCEPTION={1 if body.eligibility_exception else 0}"
            f":SOS_RELEASED={1 if released else 0}",
        )
        schedule_row = (
            db.execute(text("SELECT * FROM support_schedules WHERE schedule_id = :id"), {"id": schedule_id})
            .mappings()
            .first()
        )
        result = {
            "schedule": schedule_out(schedule_row, institution, today, now),
            "sos_released": bool(released),
            "household": households.get_household_rows(db, [body.household_id])[0],
            "deadline_info": dates.urgent_cutoff_info(institution),
        }
    events = sse.schedule_changed(body.household_id, request_id, [schedule_id], today, today, "CREATED")
    events += approvals.superseded_events(body.household_id, request_id, superseded)
    if released:
        events += sse.sos_resolved(body.household_id, body.reviewed_sos_log_id)
    return result, events


def _urgent_replay(db, existing, digest: str, institution) -> dict:
    from app.core import households

    if existing["request_hash"] != digest:
        raise ApiError(409, "IDEMPOTENCY_KEY_REUSED")
    today = clock.business_today()
    now = clock.business_now()
    schedule_row = (
        db.execute(
            text("SELECT * FROM support_schedules WHERE support_request_id = :id"),
            {"id": existing["support_request_id"]},
        )
        .mappings()
        .first()
    )
    released = db.execute(
        text(
            """
            SELECT 1 FROM audit_logs
            WHERE action_type = 'URGENT_LUNCHBOX_CREATED' AND target_id = :schedule_id
              AND summary LIKE '%SOS_RELEASED=1'
            """
        ),
        {"schedule_id": schedule_row["schedule_id"]},
    ).first()
    return {
        "schedule": schedule_out(schedule_row, institution, today, now),
        "sos_released": released is not None,
        "household": households.get_household_rows(db, [existing["household_id"]])[0],
        "deadline_info": dates.urgent_cutoff_info(institution),
    }
