"""지도 검색, place_items. 명세 §10.1의 10번, I-18~I-19, I-40."""

import json
import logging

from sqlalchemy import text

from app import database
from app.core import clock
from app.core import settings as business
from app.core.errors import ApiError

logger = logging.getLogger("app.places")

CATEGORIES = ("FREE_MEAL", "MEAL_CARD", "SHARING_SHOP")


def place_items(db, lat: float, lng: float, radius: int, category: str | None) -> list[dict]:
    """fn_nearby_meal_places 결과에 전화번호·태그·is_virtual을 place_id로 붙인다."""
    rows = (
        db.execute(
            text(
                """
                SELECT n.place_id, n.place_name, n.category, n.address, n.dong_name, n.lat, n.lng,
                       n.operating_hours, n.today_menu, n.is_low_sodium, n.is_child_card_ok, n.distance_m,
                       p.phone, p.tags, p.is_virtual
                FROM fn_nearby_meal_places(:lat, :lng, :radius, CAST(:category AS VARCHAR)) n
                JOIN meal_places p ON p.place_id = n.place_id
                ORDER BY n.distance_m ASC, n.place_id ASC
                """
            ),
            {"lat": lat, "lng": lng, "radius": radius, "category": category},
        )
        .mappings()
        .all()
    )
    return [dict(row) for row in rows]


def _time_slot() -> str:
    now = clock.business_now()
    if now.isoweekday() in (6, 7):
        return "WEEKEND"
    if now.time() >= business.NIGHT_START or now.time() < business.NIGHT_END:
        return "NIGHT"
    return "DAYTIME"


def _validate(lat: float, lng: float, radius: int, category: str | None, dong_name: str | None, db) -> None:
    if not -90 <= lat <= 90 or not -180 <= lng <= 180:
        raise ApiError(422, "VALIDATION_ERROR", message="좌표 범위 오류")
    if radius < 1 or radius > business.PLACES_MAX_RADIUS_M:
        raise ApiError(422, "VALIDATION_ERROR", message="반경 범위 오류")
    if category is not None and category not in CATEGORIES:
        raise ApiError(422, "VALIDATION_ERROR", message="분류 오류")
    if dong_name is not None:
        known = db.execute(
            text("SELECT 1 FROM admin_dongs WHERE adm_dong_name = :dong_name"), {"dong_name": dong_name}
        ).first()
        if known is None:
            raise ApiError(422, "VALIDATION_ERROR", message="행정동 오류")


def search_places(user, lat: float, lng: float, radius: int, category: str | None, dong_name: str | None) -> dict:
    """지도 검색. 결과 0건이면 SEARCH_EMPTY를 기록한다. 기록만 실패하면 롤백하고 안내한다."""
    with database.new_session() as db:
        _validate(lat, lng, radius, category, dong_name, db)
        places = place_items(db, lat, lng, radius, category)
        home_dong = db.execute(
            text("SELECT dong_name FROM households WHERE household_id = :household_id"),
            {"household_id": user.household_id},
        ).scalar_one_or_none()
    if dong_name is not None:
        places = [place for place in places if place["dong_name"] == dong_name]
    if places:
        return {"places": places, "unmet_need_logged": False, "message": None}
    record_dong = dong_name or home_dong
    search_filter: dict = {"radius": radius}
    if category is not None:
        search_filter["category"] = category
    if dong_name is None:
        search_filter["dong_source"] = "HOME"
    try:
        with database.new_session() as db, db.begin():
            db.execute(
                text(
                    """
                    INSERT INTO unmet_need_logs (dong_name, need_type, time_slot, search_filter, summary)
                    VALUES (:dong_name, 'SEARCH_EMPTY', :time_slot, CAST(:search_filter AS JSONB), :summary)
                    """
                ),
                {
                    "dong_name": record_dong,
                    "time_slot": _time_slot(),
                    "search_filter": json.dumps(search_filter, ensure_ascii=False),
                    "summary": f"{record_dong} 반경 {radius}m 검색 결과 0건",
                },
            )
    except Exception:
        logger.warning("unmet need log failed")
        return {"places": [], "unmet_need_logged": False, "message": "검색 결과 없음, 수요 기록 실패"}
    return {"places": [], "unmet_need_logged": True, "message": "조건에 맞는 등록 식사처가 없습니다"}
