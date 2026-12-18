"""신청 생성(N1·N2), 멱등, schedule_out. 명세 §8.5~§8.9, §9.2, I-05~I-11."""

import hashlib
import json
import uuid
from datetime import date, datetime

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app import database, sse
from app.core import approvals, clock, dates, institutions, policies
from app.core import settings as business
from app.core.audit import write_audit
from app.core.errors import ApiError
from app.core.locks import lock_household, lock_institution

CANCELLABLE_STATUSES = ("PENDING", "CONFIRMED", "PLANNED")


def validate_key(idempotency_key: str | None) -> str:
    """Idempotency-Key는 UUID 형식이어야 한다. 아니면 422 IDEMPOTENCY_KEY_REQUIRED. 명세 §9.2."""
    if not idempotency_key:
        raise ApiError(422, "IDEMPOTENCY_KEY_REQUIRED")
    try:
        return str(uuid.UUID(idempotency_key))
    except ValueError:
        raise ApiError(422, "IDEMPOTENCY_KEY_REQUIRED")


def request_hash(payload: dict) -> str:
    """정규화한 JSON의 SHA-256."""
    normalized = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str, separators=(",", ":"))
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def schedule_out(row, institution, today: date, now: datetime) -> dict:
    """회차 응답 항목. I-10, I-11."""
    service_type = row["service_type"]
    deadline = dates.cancel_deadline(service_type, institution, row["service_date"])
    meal_end = None
    if service_type == "FREE_MEAL" and institution is not None:
        meal_end = dates.meal_window(institution)[1]
    can_cancel = (
        row["status"] in CANCELLABLE_STATUSES
        and not row["is_urgent"]
        and (deadline is None or now < deadline)
    )
    delivery = dates.delivery_date(row["service_date"]) if service_type == "LUNCHBOX" else None
    deadline_info = None
    if service_type != "MEAL_CARD":
        deadline_info = dates.cancel_deadline_info(institution)
    return {
        "schedule_id": row["schedule_id"],
        "service_date": row["service_date"],
        "meal_slot": row["meal_slot"],
        "delivery_date": delivery,
        "status": row["status"],
        "display_status": dates.display_status(row, today, now, meal_end),
        "can_cancel": can_cancel,
        "cancel_deadline": deadline,
        "deadline_info": deadline_info,
    }


def find_occupied(db, household_id: int, service_date: date, meal_slot: str):
    """같은 (가구, 날짜, 끼니)에서 칸을 점유한 회차와 그 기관·가맹점 이름."""
    return (
        db.execute(
            text(
                """
                SELECT s.schedule_id, s.service_type, s.status, s.institution_id, s.meal_slot, s.is_walkin,
                       COALESCE(i.name, p.place_name) AS institution_name
                FROM support_schedules s
                LEFT JOIN institutions i ON i.institution_id = s.institution_id
                LEFT JOIN meal_places p ON p.place_id = s.place_id
                WHERE s.household_id = :household_id AND s.service_date = :service_date
                  AND s.meal_slot = :meal_slot AND s.status IN ('CONFIRMED', 'ATTENDED')
                """
            ),
            {"household_id": household_id, "service_date": service_date, "meal_slot": meal_slot},
        )
        .mappings()
        .first()
    )


def existing_out(occupied) -> dict:
    return {
        "service_type": occupied["service_type"],
        "institution_name": occupied["institution_name"],
        "meal_slot": occupied["meal_slot"],
    }


def _date_set(db, sql: str, params: dict) -> set:
    return {row[0] for row in db.execute(text(sql), params)}


def _collect_failures(db, household_id, service_type, institution, day_list, meal_slot, today, now) -> list[dict]:
    """날짜마다 모든 실패 사유를 모은다. 첫 실패에서 멈추지 않는다. I-01."""
    params = {"household_id": household_id, "meal_slot": meal_slot, "days": day_list}
    occupied_dates = _date_set(
        db,
        """
        SELECT service_date FROM support_schedules
        WHERE household_id = :household_id AND meal_slot = :meal_slot
          AND service_date = ANY(CAST(:days AS DATE[])) AND status IN ('CONFIRMED', 'ATTENDED')
        """,
        params,
    )
    pending_dates = _date_set(
        db,
        """
        SELECT service_date FROM support_schedules
        WHERE household_id = :household_id AND meal_slot = :meal_slot AND service_type = 'LUNCHBOX'
          AND service_date = ANY(CAST(:days AS DATE[])) AND status = 'PENDING'
        """,
        params,
    )
    planned_dates = _date_set(
        db,
        """
        SELECT service_date FROM support_schedules
        WHERE household_id = :household_id AND meal_slot = :meal_slot AND service_type = 'MEAL_CARD'
          AND service_date = ANY(CAST(:days AS DATE[])) AND status = 'PLANNED'
        """,
        params,
    )
    reserved: dict[date, int] = {}
    if service_type == "FREE_MEAL":
        reserved = dict(
            db.execute(
                text(
                    """
                    SELECT service_date, COUNT(*) FROM support_schedules
                    WHERE institution_id = :institution_id AND meal_slot = :meal_slot
                      AND service_date = ANY(CAST(:days AS DATE[]))
                      AND (status = 'CONFIRMED' OR (status = 'ATTENDED' AND is_walkin = FALSE))
                    GROUP BY service_date
                    """
                ),
                {"institution_id": institution["institution_id"], "meal_slot": meal_slot, "days": day_list},
            ).all()
        )
    failures = []
    for day in day_list:
        reasons = []
        if service_type == "FREE_MEAL":
            if clock.is_holiday(day):
                reasons.append("HOLIDAY")
            elif not dates.is_operating_day(institution, day):
                reasons.append("NOT_OPERATING_DAY")
        if service_type in ("LUNCHBOX", "FREE_MEAL") and meal_slot != institution["meal_slot"]:
            reasons.append("MEAL_NOT_PROVIDED")
        if service_type == "LUNCHBOX" and dates.delivery_date(day) < today:
            reasons.append("DELIVERY_DATE_PASSED")
        deadline = dates.apply_deadline(service_type, institution, day)
        if deadline is not None and now >= deadline:
            reasons.append("APPLY_DEADLINE_PASSED")
        if day in occupied_dates:
            reasons.append("SLOT_ALREADY_COVERED")
        if service_type == "LUNCHBOX" and day in pending_dates:
            reasons.append("SLOT_PENDING_EXISTS")
        if service_type == "MEAL_CARD" and day in planned_dates:
            reasons.append("PLAN_ALREADY_EXISTS")
        if service_type == "FREE_MEAL":
            capacity = institution["capacity_per_slot"]
            if capacity is not None and reserved.get(day, 0) >= capacity:
                reasons.append("CAPACITY_FULL")
        for reason in reasons:
            failures.append({"date": day.isoformat(), "meal_slot": meal_slot, "reason": reason})
    return failures


def find_by_key(db, user_id: int, key: str):
    return (
        db.execute(
            text(
                """
                SELECT * FROM support_requests
                WHERE requested_by = :user_id AND client_request_id = CAST(:key AS UUID)
                """
            ),
            {"user_id": user_id, "key": key},
        )
        .mappings()
        .first()
    )


def _warnings(db, request_row, policy_status: str) -> list[dict]:
    warnings = []
    if policy_status == "UNKNOWN":
        warnings.append({"code": "ELIGIBILITY_UNKNOWN"})
    if request_row["service_type"] == "MEAL_CARD":
        balance = db.execute(
            text("SELECT voucher_balance FROM households WHERE household_id = :household_id"),
            {"household_id": request_row["household_id"]},
        ).scalar_one()
        if balance < business.MEAL_CARD_UNIT_PRICE:
            warnings.append({"code": "LOW_BALANCE"})
    if (
        request_row["service_type"] == "LUNCHBOX"
        and request_row["requester_role"] == "BENEFICIARY"
        and not clock.is_work_hours(request_row["created_at"])
    ):
        warnings.append({"code": "AFTER_HOURS_QUEUED"})
    return warnings


def build_response(db, request_row, deduplicated: bool) -> dict:
    """DB에 있는 신청과 회차로 응답을 만든다. 중복 응답(I-09)도 같은 함수를 쓴다."""
    today = clock.business_today()
    now = clock.business_now()
    institution = None
    if request_row["institution_id"] is not None:
        institution = institutions.get_institution(db, request_row["institution_id"])
    schedule_rows = (
        db.execute(
            text(
                """
                SELECT * FROM support_schedules WHERE support_request_id = :support_request_id
                ORDER BY service_date, schedule_id
                """
            ),
            {"support_request_id": request_row["support_request_id"]},
        )
        .mappings()
        .all()
    )
    policy = policies.get_policy_status(db, request_row["household_id"], request_row["service_type"])
    institution_out = None
    if institution is not None:
        institution_out = {"name": institution["name"], "target_text": institution["target_text"]}
    return {
        "support_request_id": request_row["support_request_id"],
        "service_type": request_row["service_type"],
        "deduplicated": deduplicated,
        "schedules": [schedule_out(row, institution, today, now) for row in schedule_rows],
        "institution": institution_out,
        "warnings": _warnings(db, request_row, policy["status"]),
    }


def create_request(user, body, idempotency_key: str | None, household_id: int | None) -> tuple[dict, list]:
    """N1·N2 신청 생성. 명세 §8.6, I-05~I-09."""
    key = validate_key(idempotency_key)
    payload = body.model_dump(mode="json")
    payload["repeat_days"] = sorted(payload["repeat_days"])
    digest = request_hash(payload)
    for attempt in range(2):
        try:
            return _create_once(user, body, key, digest, household_id)
        except IntegrityError as error:
            constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
            if constraint == "uq_support_schedules_occupied_slot":
                raise ApiError(409, "SCHEDULE_CONFLICT", failed_dates=[])
            if constraint != "uq_support_requests_idempotency" or attempt == 1:
                raise
    raise RuntimeError("unreachable")


def _create_once(user, body, key: str, digest: str, household_id: int | None) -> tuple[dict, list]:
    today = clock.business_today()
    now = clock.business_now()
    service_type = body.service_type
    if service_type in ("LUNCHBOX", "FREE_MEAL") and body.institution_id is None:
        raise ApiError(422, "VALIDATION_ERROR", message="기관을 선택해야 합니다")
    if service_type == "MEAL_CARD" and body.institution_id is not None:
        raise ApiError(422, "VALIDATION_ERROR", message="카드 이용 계획에는 기관을 넣지 않습니다")
    day_list = dates.build_dates(body.request_type, body.start_date, body.end_date, body.repeat_days, today)
    requester_role = user.role
    with database.new_session() as db, db.begin():
        target_household = user.household_id if requester_role == "BENEFICIARY" else household_id
        exists = db.execute(
            text("SELECT 1 FROM households WHERE household_id = :household_id"), {"household_id": target_household}
        ).first()
        if exists is None:
            raise ApiError(404, "NOT_FOUND")
        institution = None
        if body.institution_id is not None:
            institution = institutions.get_institution(db, body.institution_id)
            if institution is None or not institution["is_active"] or institution["service_type"] != service_type:
                raise ApiError(404, "NOT_FOUND")
        if body.place_id is not None:
            place = db.execute(
                text("SELECT 1 FROM meal_places WHERE place_id = :place_id"), {"place_id": body.place_id}
            ).first()
            if place is None:
                raise ApiError(404, "NOT_FOUND")
        existing = find_by_key(db, user.user_id, key)
        if existing is not None:
            return _replay(db, existing, digest)
        policy = policies.get_policy_status(db, target_household, service_type)
        if policy["status"] == "INELIGIBLE":
            raise ApiError(409, "INELIGIBLE")
        lock_household(db, target_household)
        existing = find_by_key(db, user.user_id, key)
        if existing is not None:
            return _replay(db, existing, digest)
        if service_type == "FREE_MEAL":
            institution = lock_institution(db, body.institution_id)
        failures = _collect_failures(
            db, target_household, service_type, institution, day_list, body.meal_slot, today, now
        )
        if failures:
            raise ApiError(409, "SCHEDULE_CONFLICT", failed_dates=failures)
        status = {"LUNCHBOX": "PENDING", "FREE_MEAL": "CONFIRMED", "MEAL_CARD": "PLANNED"}[service_type]
        if service_type == "LUNCHBOX" and requester_role == "ADMIN":
            status = "CONFIRMED"
        confirmed_by = None
        if status == "CONFIRMED" and requester_role == "ADMIN":
            confirmed_by = user.user_id
        confirmed_at = now if status == "CONFIRMED" else None
        request_id = db.execute(
            text(
                """
                INSERT INTO support_requests (
                    household_id, requested_by, requester_role, service_type, request_type, institution_id, place_id,
                    start_date, end_date, repeat_days, meal_slot, client_request_id, request_hash, created_at
                ) VALUES (
                    :household_id, :requested_by, :requester_role, :service_type, :request_type, :institution_id,
                    :place_id, :start_date, :end_date, CAST(:repeat_days AS SMALLINT[]), :meal_slot,
                    CAST(:key AS UUID), :digest, :created_at
                ) RETURNING support_request_id
                """
            ),
            {
                "household_id": target_household,
                "requested_by": user.user_id,
                "requester_role": requester_role,
                "service_type": service_type,
                "request_type": body.request_type,
                "institution_id": body.institution_id,
                "place_id": body.place_id,
                "start_date": body.start_date,
                "end_date": body.end_date,
                "repeat_days": sorted(body.repeat_days),
                "meal_slot": body.meal_slot,
                "key": key,
                "digest": digest,
                "created_at": now,
            },
        ).scalar_one()
        schedule_ids = []
        for day in day_list:
            schedule_ids.append(
                db.execute(
                    text(
                        """
                        INSERT INTO support_schedules (
                            support_request_id, household_id, service_type, institution_id, place_id, service_date,
                            meal_slot, status, confirmed_by, confirmed_at
                        ) VALUES (
                            :support_request_id, :household_id, :service_type, :institution_id, :place_id,
                            :service_date, :meal_slot, :status, :confirmed_by, :confirmed_at
                        ) RETURNING schedule_id
                        """
                    ),
                    {
                        "support_request_id": request_id,
                        "household_id": target_household,
                        "service_type": service_type,
                        "institution_id": body.institution_id,
                        "place_id": body.place_id,
                        "service_date": day,
                        "meal_slot": body.meal_slot,
                        "status": status,
                        "confirmed_by": confirmed_by,
                        "confirmed_at": confirmed_at,
                    },
                ).scalar_one()
            )
        superseded = []
        if status == "CONFIRMED":
            superseded = approvals.supersede_plans(db, target_household, [(day, body.meal_slot) for day in day_list])
        write_audit(
            db,
            actor_user_id=user.user_id,
            actor_role=requester_role,
            action_type="SUPPORT_REQUEST_CREATED",
            target_table="support_requests",
            target_id=request_id,
            summary=f"{service_type}:{body.request_type}:{len(day_list)}",
        )
        request_row = (
            db.execute(
                text("SELECT * FROM support_requests WHERE support_request_id = :support_request_id"),
                {"support_request_id": request_id},
            )
            .mappings()
            .first()
        )
        response = build_response(db, request_row, False)
    events = sse.schedule_changed(target_household, request_id, schedule_ids, min(day_list), max(day_list), "CREATED")
    events += approvals.superseded_events(target_household, request_id, superseded)
    return response, events


def _replay(db, existing, digest: str) -> tuple[dict, list]:
    if existing["request_hash"] != digest:
        raise ApiError(409, "IDEMPOTENCY_KEY_REUSED")
    return build_response(db, existing, True), []
