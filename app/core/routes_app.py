"""수혜자(BENEFICIARY) 경로. 본인 가구만 접근한다. 명세 §10.1, §10.2."""

from datetime import date

from fastapi import APIRouter, Depends, Header, Query, Response
from starlette.concurrency import run_in_threadpool

from app import database, sse
from app.auth import CurrentUser, require_beneficiary, require_household
from app.core import approvals, attendance, clock, history, home, institutions, places, policies, risk, schedule, sos
from app.core import requests as requests_service
from app.core.schemas import AttendanceIn, MealCheckIn, SupportRequestIn
from app.core.schemas_out import (
    AttendanceOut,
    CancelOut,
    HistoryOut,
    HomeOut,
    InstitutionOut,
    MealCheckOut,
    PlacesOut,
    PolicyOut,
    ScheduleOut,
    SupportRequestOut,
)

router = APIRouter(prefix="/api/app")


def _read(function, *args):
    def runner():
        with database.new_session() as db:
            return function(db, *args)

    return run_in_threadpool(runner)


@router.get("/home/{household_id}", response_model=HomeOut)
async def home_view(household_id: int, user: CurrentUser = Depends(require_beneficiary)):
    """명세 §10.1의 7번."""
    require_household(user, household_id)
    return await home.build_home(household_id)


@router.post("/meal-check", response_model=MealCheckOut)
async def meal_check(
    body: MealCheckIn,
    user: CurrentUser = Depends(require_beneficiary),
    idem: str | None = Header(None, alias="Idempotency-Key"),
):
    """명세 §10.1의 8번. SOS일 때만 Idempotency-Key가 필수다."""
    result, events = await run_in_threadpool(sos.record_meal_check, user, body.household_id, body.check_status, idem)
    await sse.send_events(events)
    return result


@router.get("/places", response_model=PlacesOut)
async def search_places(
    response: Response,
    lat: float,
    lng: float,
    radius: int = Query(1000),
    category: str | None = None,
    dong_name: str | None = None,
    user: CurrentUser = Depends(require_beneficiary),
):
    """명세 §10.1의 10번."""
    response.headers["Cache-Control"] = "no-store"
    return await run_in_threadpool(places.search_places, user, lat, lng, radius, category, dong_name)


@router.post("/support-requests", response_model=SupportRequestOut)
async def create_support_request_app(
    body: SupportRequestIn,
    user: CurrentUser = Depends(require_beneficiary),
    idem: str | None = Header(None, alias="Idempotency-Key"),
):
    """N1."""
    result, events = await run_in_threadpool(requests_service.create_request, user, body, idem, None)
    await sse.send_events(events)
    return result


@router.post("/schedules/{schedule_id}/cancel", response_model=CancelOut)
async def cancel_schedule(schedule_id: int, user: CurrentUser = Depends(require_beneficiary)):
    """N7."""
    result, events = await run_in_threadpool(approvals.cancel_schedule, user, schedule_id, None)
    await sse.send_events(events)
    return result


def _own_schedule(household_id: int, start_date, end_date) -> tuple[dict, dict | None]:
    start, end = schedule.resolve_range(start_date, end_date, 7)
    with database.new_session() as db:
        data = schedule.get_support_schedule(db, household_id, start, end)
        risk_input = risk.fetch_risk_inputs(db, [household_id]).get(household_id)
    return data, risk_input


@router.get("/schedule", response_model=ScheduleOut)
async def my_schedule(
    start_date: date | None = None, end_date: date | None = None, user: CurrentUser = Depends(require_beneficiary)
):
    """N9. 위험 칸은 비동기 어댑터(300ms)로 채운다."""
    data, risk_input = await run_in_threadpool(_own_schedule, user.household_id, start_date, end_date)
    data["days"] = await risk.attach_risk(risk_input, data["days"], clock.business_today())
    return data


def _own_history(household_id: int, start_date, end_date) -> dict:
    start, end = schedule.resolve_range(start_date, end_date, 14)
    with database.new_session() as db:
        return history.list_history(db, household_id, start, end)


@router.get("/schedules", response_model=HistoryOut)
async def my_history(
    start_date: date | None = None, end_date: date | None = None, user: CurrentUser = Depends(require_beneficiary)
):
    """N29."""
    return await run_in_threadpool(_own_history, user.household_id, start_date, end_date)


@router.get("/policies", response_model=list[PolicyOut])
async def my_policies(user: CurrentUser = Depends(require_beneficiary)):
    """N11. ELIGIBLE과 UNKNOWN만."""
    return await _read(policies.policy_list, user.household_id, False)


@router.get("/institutions", response_model=list[InstitutionOut])
async def my_institutions(
    service_type: str | None = None,
    lat: float | None = None,
    lng: float | None = None,
    user: CurrentUser = Depends(require_beneficiary),
):
    """N13."""
    return await _read(lambda db, *_: institutions.list_institutions(db, service_type, lat, lng))


@router.post("/attendance", response_model=AttendanceOut)
async def attend(body: AttendanceIn, user: CurrentUser = Depends(require_beneficiary)):
    """N19."""
    result, events = await run_in_threadpool(attendance.record_attendance, user, body.institution_id, body.code)
    await sse.send_events(events)
    return result
