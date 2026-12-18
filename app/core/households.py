"""가구 등록·비밀번호 재설정·프로필·감사 조회, 관제 행. 명세 N27, N28, §10.1의 4·5·6번."""

import secrets
from datetime import timedelta

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app import auth, database
from app.config import settings
from app.core import clock, risk, schedule
from app.core import settings as business
from app.core.audit import write_audit
from app.core.errors import ApiError
from app.core.locks import lock_household

PASSWORD_ALPHABET = "".join(character for character in "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789")


def mask_name(full_name: str) -> str:
    """2자는 김*, 3자 이상은 첫 글자 + * × (길이−2) + 끝 글자."""
    if len(full_name) <= 1:
        return full_name
    if len(full_name) == 2:
        return full_name[0] + "*"
    return full_name[0] + "*" * (len(full_name) - 2) + full_name[-1]


def generate_password() -> str:
    return "".join(secrets.choice(PASSWORD_ALPHABET) for _ in range(business.PASSWORD_LENGTH))


def generate_login_id() -> str:
    return "dd" + "".join(secrets.choice("0123456789") for _ in range(6))


def register_household(admin, body) -> dict:
    """N27 가구 등록과 계정 발급. 명세 §10.2 N27."""
    for _ in range(business.LOGIN_ID_MAX_TRIES):
        try:
            return _register_once(admin, body)
        except IntegrityError as error:
            constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
            if constraint != "users_login_id_key":
                raise
    raise RuntimeError("login id generation failed")


def _register_once(admin, body) -> dict:
    login_id = generate_login_id()
    password = generate_password()
    masked_name = mask_name(body.full_name)
    with database.new_session() as db, db.begin():
        dong = (
            db.execute(
                text("SELECT center_lat, center_lng FROM admin_dongs WHERE adm_dong_name = :dong_name"),
                {"dong_name": body.dong_name},
            )
            .mappings()
            .first()
        )
        if dong is None:
            raise ApiError(422, "INVALID_DONG")
        if dong["center_lat"] is None or dong["center_lng"] is None:
            raise ApiError(409, "DONG_COORDINATES_MISSING")
        user_id = db.execute(
            text(
                """
                INSERT INTO users (login_id, password_hash, role, display_name, token_version)
                VALUES (:login_id, extensions.crypt(:password, extensions.gen_salt('bf')), 'BENEFICIARY',
                        :display_name, 1)
                RETURNING user_id
                """
            ),
            {"login_id": login_id, "password": password, "display_name": masked_name},
        ).scalar_one()
        voucher_balance = body.voucher_balance if body.voucher_balance is not None else 0
        monthly_limit = (
            body.monthly_voucher_limit
            if body.monthly_voucher_limit is not None
            else business.DEFAULT_MONTHLY_VOUCHER_LIMIT
        )
        household_id = db.execute(
            text(
                """
                INSERT INTO households (
                    user_id, masked_name, full_name_enc, phone_enc, detail_address_enc, medical_note_enc,
                    dong_name, lat, lng, household_type, age, household_size, household_size_verified,
                    recognized_income, has_mobility_issue, disability_severity, has_child_meal_risk,
                    has_contact_person, income_band, self_rated_health, voucher_balance, voucher_balance_verified,
                    monthly_voucher_limit
                ) VALUES (
                    :user_id, :masked_name,
                    extensions.pgp_sym_encrypt(:full_name, :enc_key),
                    extensions.pgp_sym_encrypt(:phone, :enc_key),
                    extensions.pgp_sym_encrypt(:detail_address, :enc_key),
                    extensions.pgp_sym_encrypt(CAST(:medical_note AS TEXT), :enc_key),
                    :dong_name, :lat, :lng, :household_type, :age, :household_size, TRUE,
                    :recognized_income, :has_mobility_issue, :disability_severity, :has_child_meal_risk,
                    :has_contact_person, :income_band, :self_rated_health, :voucher_balance, :voucher_verified,
                    :monthly_voucher_limit
                ) RETURNING household_id
                """
            ),
            {
                "user_id": user_id,
                "masked_name": masked_name,
                "full_name": body.full_name,
                "phone": body.phone,
                "detail_address": body.detail_address,
                "medical_note": body.medical_note,
                "enc_key": settings.db_enc_key,
                "dong_name": body.dong_name,
                "lat": dong["center_lat"],
                "lng": dong["center_lng"],
                "household_type": body.household_type,
                "age": body.age,
                "household_size": body.household_size,
                "recognized_income": body.recognized_income,
                "has_mobility_issue": body.has_mobility_issue,
                "disability_severity": body.disability_severity,
                "has_child_meal_risk": body.has_child_meal_risk,
                "has_contact_person": body.has_contact_person,
                "income_band": body.income_band,
                "self_rated_health": body.self_rated_health,
                "voucher_balance": voucher_balance,
                "voucher_verified": body.voucher_balance is not None,
                "monthly_voucher_limit": monthly_limit,
            },
        ).scalar_one()
        write_audit(
            db,
            actor_user_id=admin.user_id,
            actor_role="ADMIN",
            action_type="HOUSEHOLD_REGISTERED",
            target_table="households",
            target_id=household_id,
            summary=body.household_type,
        )
    return {
        "household_id": household_id,
        "user_id": user_id,
        "login_id": login_id,
        "initial_password": password,
        "masked_name": masked_name,
        "dong_name": body.dong_name,
        "lat": dong["center_lat"],
        "lng": dong["center_lng"],
    }


def reset_password(admin, household_id: int) -> dict:
    """N28 비밀번호 재설정. token_version을 1 올리고 로그인 제한을 지운다."""
    password = generate_password()
    with database.new_session() as db, db.begin():
        if not lock_household(db, household_id):
            raise ApiError(404, "NOT_FOUND")
        row = (
            db.execute(
                text(
                    """
                    UPDATE users
                    SET password_hash = extensions.crypt(:password, extensions.gen_salt('bf')),
                        token_version = token_version + 1
                    WHERE user_id = (SELECT user_id FROM households WHERE household_id = :household_id)
                    RETURNING user_id, login_id, token_version
                    """
                ),
                {"password": password, "household_id": household_id},
            )
            .mappings()
            .first()
        )
        if row is None:
            raise ApiError(404, "NOT_FOUND")
        write_audit(
            db,
            actor_user_id=admin.user_id,
            actor_role="ADMIN",
            action_type="PASSWORD_RESET",
            target_table="users",
            target_id=row["user_id"],
            summary=f"TV={row['token_version']}",
        )
    auth.clear_login_limit(row["login_id"])
    return {
        "household_id": household_id,
        "login_id": row["login_id"],
        "new_password": password,
        "token_version": row["token_version"],
    }


def get_profile(admin, household_id: int) -> dict:
    """N5 프로필 조회. 감사를 먼저 기록하고 커밋한 뒤에만 평문을 돌려준다. 명세 §10.1의 5번."""
    with database.new_session() as db, db.begin():
        exists = db.execute(
            text("SELECT 1 FROM households WHERE household_id = :household_id"), {"household_id": household_id}
        ).first()
        if exists is None:
            raise ApiError(404, "NOT_FOUND")
        write_audit(
            db,
            actor_user_id=admin.user_id,
            actor_role="ADMIN",
            action_type="PROFILE_VIEW",
            target_table="households",
            target_id=household_id,
            summary="",
        )
        row = (
            db.execute(
                text(
                    """
                    SELECT household_id,
                           extensions.pgp_sym_decrypt(full_name_enc, :enc_key) AS full_name,
                           extensions.pgp_sym_decrypt(phone_enc, :enc_key) AS phone,
                           extensions.pgp_sym_decrypt(detail_address_enc, :enc_key) AS detail_address,
                           CASE WHEN medical_note_enc IS NULL THEN NULL
                                ELSE extensions.pgp_sym_decrypt(medical_note_enc, :enc_key) END AS medical_note
                    FROM households WHERE household_id = :household_id
                    """
                ),
                {"enc_key": settings.db_enc_key, "household_id": household_id},
            )
            .mappings()
            .first()
        )
    return dict(row)


def list_audit_logs(db) -> list[dict]:
    """감사 로그 최신 50건. 항목 10칸(I-33)."""
    rows = (
        db.execute(
            text(
                """
                SELECT a.audit_id, a.actor_user_id, a.actor_role, a.action_type, a.target_table, a.target_id,
                       a.summary, a.created_at,
                       (SELECT u.display_name FROM users u WHERE u.user_id = a.actor_user_id) AS actor_name,
                       CASE a.target_table
                           WHEN 'households' THEN
                               (SELECT h.masked_name FROM households h WHERE h.household_id = a.target_id)
                           WHEN 'users' THEN
                               (SELECT u.display_name FROM users u WHERE u.user_id = a.target_id)
                           WHEN 'institutions' THEN
                               (SELECT i.name FROM institutions i WHERE i.institution_id = a.target_id)
                           WHEN 'support_requests' THEN
                               (SELECT h.masked_name FROM support_requests r
                                JOIN households h ON h.household_id = r.household_id
                                WHERE r.support_request_id = a.target_id)
                           WHEN 'support_schedules' THEN
                               (SELECT h.masked_name FROM support_schedules s
                                JOIN households h ON h.household_id = s.household_id
                                WHERE s.schedule_id = a.target_id)
                           WHEN 'meal_logs' THEN
                               (SELECT h.masked_name FROM meal_logs m
                                JOIN households h ON h.household_id = m.household_id
                                WHERE m.log_id = a.target_id)
                           ELSE NULL
                       END AS target_label
                FROM audit_logs a
                ORDER BY a.created_at DESC, a.audit_id DESC
                LIMIT :limit
                """
            ),
            {"limit": business.AUDIT_LIST_LIMIT},
        )
        .mappings()
        .all()
    )
    items = []
    for row in rows:
        item = dict(row)
        item["created_at"] = clock.to_kst(item["created_at"])
        items.append(item)
    return items


def get_household_rows(db, household_ids: list[int] | None = None) -> list[dict]:
    """관제 행. 한 번에 몰아서 계산한다(가구마다 AI를 따로 부르지 않는다). 명세 §10.1의 4번, v5.3 V1·V2."""
    today = clock.business_today()
    now = clock.business_now()
    base_rows = (
        db.execute(
            text(
                """
                SELECT household_id, masked_name, dong_name, household_type, sos_active, has_contact_person
                FROM households
                WHERE (CAST(:use_filter AS BOOLEAN) = FALSE OR household_id = ANY(CAST(:household_ids AS BIGINT[])))
                ORDER BY household_id
                """
            ),
            {"use_filter": household_ids is not None, "household_ids": list(household_ids or [])},
        )
        .mappings()
        .all()
    )
    ids = [row["household_id"] for row in base_rows]
    if not ids:
        return []
    inputs = risk.fetch_risk_inputs(db, ids)
    schedules = schedule.get_support_schedules(db, ids, today, today + timedelta(days=business.AI_WINDOW_DAYS - 1))
    latest_sos = {
        row["household_id"]: row
        for row in db.execute(
            text(
                """
                SELECT DISTINCT ON (household_id) household_id, log_id, created_at
                FROM meal_logs
                WHERE log_type = 'CHECK' AND check_status = 'SOS' AND household_id = ANY(CAST(:ids AS BIGINT[]))
                ORDER BY household_id, log_id DESC
                """
            ),
            {"ids": ids},
        ).mappings()
    }
    today_rows = db.execute(
        text(
            """
            SELECT household_id, status, attended_at, check_outcome
            FROM support_schedules
            WHERE household_id = ANY(CAST(:ids AS BIGINT[])) AND service_date = :today
            """
        ),
        {"ids": ids, "today": today},
    ).mappings().all()
    future_rows = db.execute(
        text(
            """
            SELECT household_id, support_request_id, service_type, service_date, status
            FROM support_schedules
            WHERE household_id = ANY(CAST(:ids AS BIGINT[])) AND service_date >= :today
              AND status IN ('PENDING', 'CONFIRMED', 'PLANNED')
            ORDER BY service_date, schedule_id
            """
        ),
        {"ids": ids, "today": today},
    ).mappings().all()
    no_show_counts = dict(
        db.execute(
            text(
                """
                SELECT household_id, COUNT(*) FROM support_schedules
                WHERE household_id = ANY(CAST(:ids AS BIGINT[])) AND status = 'NO_SHOW'
                  AND service_date >= :since AND service_date <= :today
                GROUP BY household_id
                """
            ),
            {"ids": ids, "since": today - timedelta(days=business.REPEATED_NO_SHOW_DAYS), "today": today},
        ).all()
    )
    check_needed = schedule.meal_check_household_ids(db)
    from app.core import dates

    rows = []
    for base in base_rows:
        household_id = base["household_id"]
        days = schedules[household_id]["days"]
        values = risk.today_values(inputs.get(household_id), days, today)
        sos_log = latest_sos.get(household_id) if base["sos_active"] else None
        household_today = [row for row in today_rows if row["household_id"] == household_id]
        has_support_today = any(row["status"] in ("CONFIRMED", "ATTENDED") for row in household_today)
        sos_category = None
        if base["sos_active"]:
            sos_category = "FOLLOW_UP_NEEDED" if has_support_today else "URGENT_SUPPORT_NEEDED"
        attended_after_sos = bool(
            sos_log is not None
            and any(
                row["status"] == "ATTENDED"
                and row["attended_at"] is not None
                and row["attended_at"] >= sos_log["created_at"]
                for row in household_today
            )
        )
        pending_requests = set()
        next_dates = []
        for row in future_rows:
            if row["household_id"] != household_id:
                continue
            if row["status"] == "PENDING":
                if dates.base_date(row["service_type"], row["service_date"]) < today:
                    continue
                pending_requests.add(row["support_request_id"])
            next_dates.append(row["service_date"])
        rows.append(
            {
                "household_id": household_id,
                "masked_name": base["masked_name"],
                "dong_name": base["dong_name"],
                "household_type": base["household_type"],
                "baseline_risk": values["baseline_risk"],
                "today_risk": values["today_risk"],
                "risk_band": values["risk_band"],
                "sos_active": base["sos_active"],
                "active_sos_log_id": sos_log["log_id"] if sos_log is not None else None,
                "sos_category": sos_category,
                "needs_follow_up": sos_category == "FOLLOW_UP_NEEDED",
                "attended_after_sos": attended_after_sos,
                "today_not_eaten": any(row["check_outcome"] == "NOT_EATEN" for row in household_today),
                "meal_check_needed": household_id in check_needed,
                "repeated_no_show": no_show_counts.get(household_id, 0) >= business.REPEATED_NO_SHOW_COUNT,
                "has_contact_person": base["has_contact_person"],
                "pending_request_count": len(pending_requests),
                "uncovered_meals_7d": sum(day["shortage"] for day in days),
                "next_support_date": min(next_dates) if next_dates else None,
                "today_slots": days[0]["slots"],
                "week_days": [
                    {
                        "date": day["date"],
                        "covered": day["covered"],
                        "shortage": day["shortage"],
                        "planned": day["planned"],
                        "pending": day["pending"],
                    }
                    for day in days
                ],
            }
        )
    return rows


def list_households(db) -> list[dict]:
    """GET /api/admin/households. 정렬: SOS 먼저 → today_risk 높은 순(null 맨 뒤) → household_id. I-42."""
    rows = get_household_rows(db)
    rows.sort(
        key=lambda row: (
            0 if row["sos_active"] else 1,
            1 if row["today_risk"] is None else 0,
            -(row["today_risk"] or 0),
            row["household_id"],
        )
    )
    return rows
