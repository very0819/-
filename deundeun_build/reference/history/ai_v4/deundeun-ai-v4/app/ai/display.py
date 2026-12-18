"""Adapt a risk prediction to the home and schedule responses."""

import asyncio
import logging
from time import perf_counter

from .service import _date_key, predict_week_risk

_DEADLINE_SECONDS = 0.300
_RISK_FIELDS = ("baseline_risk", "projected_risk", "factors")
_logger = logging.getLogger(__name__)


async def predict_week_for_display(risk_input: dict, days: list[dict]) -> dict:
    """Keep the core response usable if the prediction is late or unavailable."""
    display = {}
    for day in days:
        if not isinstance(day, dict):
            continue
        key = _date_key(day.get("date"))
        if key is not None:
            display[key] = dict.fromkeys(_RISK_FIELDS)
    if not display:
        return display

    start = perf_counter()
    try:
        async with asyncio.timeout(_DEADLINE_SECONDS):
            predictions = await asyncio.to_thread(predict_week_risk, risk_input, days)
    except Exception as error:
        _logger.warning(
            "meal risk unavailable: error_type=%s elapsed_ms=%.1f",
            type(error).__name__,
            (perf_counter() - start) * 1000,
        )
        return display

    if isinstance(predictions, dict):
        for key, fields in display.items():
            prediction = predictions.get(key)
            if isinstance(prediction, dict):
                fields.update({field: prediction.get(field) for field in _RISK_FIELDS})
    return display
