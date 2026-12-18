"""기관 목록과 조회. 명세 N13, N14, §8.18."""

from sqlalchemy import text

from app.core import dates


def get_institution(db, institution_id: int) -> dict | None:
    row = (
        db.execute(
            text("SELECT * FROM institutions WHERE institution_id = :institution_id"),
            {"institution_id": institution_id},
        )
        .mappings()
        .first()
    )
    return dict(row) if row is not None else None


def institution_info(institution) -> dict:
    return {
        "operating_days": dates.operating_days_info(institution),
        "meal_window": dates.meal_window_info(institution),
        "capacity": dates.capacity_info(institution),
        "apply_deadline": dates.apply_deadline_info(institution),
        "cancel_deadline": dates.cancel_deadline_info(institution),
        "urgent_cutoff": dates.urgent_cutoff_info(institution),
    }


def institution_item(institution) -> dict:
    return {
        "institution_id": institution["institution_id"],
        "service_type": institution["service_type"],
        "name": institution["name"],
        "address": institution["address"],
        "phone": institution["phone"],
        "target_text": institution["target_text"],
        "meal_slot": institution["meal_slot"],
        "meal_start": institution["meal_start"],
        "meal_end": institution["meal_end"],
        "operating_days": list(institution["operating_days"]) if institution["operating_days"] is not None else None,
        "capacity_per_slot": institution["capacity_per_slot"],
        "is_virtual": institution["is_virtual"],
        "data_ref_date": institution["data_ref_date"],
        "info": institution_info(institution),
    }


def list_institutions(
    db,
    service_type: str | None = None,
    lat: float | None = None,
    lng: float | None = None,
    with_links: bool = False,
) -> list[dict]:
    """N13·N14. lat·lng가 있으면 거리순, 없으면 이름순."""
    rows = (
        db.execute(
            text(
                """
                SELECT i.*,
                       CASE WHEN CAST(:lat AS DOUBLE PRECISION) IS NULL OR CAST(:lng AS DOUBLE PRECISION) IS NULL
                            THEN NULL
                            ELSE fn_distance_meters(CAST(:lat AS DOUBLE PRECISION), CAST(:lng AS DOUBLE PRECISION),
                                                    i.lat, i.lng) END AS distance_m
                FROM institutions i
                WHERE i.is_active = TRUE
                  AND (CAST(:service_type AS VARCHAR) IS NULL OR i.service_type = CAST(:service_type AS VARCHAR))
                ORDER BY CASE WHEN CAST(:lat AS DOUBLE PRECISION) IS NULL THEN 0 ELSE 1 END DESC,
                         distance_m ASC NULLS LAST, i.name ASC, i.institution_id ASC
                """
            ),
            {"service_type": service_type, "lat": lat, "lng": lng},
        )
        .mappings()
        .all()
    )
    issued: dict[tuple[int, str], bool] = {}
    if with_links:
        link_rows = db.execute(
            text("SELECT institution_id, kind FROM institution_links WHERE revoked_at IS NULL")
        ).all()
        issued = {(row[0], row[1]): True for row in link_rows}
    items = []
    for row in rows:
        item = institution_item(row)
        if with_links:
            item["links"] = {
                "display_issued": issued.get((row["institution_id"], "DISPLAY"), False),
                "manage_issued": issued.get((row["institution_id"], "MANAGE"), False),
            }
        items.append(item)
    return items
