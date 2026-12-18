"""위험 지수 모듈. 명세: deundeun_build/ai/DeundeunHankki_Risk_Spec.md (v5.3).

DB를 열지 않고, 네트워크를 쓰지 않고, 결과를 저장하지 않는다. 표준 라이브러리만 쓴다.
"""

import asyncio
import json
import logging
import math
import time
from datetime import date
from pathlib import Path

_DEADLINE_SECONDS = 0.300
_LOGGER = logging.getLogger("app.ai")
_COEFFICIENTS: dict | None = None

_AGE_BAND_KEYS = ("1", "2", "3", "4", "5", "6")
_SIZE_BAND_KEYS = ("1", "2", "3")
_HEALTH_KEYS = ("1", "2", "3", "4", "5")

_SLOT_LABELS = {"LUNCH": "점심", "DINNER": "저녁"}
_COVERED_STATES = ("COVERED_SELF", "COVERED_SERVICE")
_UNCOVERED_STATES = ("PENDING", "PLANNED", "GAP")

_CHILD_BASE_POINTS = {1: 40, 2: 30, 3: 20, 4: 10, 5: 0}

_ADULT_FACTOR = "연령대·가구원 수·주관적 건강 상태 반영"


def _is_int_in_range(value, low: int, high: int | None = None) -> bool:
    if type(value) is not int:
        return False
    if value < low:
        return False
    if high is not None and value > high:
        return False
    return True


def _is_finite_number(value) -> bool:
    if type(value) is bool:
        return False
    if not isinstance(value, (int, float)):
        return False
    return math.isfinite(value)


def _validate_coefficients(candidate) -> dict | None:
    if not isinstance(candidate, dict):
        return None
    if not _is_finite_number(candidate.get("intercept")):
        return None
    features = candidate.get("features")
    if not isinstance(features, dict):
        return None
    required = (
        ("age_band", _AGE_BAND_KEYS),
        ("household_size_band", _SIZE_BAND_KEYS),
        ("self_rated_health", _HEALTH_KEYS),
    )
    for feature_name, keys in required:
        table = features.get(feature_name)
        if not isinstance(table, dict):
            return None
        for key in keys:
            if not _is_finite_number(table.get(key)):
                return None
    return candidate


def initialize_risk_model(model_path=None) -> bool:
    """서버 시작 때 계수 파일을 읽어 캐시에 넣는다. 명세 §2."""
    global _COEFFICIENTS
    _COEFFICIENTS = None
    try:
        if model_path is None:
            model_path = Path(__file__).resolve().parents[2] / "DeundeunHankki_Risk_Data.json"
        with open(model_path, encoding="utf-8") as model_file:
            loaded = json.load(model_file)
        if isinstance(loaded, dict) and "adult_model" in loaded:
            loaded = loaded["adult_model"]
        validated = _validate_coefficients(loaded)
    except Exception:
        _COEFFICIENTS = None
        return False
    if validated is None:
        _COEFFICIENTS = None
        return False
    _COEFFICIENTS = validated
    return True


def _normalize_date(value) -> str | None:
    if type(value) is date:
        return value.isoformat()
    if isinstance(value, str):
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            return None
        if parsed.isoformat() == value:
            return value
    return None


def _sigmoid_percent(z_value: float) -> float:
    if z_value >= 0:
        return 100.0 / (1.0 + math.exp(-z_value))
    exp_value = math.exp(z_value)
    return 100.0 * exp_value / (1.0 + exp_value)


def _adult_baseline(risk_input: dict) -> tuple[float | None, list[str]]:
    invalid_names = []
    if not _is_int_in_range(risk_input.get("age_band"), 1, 6):
        invalid_names.append("연령대")
    if not _is_int_in_range(risk_input.get("household_size_band"), 1, 3):
        invalid_names.append("가구원 수 구간")
    if not _is_int_in_range(risk_input.get("self_rated_health"), 1, 5):
        invalid_names.append("주관적 건강 상태")
    if invalid_names:
        return None, [", ".join(invalid_names) + " 확인 필요"]
    if risk_input.get("adult_model_eligible") is not True:
        return None, ["성인 모델 적용 여부 확인 필요"]
    coefficients = _COEFFICIENTS
    if coefficients is None:
        return None, ["성인 위험도 계산 준비 중"]
    features = coefficients["features"]
    z_value = (
        coefficients["intercept"]
        + features["age_band"][str(risk_input["age_band"])]
        + features["household_size_band"][str(risk_input["household_size_band"])]
        + features["self_rated_health"][str(risk_input["self_rated_health"])]
    )
    return _sigmoid_percent(z_value), [_ADULT_FACTOR]


def _child_baseline(risk_input: dict) -> tuple[float | None, list[str]]:
    income_band = risk_input.get("income_band")
    if not _is_int_in_range(income_band, 1, 5):
        return None, ["가구 소득 구간 확인 필요"]
    base_points = float(_CHILD_BASE_POINTS[income_band])
    factors = ["가구 소득 구간 반영"]
    if income_band in (1, 2):
        household_size = risk_input.get("household_size")
        if not _is_int_in_range(household_size, 1):
            return None, ["가구원 수 확인 필요"]
        if household_size == 3:
            base_points += 10
        elif household_size >= 4:
            base_points += 20
        factors.append("가구원 수 보정 반영")
    return base_points, factors


def _daily_gap(slots) -> tuple[float | None, list[str]]:
    by_slot: dict[str, list[dict]] = {"LUNCH": [], "DINNER": []}
    if isinstance(slots, list):
        for slot in slots:
            if not isinstance(slot, dict):
                continue
            slot_name = slot.get("meal_slot")
            if slot_name in by_slot:
                by_slot[slot_name].append(slot)
    factors: list[str] = []
    uncovered_count = 0
    unknown = False
    for slot_name in ("LUNCH", "DINNER"):
        label = _SLOT_LABELS[slot_name]
        entries = by_slot[slot_name]
        state = entries[0].get("slot_state") if len(entries) == 1 else None
        if state in _COVERED_STATES:
            continue
        if state in _UNCOVERED_STATES:
            uncovered_count += 1
            factors.append(f"{label} 식사 미확보")
            continue
        unknown = True
        factors.append(f"{label} 일정 확인 필요")
    if unknown:
        return None, factors
    return 100.0 * uncovered_count / 2.0, factors


def predict_week_risk(risk_input, days) -> dict | None:
    """가구 한 곳의 날짜별 위험 지수를 동기로 계산한다. 명세 §2, §3."""
    if not isinstance(risk_input, dict) or not isinstance(days, list):
        return None
    model_type = risk_input.get("risk_model_type")
    if model_type == "ADULT":
        baseline, baseline_factors = _adult_baseline(risk_input)
        weight_baseline, weight_gap = 0.30, 0.70
    elif model_type == "CHILD":
        baseline, baseline_factors = _child_baseline(risk_input)
        weight_baseline, weight_gap = 0.20, 0.80
    else:
        return None
    result: dict[str, dict] = {}
    for row in days:
        if not isinstance(row, dict):
            continue
        date_key = _normalize_date(row.get("date"))
        if date_key is None:
            continue
        gap, gap_factors = _daily_gap(row.get("slots"))
        projected = None
        if baseline is not None and gap is not None:
            projected = round(weight_baseline * baseline + weight_gap * gap)
        factors = list(baseline_factors) + gap_factors
        result[date_key] = {
            "baseline_risk": round(baseline) if baseline is not None else None,
            "projected_risk": projected,
            "factors": factors or None,
        }
    if not result:
        return None
    return result


def _empty_days(days) -> dict:
    empty: dict[str, dict] = {}
    if not isinstance(days, list):
        return empty
    for row in days:
        if not isinstance(row, dict):
            continue
        date_key = _normalize_date(row.get("date"))
        if date_key is None:
            continue
        empty[date_key] = {"baseline_risk": None, "projected_risk": None, "factors": None}
    return empty


async def predict_week_for_display(risk_input, days) -> dict:
    """화면 응답용. 300ms를 넘기거나 실패하면 모든 날짜를 None으로 채운다. 명세 §3.5."""
    display = _empty_days(days)
    if not display:
        return display
    started = time.monotonic()
    try:
        async with asyncio.timeout(_DEADLINE_SECONDS):
            result = await asyncio.to_thread(predict_week_risk, risk_input, days)
    except Exception as error:
        elapsed_ms = (time.monotonic() - started) * 1000.0
        _LOGGER.warning("meal risk unavailable: error_type=%s elapsed_ms=%.1f", type(error).__name__, elapsed_ms)
        return display
    if isinstance(result, dict):
        for date_key in display:
            value = result.get(date_key)
            if isinstance(value, dict):
                display[date_key] = {
                    "baseline_risk": value.get("baseline_risk"),
                    "projected_risk": value.get("projected_risk"),
                    "factors": value.get("factors"),
                }
    return display
