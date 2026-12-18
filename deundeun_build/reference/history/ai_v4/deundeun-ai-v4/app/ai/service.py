"""Calculate daily risk from a household row and the core meal schedule."""

import json
from datetime import date
from math import exp, isfinite
from pathlib import Path

_MODEL_PATH = Path(__file__).with_name("seoul_food_baseline_age_size_health.json")
_ADULT_FEATURES = {"age_band": 6, "household_size_band": 3, "self_rated_health": 5}
_CHILD_INCOME_POINTS = {1: 40, 2: 30, 3: 20, 4: 10, 5: 0}
_ADULT_MEAL_WEIGHT = 0.70
_CHILD_MEAL_WEIGHT = 0.80
_MEALS = {"LUNCH": "점심", "DINNER": "저녁"}
_COVERED = {"COVERED_SELF", "COVERED_SERVICE"}
_UNCOVERED = {"PENDING", "PLANNED", "GAP"}
_ADULT_FEATURE_LABELS = {
    "age_band": "연령대",
    "household_size_band": "가구원 수 구간",
    "self_rated_health": "주관적 건강 상태",
}
_adult_model: tuple[float, dict[str, dict[str, float]]] | None = None


def initialize_risk_model(model_path: Path = _MODEL_PATH) -> bool:
    """Load adult coefficients before accepting requests and report readiness."""
    global _adult_model
    if _adult_model is not None:
        return True

    try:
        artifact = json.loads(model_path.read_text(encoding="utf-8"))
        coefficients = {
            feature: {
                str(category): float(artifact["features"][feature][str(category)])
                for category in range(1, size + 1)
            }
            for feature, size in _ADULT_FEATURES.items()
        }
        intercept = float(artifact["intercept"])
    except (OSError, KeyError, TypeError, ValueError, OverflowError):
        return False

    if not isfinite(intercept) or not all(
        isfinite(value) for levels in coefficients.values() for value in levels.values()
    ):
        return False
    _adult_model = (intercept, coefficients)
    return True


def _adult_baseline(risk_input: dict) -> tuple[float | None, list[str]]:
    unknown = [
        _ADULT_FEATURE_LABELS[feature]
        for feature, maximum in _ADULT_FEATURES.items()
        if type(risk_input.get(feature)) is not int or not 1 <= risk_input[feature] <= maximum
    ]
    if unknown:
        return None, [f"{', '.join(unknown)} 확인 필요"]
    if risk_input.get("adult_model_eligible") is not True:
        return None, ["성인 모델 적용 여부 확인 필요"]
    if _adult_model is None:
        return None, ["성인 위험도 계산 준비 중"]

    intercept, coefficients = _adult_model
    logit = intercept + sum(levels[str(risk_input[feature])] for feature, levels in coefficients.items())
    if logit >= 0:
        score = 100 / (1 + exp(-logit))
    else:
        odds = exp(logit)
        score = 100 * odds / (1 + odds)
    return score, ["연령대·가구원 수·주관적 건강 상태 반영"]


def _child_baseline(risk_input: dict) -> tuple[float | None, list[str]]:
    income_band = risk_input.get("income_band")
    if type(income_band) is not int or income_band not in _CHILD_INCOME_POINTS:
        return None, ["가구 소득 구간 확인 필요"]

    points = _CHILD_INCOME_POINTS[income_band]
    factors = ["가구 소득 구간 반영"]
    if income_band <= 2:
        size = risk_input.get("household_size")
        if type(size) is not int or size < 1:
            return None, ["가구원 수 확인 필요"]
        points += 10 * min(max(size - 2, 0), 2)
        factors.append("가구원 수 보정 반영")
    return float(points), factors


def _date_key(value: object) -> str | None:
    if type(value) is date:
        return value.isoformat()
    if not isinstance(value, str):
        return None
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        return None
    return value if parsed.isoformat() == value else None


def _measure_meal_gap(slots: object) -> tuple[float | None, list[str]]:
    day_states: dict[str, object] = {}
    if isinstance(slots, list):
        for slot in slots:
            if not isinstance(slot, dict):
                continue
            meal = slot.get("meal_slot")
            if meal in ("LUNCH", "DINNER"):
                day_states[meal] = slot.get("slot_state") if meal not in day_states else None

    factors = []
    gaps = 0
    unknown = False
    for meal, label in _MEALS.items():
        state = day_states.get(meal)
        if isinstance(state, str) and state in _UNCOVERED:
            gaps += 1
            factors.append(f"{label} 식사 미확보")
        elif not isinstance(state, str) or state not in _COVERED:
            unknown = True
            factors.append(f"{label} 일정 확인 필요")
    return None if unknown else 100 * gaps / len(_MEALS), factors


def predict_week_risk(risk_input: dict, days: list[dict]) -> dict | None:
    """Return day-keyed risk fields using only supplied data and loaded coefficients."""
    if not isinstance(risk_input, dict) or not isinstance(days, list):
        return None

    model_type = risk_input.get("risk_model_type")
    if model_type == "ADULT":
        baseline, baseline_factors = _adult_baseline(risk_input)
        meal_weight = _ADULT_MEAL_WEIGHT
    elif model_type == "CHILD":
        baseline, baseline_factors = _child_baseline(risk_input)
        meal_weight = _CHILD_MEAL_WEIGHT
    else:
        return None

    predictions = {}
    for day in days:
        if not isinstance(day, dict):
            continue
        day_key = _date_key(day.get("date"))
        if day_key is None:
            continue
        gap, meal_factors = _measure_meal_gap(day.get("slots"))
        projected = None
        if baseline is not None and gap is not None:
            projected = round((1 - meal_weight) * baseline + meal_weight * gap)
        predictions[day_key] = {
            "baseline_risk": round(baseline) if baseline is not None else None,
            "projected_risk": projected,
            "factors": baseline_factors + meal_factors or None,
        }
    return predictions or None
