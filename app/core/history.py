"""신청 내역(N29·N30). 명세 I-44, I-45."""

from datetime import date

from sqlalchemy import text

from app.core import clock, dates
from app.core.requests import schedule_out


def list_history(db, household_id: int, start_date: date, end_date: date) -> dict:
    """상태로 거르지 않는다. 정렬은 service_date → 끼니 순서 → schedule_id."""
    today = clock.business_today()
    now = clock.business_now()
    rows = (
        db.execute(
            text(
                """
                SELECT s.*, i.name AS institution_name, i.meal_slot AS inst_meal_slot, i.meal_start, i.meal_end,
                       i.apply_deadline_override, i.cancel_deadline_override, p.place_name,
                       r.requester_role, cu.role AS cancelled_by_role
                FROM support_schedules s
                LEFT JOIN institutions i ON i.institution_id = s.institution_id
                LEFT JOIN meal_places p ON p.place_id = s.place_id
                LEFT JOIN support_requests r ON r.support_request_id = s.support_request_id
                LEFT JOIN users cu ON cu.user_id = s.cancelled_by
                WHERE s.household_id = :household_id AND s.service_date BETWEEN :start_date AND :end_date
                ORDER BY s.service_date,
                         CASE s.meal_slot WHEN 'BREAKFAST' THEN 0 WHEN 'LUNCH' THEN 1 ELSE 2 END,
                         s.schedule_id
                """
            ),
            {"household_id": household_id, "start_date": start_date, "end_date": end_date},
        )
        .mappings()
        .all()
    )
    items = []
    for row in rows:
        institution = None
        if row["institution_id"] is not None:
            institution = {
                "meal_slot": row["inst_meal_slot"],
                "meal_start": row["meal_start"],
                "meal_end": row["meal_end"],
                "apply_deadline_override": row["apply_deadline_override"],
                "cancel_deadline_override": row["cancel_deadline_override"],
            }
        out = schedule_out(row, institution, today, now)
        items.append(
            {
                "schedule_id": row["schedule_id"],
                "support_request_id": row["support_request_id"],
                "service_type": row["service_type"],
                "service_date": row["service_date"],
                "meal_slot": row["meal_slot"],
                "delivery_date": out["delivery_date"],
                "status": row["status"],
                "display_status": out["display_status"],
                "institution_name": row["institution_name"] if row["service_type"] != "MEAL_CARD" else None,
                "place_name": row["place_name"],
                "is_urgent": row["is_urgent"],
                "is_walkin": row["is_walkin"],
                "can_cancel": out["can_cancel"],
                "cancel_deadline": out["cancel_deadline"],
                "deadline_info": out["deadline_info"],
                "requester_role": row["requester_role"],
                "cancelled_by_role": row["cancelled_by_role"],
                "cancel_reason_code": row["cancel_reason_code"],
            }
        )
    return {"household_id": household_id, "start_date": start_date, "end_date": end_date, "items": items}
