"""관제(ADMIN) 경로. 명세 §10.1, §10.2. 서비스 함수는 동기이므로 run_in_threadpool로 돌린다."""

from datetime import date

from fastapi import APIRouter, Depends, Header, Query, Response
from sqlalchemy import text
from starlette.concurrency import run_in_threadpool

from app import auth, database, sse
from app.auth import CurrentUser, require_admin
from app.core import (
    approvals,
    history,
    home,
    households,
    institutions,
    links,
    policies,
    schedule,
    sos,
)
from app.core import requests as requests_service
from app.core.errors import ApiError
from app.core.schemas import (
    AdminCancelIn,
    AdminSupportRequestIn,
    ApproveIn,
    FollowUpIn,
    HouseholdRegisterIn,
    LinkIssueIn,
    MealCheckResultIn,
    MealNeedsIn,
    RejectIn,
    UrgentIn,
)
from app.core.schemas_out import (
    AdminInstitutionOut,
    ApproveOut,
    AuditItemOut,
    CancelOut,
    FollowUpOut,
    ForceLogoutOut,
    HistoryOut,
    HouseholdRowOut,
    IssuedLinkOut,
    MealCheckItemOut,
    MealCheckResultOut,
    MealNeedsOut,
    PendingRequestOut,
    PolicyOut,
    ProfileOut,
    RegionalGapsOut,
    RegisterOut,
    RejectOut,
    ResetPasswordOut,
    ScheduleOut,
    SupportRequestOut,
    UrgentOut,
)

router = APIRouter(prefix="/api/admin")


def _read(function, *args):
    """읽기 전용 서비스 호출용 세션 래퍼."""

    def runner():
        with database.new_session() as db:
            return function(db, *args)

    return run_in_threadpool(runner)


@router.get("/regional-gaps", response_model=RegionalGapsOut)
async def regional_gaps(admin: CurrentUser = Depends(require_admin)):
    """명세 §10.1의 3번."""
    return await run_in_threadpool(home.regional_gaps)


@router.get("/households", response_model=list[HouseholdRowOut])
async def list_households(admin: CurrentUser = Depends(require_admin)):
    """명세 §10.1의 4번."""
    return await run_in_threadpool(home.control_list)


@router.post("/households", response_model=RegisterOut)
async def register_household(
    body: HouseholdRegisterIn,
    response: Response,
    admin: CurrentUser = Depends(require_admin),
):
    """N27."""
    response.headers["Cache-Control"] = "no-store"
    return await run_in_threadpool(households.register_household, admin, body)


@router.get("/households/{household_id}/profile", response_model=ProfileOut)
async def profile(household_id: int, response: Response, admin: CurrentUser = Depends(require_admin)):
    """명세 §10.1의 5번."""
    response.headers["Cache-Control"] = "no-store"
    return await run_in_threadpool(households.get_profile, admin, household_id)


@router.get("/audit-logs", response_model=list[AuditItemOut])
async def audit_logs(admin: CurrentUser = Depends(require_admin)):
    """명세 §10.1의 6번."""
    return await _read(households.list_audit_logs)


@router.post("/households/{household_id}/reset-password", response_model=ResetPasswordOut)
async def reset_password(household_id: int, response: Response, admin: CurrentUser = Depends(require_admin)):
    """N28."""
    response.headers["Cache-Control"] = "no-store"
    return await run_in_threadpool(households.reset_password, admin, household_id)


@router.post("/households/{household_id}/force-logout", response_model=ForceLogoutOut)
async def force_logout(household_id: int, admin: CurrentUser = Depends(require_admin)):
    """N24."""
    return await run_in_threadpool(auth.force_logout, admin, household_id)


@router.get("/households/{household_id}/policies", response_model=list[PolicyOut])
async def household_policies(household_id: int, admin: CurrentUser = Depends(require_admin)):
    """N12. INELIGIBLE도 포함한다."""
    return await _read(policies.policy_list, household_id, True)


@router.get("/households/{household_id}/meal-needs", response_model=MealNeedsOut)
async def get_meal_needs(household_id: int, admin: CurrentUser = Depends(require_admin)):
    """N22."""
    return await _read(schedule.get_meal_needs, household_id)


@router.put("/households/{household_id}/meal-needs", response_model=MealNeedsOut)
async def put_meal_needs(household_id: int, body: MealNeedsIn, admin: CurrentUser = Depends(require_admin)):
    """N23."""
    result, events = await run_in_threadpool(schedule.set_meal_needs, admin, household_id, body.grid)
    await sse.send_events(events)
    return result


def _admin_schedule(household_id: int, start_date, end_date) -> tuple[dict, dict | None]:
    start, end = schedule.resolve_range(start_date, end_date, 7)
    with database.new_session() as db:
        exists = db.execute(
            text("SELECT 1 FROM households WHERE household_id = :id"), {"id": household_id}
        ).first()
        if exists is None:
            raise ApiError(404, "NOT_FOUND")
        data = schedule.get_support_schedule(db, household_id, start, end)
        from app.core import risk

        risk_input = risk.fetch_risk_inputs(db, [household_id]).get(household_id)
    return data, risk_input


@router.get("/households/{household_id}/schedule", response_model=ScheduleOut)
async def household_schedule(
    household_id: int,
    start_date: date | None = None,
    end_date: date | None = None,
    admin: CurrentUser = Depends(require_admin),
):
    """N10. 위험 칸은 비동기 어댑터(300ms)로 채운다."""
    from app.core import clock, risk

    data, risk_input = await run_in_threadpool(_admin_schedule, household_id, start_date, end_date)
    data["days"] = await risk.attach_risk(risk_input, data["days"], clock.business_today())
    return data


def _admin_history(household_id: int, start_date, end_date) -> dict:
    start, end = schedule.resolve_range(start_date, end_date, 14)
    with database.new_session() as db:
        exists = db.execute(
            text("SELECT 1 FROM households WHERE household_id = :id"), {"id": household_id}
        ).first()
        if exists is None:
            raise ApiError(404, "NOT_FOUND")
        return history.list_history(db, household_id, start, end)


@router.get("/households/{household_id}/schedules", response_model=HistoryOut)
async def household_history(
    household_id: int,
    start_date: date | None = None,
    end_date: date | None = None,
    admin: CurrentUser = Depends(require_admin),
):
    """N30."""
    return await run_in_threadpool(_admin_history, household_id, start_date, end_date)


@router.get("/support-requests", response_model=list[PendingRequestOut])
async def pending_requests(status: str = Query("PENDING"), admin: CurrentUser = Depends(require_admin)):
    """N3. status는 PENDING만 쓴다."""
    if status != "PENDING":
        raise ApiError(422, "VALIDATION_ERROR", message="status는 PENDING만 가능합니다")
    return await _read(approvals.list_pending_requests)


@router.post("/support-requests", response_model=SupportRequestOut)
async def create_support_request_admin(
    body: AdminSupportRequestIn,
    admin: CurrentUser = Depends(require_admin),
    idem: str | None = Header(None, alias="Idempotency-Key"),
):
    """N2."""
    result, events = await run_in_threadpool(requests_service.create_request, admin, body, idem, body.household_id)
    await sse.send_events(events)
    return result


@router.post("/supports/approve", response_model=ApproveOut)
async def approve(body: ApproveIn, admin: CurrentUser = Depends(require_admin)):
    """N4."""
    result, events = await run_in_threadpool(approvals.approve, admin, body.support_request_id)
    await sse.send_events(events)
    return result


@router.post("/supports/reject", response_model=RejectOut)
async def reject(body: RejectIn, admin: CurrentUser = Depends(require_admin)):
    """N5."""
    result, events = await run_in_threadpool(approvals.reject, admin, body.support_request_id, body.reason_code)
    await sse.send_events(events)
    return result


@router.post("/supports/urgent", response_model=UrgentOut)
async def urgent(
    body: UrgentIn,
    admin: CurrentUser = Depends(require_admin),
    idem: str | None = Header(None, alias="Idempotency-Key"),
):
    """N6."""
    result, events = await run_in_threadpool(sos.create_urgent, admin, body, idem)
    await sse.send_events(events)
    return result


@router.post("/schedules/{schedule_id}/cancel", response_model=CancelOut)
async def cancel_schedule(
    schedule_id: int, body: AdminCancelIn | None = None, admin: CurrentUser = Depends(require_admin)
):
    """N8."""
    reason_code = body.reason_code if body is not None else None
    result, events = await run_in_threadpool(approvals.cancel_schedule, admin, schedule_id, reason_code)
    await sse.send_events(events)
    return result


@router.post("/households/{household_id}/sos/{log_id}/follow-up", response_model=FollowUpOut)
async def follow_up(household_id: int, log_id: int, body: FollowUpIn, admin: CurrentUser = Depends(require_admin)):
    """명세 §10.1의 9번."""
    result, events = await run_in_threadpool(sos.follow_up, admin, household_id, log_id, body.outcome)
    await sse.send_events(events)
    return result


@router.get("/institutions", response_model=list[AdminInstitutionOut])
async def list_institutions(
    service_type: str | None = None,
    lat: float | None = None,
    lng: float | None = None,
    admin: CurrentUser = Depends(require_admin),
):
    """N14."""
    return await _read(
        lambda db, *_: institutions.list_institutions(db, service_type, lat, lng, with_links=True)
    )


@router.post("/institutions/{institution_id}/links", response_model=IssuedLinkOut)
async def issue_link(
    institution_id: int, body: LinkIssueIn, response: Response, admin: CurrentUser = Depends(require_admin)
):
    """N15. 토큰 원문은 이 응답에서만 보여 준다."""
    response.headers["Cache-Control"] = "no-store"
    return await run_in_threadpool(links.issue_link, admin, institution_id, body.kind)


@router.get("/meal-checks", response_model=list[MealCheckItemOut])
async def meal_checks(admin: CurrentUser = Depends(require_admin)):
    """N20."""
    return await _read(schedule.list_meal_checks)


@router.post("/meal-checks/{schedule_id}/result", response_model=MealCheckResultOut)
async def meal_check_result(schedule_id: int, body: MealCheckResultIn, admin: CurrentUser = Depends(require_admin)):
    """N21."""
    result, events = await run_in_threadpool(schedule.record_meal_check_result, admin, schedule_id, body.outcome)
    await sse.send_events(events)
    return result
