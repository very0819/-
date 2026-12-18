"""정책 목록과 판정. 명세 §8.8, N11, N12."""

from sqlalchemy import text


def _policy_rows(db, household_id: int) -> list[dict]:
    rows = (
        db.execute(
            text(
                """
                SELECT policy_id, service_type, policy_name, source_note, status, unknown_requirement_codes
                FROM v_household_policy_eligibility
                WHERE household_id = :household_id
                ORDER BY policy_id
                """
            ),
            {"household_id": household_id},
        )
        .mappings()
        .all()
    )
    return [dict(row) for row in rows]


def get_policy_status(db, household_id: int, service_type: str) -> dict:
    """그 가구·서비스의 판정. 행이 없으면 UNKNOWN. 명세 §8.8."""
    for row in _policy_rows(db, household_id):
        if row["service_type"] == service_type:
            return {"status": row["status"], "unknown_requirement_codes": list(row["unknown_requirement_codes"] or [])}
    return {"status": "UNKNOWN", "unknown_requirement_codes": []}


def policy_list(db, household_id: int, include_ineligible: bool) -> list[dict]:
    """N11(수혜자: ELIGIBLE·UNKNOWN만), N12(담당자: INELIGIBLE 포함). policy_id 오름차순."""
    requirement_rows = (
        db.execute(
            text("SELECT requirement_code, policy_id, label, how_to_confirm FROM policy_requirements")
        )
        .mappings()
        .all()
    )
    requirements = {row["requirement_code"]: row for row in requirement_rows}
    items = []
    for row in _policy_rows(db, household_id):
        if row["status"] == "INELIGIBLE" and not include_ineligible:
            continue
        unknown_requirements = []
        if row["status"] == "UNKNOWN":
            for code in row["unknown_requirement_codes"] or []:
                requirement = requirements.get(code)
                if requirement is None:
                    continue
                unknown_requirements.append(
                    {
                        "code": code,
                        "label": requirement["label"],
                        "how_to_confirm": requirement["how_to_confirm"],
                    }
                )
        items.append(
            {
                "policy_id": row["policy_id"],
                "name": row["policy_name"],
                "service_type": row["service_type"],
                "eligibility": row["status"],
                "unknown_requirements": unknown_requirements,
                "source_note": row["source_note"],
            }
        )
    return items
