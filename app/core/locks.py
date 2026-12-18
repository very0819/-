"""잠금. 순서는 항상 가구 → 기관. 명세 §9.1."""

from sqlalchemy import text


def lock_household(db, household_id: int) -> bool:
    """가구 행을 FOR NO KEY UPDATE로 잠근다. 없으면 False."""
    row = db.execute(
        text("SELECT household_id FROM households WHERE household_id = :household_id FOR NO KEY UPDATE"),
        {"household_id": household_id},
    ).first()
    return row is not None


def lock_institution(db, institution_id: int) -> dict | None:
    """기관 행을 FOR UPDATE로 잠근 뒤 최신 행을 돌려준다."""
    return (
        db.execute(
            text("SELECT * FROM institutions WHERE institution_id = :institution_id FOR UPDATE"),
            {"institution_id": institution_id},
        )
        .mappings()
        .first()
    )
