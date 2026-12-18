"""홈, 관제 목록, 지역 공백. 명세 §10.1의 3·4·7번, I-16~I-18, I-46."""

from datetime import timedelta

from sqlalchemy import text
from starlette.concurrency import run_in_threadpool

from app import database
from app.core import clock, places, risk, schedule
from app.core import settings as business
from app.core.errors import ApiError
from app.core.households import list_households


def control_list() -> list[dict]:
    """GET /api/admin/households."""
    with database.new_session() as db:
        return list_households(db)


def regional_gaps() -> dict:
    """GET /api/admin/regional-gaps. I-46: 위험 칸 3개를 뺀다."""
    with database.new_session() as db:
        gaps = (
            db.execute(
                text(
                    """
                    SELECT dong_name, household_count, active_sos_count, total_places, free_meal_count,
                           low_sodium_count, child_card_count, unmet_need_count
                    FROM v_dong_food_gap
                    ORDER BY unmet_need_count DESC, active_sos_count DESC, dong_name ASC
                    """
                )
            )
            .mappings()
            .all()
        )
        recent = (
            db.execute(
                text(
                    """
                    SELECT unmet_id, dong_name, need_type, time_slot, search_filter, summary, created_at
                    FROM unmet_need_logs ORDER BY created_at DESC, unmet_id DESC LIMIT :limit
                    """
                ),
                {"limit": business.RECENT_UNMET_LIMIT},
            )
            .mappings()
            .all()
        )
    recent_items = []
    for row in recent:
        item = dict(row)
        item["created_at"] = clock.to_kst(item["created_at"])
        recent_items.append(item)
    return {"gaps": [dict(row) for row in gaps], "recent_unmet_needs": recent_items}


def _home_sync(household_id: int) -> tuple[dict, dict | None]:
    today = clock.business_today()
    last = today + timedelta(days=business.AI_WINDOW_DAYS - 1)
    with database.new_session() as db:
        household = (
            db.execute(
                text(
                    """
                    SELECT household_id, dong_name, lat, lng, voucher_balance, monthly_voucher_limit, sos_active
                    FROM households WHERE household_id = :household_id
                    """
                ),
                {"household_id": household_id},
            )
            .mappings()
            .first()
        )
        if household is None:
            raise ApiError(404, "NOT_FOUND")
        checked_today = db.execute(
            text(
                """
                SELECT 1 FROM meal_logs
                WHERE household_id = :household_id AND log_type = 'CHECK'
                  AND (created_at AT TIME ZONE 'Asia/Seoul')::date = :today
                LIMIT 1
                """
            ),
            {"household_id": household_id, "today": today},
        ).first()
        week = schedule.get_support_schedule(db, household_id, today, last)
        next_row = (
            db.execute(
                text(
                    """
                    SELECT s.schedule_id, s.service_type, s.service_date, s.meal_slot, s.status, s.is_urgent,
                           i.name AS institution_name
                    FROM support_schedules s
                    LEFT JOIN institutions i ON i.institution_id = s.institution_id
                    WHERE s.household_id = :household_id AND s.service_date >= :today
                      AND s.status IN ('CONFIRMED', 'PENDING', 'PLANNED')
                    ORDER BY s.service_date,
                             CASE s.meal_slot WHEN 'BREAKFAST' THEN 0 WHEN 'LUNCH' THEN 1 ELSE 2 END,
                             s.schedule_id
                    """
                ),
                {"household_id": household_id, "today": today},
            )
            .mappings()
            .all()
        )
        from app.core import dates

        next_support = None
        for row in next_row:
            if row["status"] == "PENDING" and dates.base_date(row["service_type"], row["service_date"]) < today:
                continue
            next_support = {
                "schedule_id": row["schedule_id"],
                "service_type": row["service_type"],
                "service_date": row["service_date"],
                "meal_slot": row["meal_slot"],
                "status": row["status"],
                "display_status": dates.display_status(row, today, clock.business_now()),
                "institution_name": row["institution_name"] if row["service_type"] != "MEAL_CARD" else None,
                "delivery_date": (
                    dates.delivery_date(row["service_date"]) if row["service_type"] == "LUNCHBOX" else None
                ),
            }
            break
        recommended = places.place_items(
            db, household["lat"], household["lng"], business.HOME_RECOMMEND_RADIUS_M, None
        )[: business.HOME_RECOMMEND_LIMIT]
        risk_input = risk.fetch_risk_inputs(db, [household_id]).get(household_id)
    data = {
        "household_id": household["household_id"],
        "dong_name": household["dong_name"],
        "lat": household["lat"],
        "lng": household["lng"],
        "voucher_balance": household["voucher_balance"],
        "monthly_voucher_limit": household["monthly_voucher_limit"],
        "sos_active": household["sos_active"],
        "checked_today": checked_today is not None,
        "today": {"date": today, "slots": week["days"][0]["slots"]},
        "next_support": next_support,
        "week_days": week["days"],
        "denominator": week["denominator"],
        "recommended_places": recommended,
    }
    return data, risk_input


async def build_home(household_id: int) -> dict:
    """GET /api/app/home/{household_id}. 위험 칸은 비동기 어댑터(300ms)로 채운다."""
    data, risk_input = await run_in_threadpool(_home_sync, household_id)
    days = await risk.attach_risk(risk_input, data.pop("week_days"), clock.business_today())
    summary_days = [
        {
            "date": day["date"],
            "covered": day["covered"],
            "shortage": day["shortage"],
            "planned": day["planned"],
            "pending": day["pending"],
            "baseline_risk": day["baseline_risk"],
            "projected_risk": day["projected_risk"],
            "factors": day["factors"],
            "risk_band": day["risk_band"],
        }
        for day in days
    ]
    data["week"] = {
        "days": summary_days,
        "covered_total": sum(day["covered"] for day in days),
        "shortage_total": sum(day["shortage"] for day in days),
        "denominator": data.pop("denominator"),
    }
    return data
