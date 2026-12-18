"""기관 링크 발급·검증, 표시·관리 화면, 정원. 명세 §5.4, N15~N18."""

import hashlib
import secrets

from sqlalchemy import text

from app import database
from app.config import settings
from app.core import attendance, clock, dates
from app.core.audit import write_audit
from app.core.errors import ApiError
from app.core.locks import lock_institution


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_link(admin, institution_id: int, kind: str) -> dict:
    """N15 링크 발급. 같은 종류의 이전 토큰은 즉시 무효가 된다."""
    token = secrets.token_urlsafe(32)
    with database.new_session() as db, db.begin():
        institution = lock_institution(db, institution_id)
        if institution is None:
            raise ApiError(404, "NOT_FOUND")
        db.execute(
            text(
                """
                UPDATE institution_links SET revoked_at = CURRENT_TIMESTAMP
                WHERE institution_id = :institution_id AND kind = :kind AND revoked_at IS NULL
                """
            ),
            {"institution_id": institution_id, "kind": kind},
        )
        db.execute(
            text(
                """
                INSERT INTO institution_links (institution_id, kind, token_hash, created_by)
                VALUES (:institution_id, :kind, :token_hash, :created_by)
                """
            ),
            {
                "institution_id": institution_id,
                "kind": kind,
                "token_hash": hash_token(token),
                "created_by": admin.user_id,
            },
        )
        write_audit(
            db,
            actor_user_id=admin.user_id,
            actor_role="ADMIN",
            action_type="INSTITUTION_LINK_ISSUED",
            target_table="institutions",
            target_id=institution_id,
            summary=kind,
        )
    return {
        "institution_id": institution_id,
        "kind": kind,
        "token": token,
        "page_path": f"/inst/{kind.lower()}/{token}",
    }


def resolve_link(db, token: str, kind: str) -> dict:
    """토큰이 틀리거나 무효이거나 종류가 맞지 않으면 401 INVALID_LINK."""
    row = (
        db.execute(
            text(
                """
                SELECT l.institution_id FROM institution_links l
                WHERE l.token_hash = :token_hash AND l.kind = :kind AND l.revoked_at IS NULL
                """
            ),
            {"token_hash": hash_token(token), "kind": kind},
        )
        .mappings()
        .first()
    )
    if row is None:
        raise ApiError(401, "INVALID_LINK")
    institution = (
        db.execute(
            text("SELECT * FROM institutions WHERE institution_id = :institution_id"),
            {"institution_id": row["institution_id"]},
        )
        .mappings()
        .first()
    )
    if institution is None:
        raise ApiError(401, "INVALID_LINK")
    return dict(institution)


def display_page(token: str) -> dict:
    """N16 표시 화면. 개인정보는 넣지 않는다. I-20."""
    today = clock.business_today()
    with database.new_session() as db:
        institution = resolve_link(db, token, "DISPLAY")
    operating = dates.is_operating_day(institution, today)
    window_start, window_end = dates.meal_window(institution)
    return {
        "institution_name": institution["name"],
        "business_date": today,
        "is_operating_day": operating,
        "meal_slot": institution["meal_slot"],
        "meal_start": window_start,
        "meal_end": window_end,
        "code": attendance.attendance_code(institution["institution_id"], today) if operating else None,
        "message": None if operating else "오늘은 운영하지 않는 날입니다",
        "demo_notice": bool(settings.demo_mode),
    }


def manage_view(token: str) -> dict:
    """N17 관리 화면 조회."""
    with database.new_session() as db:
        institution = resolve_link(db, token, "MANAGE")
    return _manage_out(institution)


def _manage_out(institution) -> dict:
    return {
        "institution_name": institution["name"],
        "meal_slot": institution["meal_slot"],
        "capacity_per_slot": institution["capacity_per_slot"],
        "capacity_info_status": dates.capacity_info(institution),
    }


def set_capacity(token: str, capacity_per_slot: int | None) -> dict:
    """N18 정원 변경. 행위자는 기관 링크다."""
    with database.new_session() as db, db.begin():
        link_institution = resolve_link(db, token, "MANAGE")
        institution = lock_institution(db, link_institution["institution_id"])
        db.execute(
            text(
                """
                UPDATE institutions SET capacity_per_slot = :capacity, updated_at = CURRENT_TIMESTAMP
                WHERE institution_id = :institution_id
                """
            ),
            {"capacity": capacity_per_slot, "institution_id": institution["institution_id"]},
        )
        write_audit(
            db,
            actor_user_id=None,
            actor_role="INSTITUTION_LINK",
            action_type="CAPACITY_CHANGED",
            target_table="institutions",
            target_id=institution["institution_id"],
            summary="NULL" if capacity_per_slot is None else str(capacity_per_slot),
        )
        updated = dict(institution)
        updated["capacity_per_slot"] = capacity_per_slot
    return _manage_out(updated)
