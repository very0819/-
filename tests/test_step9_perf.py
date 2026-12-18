import statistics
import time

import pytest

from app import sse
from tests.helpers import *  # noqa: F401,F403

SAMPLES = 30


def p95(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))]


@pytest.mark.perf
def test_places_search_p95(client):
    token = login(client, USER_A)
    path = "/api/app/places?lat=37.5598&lng=126.9958&radius=1000"
    client.get(path, headers=H(token))
    function_ms = []
    request_ms = []
    for _ in range(SAMPLES):
        started = time.perf_counter()
        response = client.get(path, headers=H(token))
        request_ms.append((time.perf_counter() - started) * 1000)
        assert response.status_code == 200
        started = time.perf_counter()
        q("SELECT place_id FROM fn_nearby_meal_places(37.5598, 126.9958, 1000, NULL)")
        function_ms.append((time.perf_counter() - started) * 1000)
    print(f"\nplaces function p95={p95(function_ms):.1f}ms request p95={p95(request_ms):.1f}ms "
          f"mean={statistics.mean(request_ms):.1f}ms samples={SAMPLES} places=7 workers=1 local-postgres warm")
    assert p95(request_ms) <= 100


@pytest.mark.perf
def test_sse_delivery_p95(client):
    admin_queue = sse.subscribe("admin")
    token = login(client, USER_D)
    elapsed = []
    for _ in range(SAMPLES):
        started = time.perf_counter()
        response = client.post(
            "/api/app/meal-check", headers=H(token, new_key()), json={"household_id": HH_D, "check_status": "SOS"}
        )
        assert response.status_code == 200
        message = admin_queue.get_nowait()
        elapsed.append(time.perf_counter() - started)
        assert message.startswith("event: EMERGENCY_SOS")
    print(f"\nsse p95={p95(elapsed) * 1000:.1f}ms samples={SAMPLES} errors=0 missing=0")
    assert p95(elapsed) <= 1.0
