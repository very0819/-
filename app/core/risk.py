"""AI 위험 지수 연결. app.ai를 import하는 곳은 이 파일 하나뿐이다. 명세 §8.19, v5.3 V1, I-41~I-43."""

import logging
from datetime import date, timedelta

from sqlalchemy import text

from app.core import settings as business

logger = logging.getLogger("app.risk")

try:
    from app.ai import initialize_risk_model, predict_week_for_display, predict_week_risk
except Exception:
    initialize_risk_model = None
    predict_week_for_display = None
    predict_week_risk = None

RISK_INPUT_COLUMNS = (
    "household_id",
    "risk_model_type",
    "age",
    "age_band",
    "household_size",
    "household_size_band",
    "income_band",
    "self_rated_health",
    "voucher_balance",
    "adult_model_eligible",
    "sos_active",
)

EMPTY_VALUE = {"baseline_risk": None, "projected_risk": None, "factors": None}


def risk_band(model_type: str | None, projected_risk: int | None) -> str:
    """위험 단계. 모델별 기준표(v5.3 V1)를 쓰는 유일한 곳."""
    if projected_risk is None or model_type not in business.RISK_BAND_THRESHOLDS:
        return "UNKNOWN"
    medium_start, high_start = business.RISK_BAND_THRESHOLDS[model_type]
    if projected_risk >= high_start:
        return "HIGH"
    if projected_risk >= medium_start:
        return "MEDIUM"
    return "LOW"


def fetch_risk_inputs(db, household_ids: list[int]) -> dict[int, dict]:
    """v_household_risk_inputs에서 11칸만 골라 가구별 dict로 만든다. 값은 가공하지 않는다."""
    if not household_ids:
        return {}
    rows = (
        db.execute(
            text(
                """
                SELECT household_id, risk_model_type, age, age_band, household_size, household_size_band,
                       income_band, self_rated_health, voucher_balance, adult_model_eligible, sos_active
                FROM v_household_risk_inputs
                WHERE household_id = ANY(CAST(:household_ids AS BIGINT[]))
                """
            ),
            {"household_ids": list(household_ids)},
        )
        .mappings()
        .all()
    )
    return {row["household_id"]: {column: row[column] for column in RISK_INPUT_COLUMNS} for row in rows}


def ai_days(schedule_days: list[dict], today: date) -> list[dict]:
    """AI에 넘길 날짜 행. 업무일 오늘~오늘+6(AI_WINDOW_DAYS)만. 날짜는 ISO 문자열. I-43."""
    last = today + timedelta(days=business.AI_WINDOW_DAYS - 1)
    payload = []
    for day in schedule_days:
        if today <= day["date"] <= last:
            payload.append(
                {
                    "date": day["date"].isoformat(),
                    "covered": day["covered"],
                    "shortage": day["shortage"],
                    "planned": day["planned"],
                    "pending": day["pending"],
                    "slots": [
                        {
                            "meal_slot": slot["meal_slot"],
                            "need": slot["need"],
                            "slot_state": slot["slot_state"],
                            "service_type": slot["service_type"],
                            "status": slot["status"],
                        }
                        for slot in day["slots"]
                    ],
                }
            )
    return payload


def _clean_score(value) -> int | None:
    if type(value) is not int:
        return None
    if value < 0 or value > 100:
        return None
    return value


def _clean_value(value) -> dict:
    """v5.3 V1 규칙 6: 점수는 0~100 정수, factors는 비어 있지 않은 문자열 목록. 아니면 null."""
    if not isinstance(value, dict):
        return dict(EMPTY_VALUE)
    factors = value.get("factors")
    if not isinstance(factors, list) or not factors or not all(isinstance(item, str) for item in factors):
        factors = None
    return {
        "baseline_risk": _clean_score(value.get("baseline_risk")),
        "projected_risk": _clean_score(value.get("projected_risk")),
        "factors": factors,
    }


def _clean_result(result) -> dict:
    if not isinstance(result, dict):
        return {}
    return {key: _clean_value(value) for key, value in result.items()}


def today_values(risk_input: dict | None, schedule_days: list[dict], today: date) -> dict:
    """관제 목록·N20·N4/N6 household 행용. 동기 predict_week_risk. 실패하면 모두 null."""
    empty = {"baseline_risk": None, "today_risk": None, "risk_band": "UNKNOWN"}
    if risk_input is None or predict_week_risk is None:
        return empty
    days = ai_days(schedule_days, today)
    if not days:
        return empty
    try:
        result = _clean_result(predict_week_risk(risk_input, days))
    except Exception:
        logger.warning("risk calculation failed: error_type=sync")
        return empty
    value = result.get(today.isoformat())
    if value is None:
        return empty
    return {
        "baseline_risk": value["baseline_risk"],
        "today_risk": value["projected_risk"],
        "risk_band": risk_band(risk_input.get("risk_model_type"), value["projected_risk"]),
    }


async def attach_risk(risk_input: dict | None, schedule_days: list[dict], today: date) -> list[dict]:
    """홈·N9·N10용. 비동기 predict_week_for_display(300ms). 각 날짜에 위험 칸 4개를 넣는다. I-17, I-41."""
    values: dict[str, dict] = {}
    days = ai_days(schedule_days, today)
    if risk_input is not None and days and predict_week_for_display is not None:
        try:
            values = _clean_result(await predict_week_for_display(risk_input, days))
        except Exception:
            logger.warning("risk display failed: error_type=async")
            values = {}
    model_type = risk_input.get("risk_model_type") if risk_input is not None else None
    result_days = []
    for day in schedule_days:
        value = values.get(day["date"].isoformat(), EMPTY_VALUE)
        merged = dict(day)
        merged["baseline_risk"] = value["baseline_risk"]
        merged["projected_risk"] = value["projected_risk"]
        merged["factors"] = value["factors"]
        merged["risk_band"] = risk_band(model_type, value["projected_risk"])
        result_days.append(merged)
    return result_days
