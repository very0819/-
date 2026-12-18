import asyncio
import time
from datetime import date

import pytest
from sqlalchemy.exc import OperationalError

from app import sse
from app.core import places
from tests.helpers import *  # noqa: F401,F403


def unmet_count():
    return q("SELECT count(*) AS n FROM unmet_need_logs WHERE need_type = 'SEARCH_EMPTY'")[0]["n"]


def test_T46_home_at_demo_start(client):
    set_clock("2026-12-21T09:30:00+09:00")
    home_a = client.get(f"/api/app/home/{HH_A}", headers=H(login(client, USER_A))).json()
    lunch_a = [slot for slot in home_a["today"]["slots"] if slot["meal_slot"] == "LUNCH"][0]
    assert (lunch_a["slot_state"], lunch_a["service_type"], lunch_a["status"]) == ("COVERED_SERVICE", "LUNCHBOX", "CONFIRMED")
    home_b = client.get(f"/api/app/home/{HH_B}", headers=H(login(client, USER_B))).json()
    lunch_b = [slot for slot in home_b["today"]["slots"] if slot["meal_slot"] == "LUNCH"][0]
    assert (lunch_b["service_type"], lunch_b["status"]) == ("FREE_MEAL", "CONFIRMED")


def test_home_shape(client):
    token = login(client, USER_A)
    home = client.get(f"/api/app/home/{HH_A}", headers=H(token)).json()
    assert set(home) == {
        "household_id", "dong_name", "lat", "lng", "voucher_balance", "monthly_voucher_limit", "sos_active",
        "checked_today", "today", "next_support", "week", "recommended_places",
    }
    assert home["dong_name"] == "필동"
    assert (home["voucher_balance"], home["monthly_voucher_limit"], home["checked_today"]) == (14000, 150000, False)
    assert home["next_support"]["schedule_id"] == 1
    assert home["next_support"]["delivery_date"] == "2026-12-21"
    assert home["week"]["denominator"] == 21
    assert len(home["week"]["days"]) == 7
    assert set(home["week"]["days"][0]) == {
        "date", "covered", "shortage", "planned", "pending", "baseline_risk", "projected_risk", "factors", "risk_band"
    }
    assert home["week"]["covered_total"] + home["week"]["shortage_total"] == 21
    assert len(home["recommended_places"]) <= 3
    assert home["week"]["days"][0]["projected_risk"] == 42
    client.post("/api/app/meal-check", headers=H(token), json={"household_id": HH_A, "check_status": "GOOD"})
    assert client.get(f"/api/app/home/{HH_A}", headers=H(token)).json()["checked_today"] is True


def test_home_next_support_skips_expired_pending(client):
    token = login(client, USER_D)
    q("UPDATE households SET age = 75 WHERE household_id = 4")
    created = client.post(
        "/api/app/support-requests", headers=H(token, new_key()), json=body_once("LUNCHBOX", INST_LB_SINDANG, "2026-12-22")
    )
    assert created.status_code == 200
    assert client.get(f"/api/app/home/{HH_D}", headers=H(token)).json()["next_support"]["status"] == "PENDING"
    set_clock("2026-12-23T10:00:00+09:00")
    assert client.get(f"/api/app/home/{HH_D}", headers=H(token)).json()["next_support"] is None


def test_T37_search_empty_logged(client):
    token = login(client, USER_A)
    before = unmet_count()
    response = client.get("/api/app/places?lat=37.5598&lng=126.9958&radius=1000&category=FREE_MEAL", headers=H(token))
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.json() == {"places": [], "unmet_need_logged": True, "message": "조건에 맞는 등록 식사처가 없습니다"}
    assert unmet_count() == before + 1
    row = q("SELECT dong_name, time_slot, search_filter, summary FROM unmet_need_logs ORDER BY unmet_id DESC LIMIT 1")[0]
    assert row["dong_name"] == "필동"
    assert row["search_filter"] == {"radius": 1000, "category": "FREE_MEAL", "dong_source": "HOME"}
    assert row["summary"] == "필동 반경 1000m 검색 결과 0건"
    assert row["time_slot"] == "DAYTIME"


def test_search_with_dong_filter_and_time_slots(client):
    token = login(client, USER_A)
    result = client.get("/api/app/places?lat=37.5598&lng=126.9958&radius=1000&dong_name=소공동", headers=H(token)).json()
    assert result["unmet_need_logged"] is True
    row = q("SELECT dong_name, search_filter FROM unmet_need_logs ORDER BY unmet_id DESC LIMIT 1")[0]
    assert row["dong_name"] == "소공동"
    assert row["search_filter"] == {"radius": 1000}
    set_clock("2026-12-21T19:00:00+09:00")
    client.get("/api/app/places?lat=37.5598&lng=126.9958&radius=10&category=FREE_MEAL", headers=H(token))
    assert q("SELECT time_slot FROM unmet_need_logs ORDER BY unmet_id DESC LIMIT 1")[0]["time_slot"] == "NIGHT"
    set_clock("2026-12-26T11:00:00+09:00")
    client.get("/api/app/places?lat=37.5598&lng=126.9958&radius=10&category=FREE_MEAL", headers=H(token))
    assert q("SELECT time_slot FROM unmet_need_logs ORDER BY unmet_id DESC LIMIT 1")[0]["time_slot"] == "WEEKEND"


def test_search_results_include_virtual_flag(client):
    token = login(client, USER_C)
    before = unmet_count()
    result = client.get("/api/app/places?lat=37.5612&lng=127.0068&radius=1000&category=MEAL_CARD", headers=H(token)).json()
    assert result["unmet_need_logged"] is False
    assert result["message"] is None
    assert unmet_count() == before
    names = [place["place_name"] for place in result["places"]]
    assert "장충동 도시락 가맹점 (꿈나무카드, 시연)" in names
    first = result["places"][0]
    assert first["is_virtual"] is True
    assert first["phone"] is None
    assert [place["distance_m"] for place in result["places"]] == sorted(place["distance_m"] for place in result["places"])


def test_search_input_validation(client):
    token = login(client, USER_A)
    base = "/api/app/places?lat=37.5&lng=127.0"
    for query in (
        "&radius=0", "&radius=5001", "&radius=1000&category=BAD", "&radius=1000&dong_name=없는동",
    ):
        response = client.get(base + query, headers=H(token))
        assert (response.status_code, response.json()["detail"]["code"]) == (422, "VALIDATION_ERROR"), query
    out_of_range = client.get("/api/app/places?lat=91&lng=127", headers=H(token))
    assert out_of_range.status_code == 422
    assert client.get("/api/app/places?lat=37.5&lng=127.0&radius=5000", headers=H(token)).status_code == 200


def test_T37_home_recommendation_zero_not_logged(client):
    token = login(client, USER_D)
    q("UPDATE households SET lat = 37.9, lng = 127.5 WHERE household_id = 4")
    before = unmet_count()
    home = client.get(f"/api/app/home/{HH_D}", headers=H(token)).json()
    assert home["recommended_places"] == []
    assert unmet_count() == before


def test_T37_db_failure_returns_503(client, monkeypatch):
    token = login(client, USER_A)
    before = unmet_count()

    def broken(*args, **kwargs):
        raise OperationalError("select", {}, Exception("db down"))

    monkeypatch.setattr(places, "place_items", broken)
    response = client.get("/api/app/places?lat=37.5598&lng=126.9958&radius=1000", headers=H(token))
    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "DB_UNAVAILABLE"}}
    assert unmet_count() == before


def test_search_empty_log_failure_rolls_back(client, monkeypatch):
    token = login(client, USER_A)
    before = unmet_count()
    monkeypatch.setattr(places, "_time_slot", lambda: "INVALID_SLOT")
    response = client.get("/api/app/places?lat=37.5598&lng=126.9958&radius=10&category=FREE_MEAL", headers=H(token))
    assert response.status_code == 200
    assert response.json() == {"places": [], "unmet_need_logged": False, "message": "검색 결과 없음, 수요 기록 실패"}
    assert unmet_count() == before


def test_regional_gaps(client):
    admin_token = login(client, ADMIN)
    result = client.get("/api/admin/regional-gaps", headers=H(admin_token)).json()
    assert set(result) == {"gaps", "recent_unmet_needs"}
    first = result["gaps"][0]
    assert set(first) == {
        "dong_name", "household_count", "active_sos_count", "total_places", "free_meal_count",
        "low_sodium_count", "child_card_count", "unmet_need_count",
    }
    ordering = [(-row["unmet_need_count"], -row["active_sos_count"], row["dong_name"]) for row in result["gaps"]]
    assert ordering == sorted(ordering)
    assert result["gaps"][0]["dong_name"] == "필동"
    assert len(result["recent_unmet_needs"]) == 1
    assert result["recent_unmet_needs"][0]["need_type"] == "SEARCH_EMPTY"
    assert client.get("/api/admin/regional-gaps", headers=H(login(client, USER_A))).status_code == 403


def test_T40_events_published_after_commit(client):
    admin_queue = sse.subscribe("admin")
    household_queue = sse.subscribe(f"household:{HH_D}")
    token = login(client, USER_D)
    response = client.post(
        "/api/app/support-requests", headers=H(token, new_key()), json=body_once("FREE_MEAL", INST_FM_SINDANG, "2026-12-21")
    )
    assert response.status_code == 200
    for queue in (admin_queue, household_queue):
        message = queue.get_nowait()
        assert message.startswith("event: SCHEDULE_CHANGED\n")
        assert '"change": "CREATED"' in message
        assert queue.empty()
    failed = client.post(
        "/api/app/support-requests", headers=H(token, new_key()), json=body_once("FREE_MEAL", INST_FM_SINDANG, "2026-12-21")
    )
    assert failed.status_code == 409
    assert admin_queue.empty()
    client.post(
        "/api/app/meal-check", headers=H(token, new_key()), json={"household_id": HH_D, "check_status": "SOS"}
    )
    assert admin_queue.get_nowait().startswith("event: EMERGENCY_SOS")
    assert household_queue.empty()


def test_T40_supersede_event_and_rest_matches_db(client):
    admin_queue = sse.subscribe("admin")
    token_c = login(client, USER_C)
    client.post("/api/app/support-requests", headers=H(token_c, new_key()), json=body_once("MEAL_CARD", None, "2026-12-22"))
    admin_queue.get_nowait()
    set_clock("2026-12-22T11:40:00+09:00")
    client.post(
        "/api/app/attendance", headers=H(token_c),
        json={"institution_id": INST_FM_SINDANG, "code": attendance_code(INST_FM_SINDANG, date(2026, 12, 22))},
    )
    messages = [admin_queue.get_nowait(), admin_queue.get_nowait()]
    assert ['"change": "ATTENDED"' in messages[0], '"change": "SUPERSEDED"' in messages[1]] == [True, True]
    history = client.get("/api/app/schedules?start_date=2026-12-22&end_date=2026-12-22", headers=H(token_c)).json()
    db_rows = q("SELECT schedule_id, status FROM support_schedules WHERE household_id = 3 AND service_date = '2026-12-22'")
    assert {(item["schedule_id"], item["status"]) for item in history["items"]} == {
        (row["schedule_id"], row["status"]) for row in db_rows
    }


def test_sse_endpoints_auth(client):
    assert client.get("/api/sse/admin").status_code == 401
    assert client.get("/api/sse/admin", headers=H(login(client, USER_A))).status_code == 403
    assert client.get(f"/api/sse/app/{HH_B}", headers=H(login(client, USER_A))).status_code == 403


@pytest.mark.anyio
async def test_sse_stream_delivers_heartbeat_and_closes_on_expiry():
    expiry = int(time.time()) + 2
    stream = sse.stream("admin", expiry)
    assert await stream.__anext__() == ": connected\n\n"
    await sse.publish_event("admin", "SOS_RESOLVED", {"household_id": 1, "log_id": 2})
    message = await stream.__anext__()
    assert message.startswith("event: SOS_RESOLVED\n")
    with pytest.raises(StopAsyncIteration):
        for _ in range(10):
            await asyncio.wait_for(stream.__anext__(), timeout=5)
    assert sse.subscriber_count("admin") == 0


@pytest.mark.anyio
async def test_sse_full_queue_closes_only_that_subscriber(monkeypatch):
    monkeypatch.setattr("app.core.settings.SSE_QUEUE_SIZE", 2)
    slow = sse.subscribe("admin")
    healthy = sse.subscribe("admin")
    for index in range(3):
        await sse.publish_event("admin", "SCHEDULE_CHANGED", {"n": index})
        healthy.get_nowait() if index < 2 else None
    assert sse.subscriber_count("admin") == 1
    drained = [slow.get_nowait() for _ in range(slow.qsize())]
    assert drained[-1] is sse._CLOSE
    sse.reset_subscribers()


@pytest.mark.anyio
async def test_send_events_swallows_failures(monkeypatch):
    async def explode(channel, event, data):
        raise RuntimeError("queue gone")

    monkeypatch.setattr(sse, "publish_event", explode)
    await sse.send_events([("admin", "SCHEDULE_CHANGED", {})])
