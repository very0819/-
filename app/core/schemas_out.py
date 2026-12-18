"""응답 Pydantic 모델. 명세에 있는 필드 이름만 쓴다."""

from datetime import date, datetime, time
from typing import Any

from pydantic import BaseModel


class LoginOut(BaseModel):
    access_token: str
    token_type: str
    role: str
    user_id: int
    household_id: int | None
    display_name: str


class HealthOut(BaseModel):
    status: str


class ClockOut(BaseModel):
    business_now: datetime
    business_today: date
    demo_mode: bool
    demo_auto_login: bool


class ForceLogoutOut(BaseModel):
    household_id: int
    token_version: int


class RegisterOut(BaseModel):
    household_id: int
    user_id: int
    login_id: str
    initial_password: str
    masked_name: str
    dong_name: str
    lat: float
    lng: float


class ResetPasswordOut(BaseModel):
    household_id: int
    login_id: str
    new_password: str
    token_version: int


class ProfileOut(BaseModel):
    household_id: int
    full_name: str
    phone: str
    detail_address: str
    medical_note: str | None


class AuditItemOut(BaseModel):
    audit_id: int
    actor_user_id: int | None
    actor_role: str
    action_type: str
    target_table: str | None
    target_id: int | None
    summary: str
    created_at: datetime
    actor_name: str | None
    target_label: str | None


class UnknownRequirementOut(BaseModel):
    code: str
    label: str
    how_to_confirm: str


class PolicyOut(BaseModel):
    policy_id: int
    name: str
    service_type: str
    eligibility: str
    unknown_requirements: list[UnknownRequirementOut]
    source_note: str


class InstitutionInfoOut(BaseModel):
    operating_days: str
    meal_window: str
    capacity: str
    apply_deadline: str
    cancel_deadline: str
    urgent_cutoff: str


class InstitutionLinksOut(BaseModel):
    display_issued: bool
    manage_issued: bool


class InstitutionOut(BaseModel):
    institution_id: int
    service_type: str
    name: str
    address: str
    phone: str | None
    target_text: str | None
    meal_slot: str
    meal_start: time | None
    meal_end: time | None
    operating_days: list[int] | None
    capacity_per_slot: int | None
    is_virtual: bool
    data_ref_date: date | None
    info: InstitutionInfoOut


class AdminInstitutionOut(InstitutionOut):
    links: InstitutionLinksOut


class WarningOut(BaseModel):
    code: str


class ScheduleItemOut(BaseModel):
    schedule_id: int
    service_date: date
    meal_slot: str
    delivery_date: date | None
    status: str
    display_status: str
    can_cancel: bool
    cancel_deadline: datetime | None
    deadline_info: str | None


class RequestInstitutionOut(BaseModel):
    name: str
    target_text: str | None


class SupportRequestOut(BaseModel):
    support_request_id: int
    service_type: str
    deduplicated: bool
    schedules: list[ScheduleItemOut]
    institution: RequestInstitutionOut | None
    warnings: list[WarningOut]


class PendingRequestOut(BaseModel):
    support_request_id: int
    household_id: int
    masked_name: str
    service_type: str
    request_type: str
    dates: list[date]
    first_due_date: date
    created_at: datetime
    requester_role: str
    eligibility: str
    warnings: list[WarningOut]


class SlotOut(BaseModel):
    meal_slot: str
    need: str
    slot_state: str
    source: str | None
    schedule_id: int | None = None
    service_type: str | None = None
    institution_name: str | None = None
    status: str | None = None
    display_status: str | None = None
    delivery_date: date | None = None
    is_urgent: bool | None = None
    can_cancel: bool | None = None
    cancel_deadline: datetime | None = None
    deadline_info: str | None = None


class WeekDayOut(BaseModel):
    date: date
    covered: int
    shortage: int
    planned: int
    pending: int


class HouseholdRowOut(BaseModel):
    household_id: int
    masked_name: str
    dong_name: str
    household_type: str
    baseline_risk: int | None
    today_risk: int | None
    risk_band: str
    sos_active: bool
    active_sos_log_id: int | None
    sos_category: str | None
    needs_follow_up: bool
    attended_after_sos: bool
    today_not_eaten: bool
    meal_check_needed: bool
    repeated_no_show: bool
    has_contact_person: bool
    pending_request_count: int
    uncovered_meals_7d: int
    next_support_date: date | None
    today_slots: list[SlotOut]
    week_days: list[WeekDayOut]


class ApproveOut(BaseModel):
    support_request_id: int
    schedules: list[ScheduleItemOut]
    household: HouseholdRowOut
    already: bool


class RejectOut(BaseModel):
    support_request_id: int
    schedules: list[ScheduleItemOut]
    already: bool


class UrgentOut(BaseModel):
    schedule: ScheduleItemOut
    sos_released: bool
    household: HouseholdRowOut
    deadline_info: str


class CancelOut(BaseModel):
    schedule_id: int
    status: str
    display_status: str
    already: bool


class ScheduleDayOut(BaseModel):
    date: date
    covered: int
    shortage: int
    planned: int
    pending: int
    baseline_risk: int | None
    projected_risk: int | None
    factors: list[str] | None
    risk_band: str
    slots: list[SlotOut]


class ScheduleOut(BaseModel):
    household_id: int
    start_date: date
    end_date: date
    denominator: int
    days: list[ScheduleDayOut]


class HistoryItemOut(BaseModel):
    schedule_id: int
    support_request_id: int | None
    service_type: str
    service_date: date
    meal_slot: str
    delivery_date: date | None
    status: str
    display_status: str
    institution_name: str | None
    place_name: str | None
    is_urgent: bool
    is_walkin: bool
    can_cancel: bool
    cancel_deadline: datetime | None
    deadline_info: str | None
    requester_role: str | None
    cancelled_by_role: str | None
    cancel_reason_code: str | None


class HistoryOut(BaseModel):
    household_id: int
    start_date: date
    end_date: date
    items: list[HistoryItemOut]


class MealCheckOut(BaseModel):
    log_id: int
    household_id: int
    check_status: str
    sos_active: bool
    deduplicated: bool


class FollowUpOut(BaseModel):
    household_id: int
    log_id: int
    outcome: str
    sos_active: bool
    needs_follow_up: bool


class PlaceOut(BaseModel):
    place_id: int
    place_name: str
    category: str
    address: str
    dong_name: str
    lat: float
    lng: float
    operating_hours: str | None
    today_menu: str | None
    is_low_sodium: bool
    is_child_card_ok: bool
    distance_m: int
    phone: str | None
    tags: Any
    is_virtual: bool


class PlacesOut(BaseModel):
    places: list[PlaceOut]
    unmet_need_logged: bool
    message: str | None


class NextSupportOut(BaseModel):
    schedule_id: int
    service_type: str
    service_date: date
    meal_slot: str
    status: str
    display_status: str
    institution_name: str | None
    delivery_date: date | None


class HomeTodayOut(BaseModel):
    date: date
    slots: list[SlotOut]


class HomeWeekDayOut(BaseModel):
    date: date
    covered: int
    shortage: int
    planned: int
    pending: int
    baseline_risk: int | None
    projected_risk: int | None
    factors: list[str] | None
    risk_band: str


class HomeWeekOut(BaseModel):
    days: list[HomeWeekDayOut]
    covered_total: int
    shortage_total: int
    denominator: int


class HomeOut(BaseModel):
    household_id: int
    dong_name: str
    lat: float
    lng: float
    voucher_balance: int
    monthly_voucher_limit: int
    sos_active: bool
    checked_today: bool
    today: HomeTodayOut
    next_support: NextSupportOut | None
    week: HomeWeekOut
    recommended_places: list[PlaceOut]


class RegionalGapOut(BaseModel):
    dong_name: str
    household_count: int
    active_sos_count: int
    total_places: int
    free_meal_count: int
    low_sodium_count: int
    child_card_count: int
    unmet_need_count: int


class UnmetNeedOut(BaseModel):
    unmet_id: int
    dong_name: str
    need_type: str
    time_slot: str
    search_filter: Any
    summary: str
    created_at: datetime


class RegionalGapsOut(BaseModel):
    gaps: list[RegionalGapOut]
    recent_unmet_needs: list[UnmetNeedOut]


class AttendanceOut(BaseModel):
    schedule_id: int
    status: str
    already: bool
    is_walkin: bool
    meal_slot: str
    institution_name: str


class IssuedLinkOut(BaseModel):
    institution_id: int
    kind: str
    token: str
    page_path: str


class DisplayPageOut(BaseModel):
    institution_name: str
    business_date: date
    is_operating_day: bool
    meal_slot: str
    meal_start: time
    meal_end: time
    code: str | None
    message: str | None
    demo_notice: bool


class ManageOut(BaseModel):
    institution_name: str
    meal_slot: str
    capacity_per_slot: int | None
    capacity_info_status: str


class MealCheckItemOut(BaseModel):
    schedule_id: int
    household_id: int
    masked_name: str
    dong_name: str
    reason: str
    institution_name: str | None
    meal_slot: str
    meal_end: time
    has_contact_person: bool
    sos_active: bool
    today_risk: int | None
    risk_band: str
    check_attempts: int


class MealCheckResultOut(BaseModel):
    schedule_id: int
    status: str
    check_outcome: str | None
    check_attempts: int
    in_list: bool


class MealNeedsOut(BaseModel):
    household_id: int
    is_default: bool
    grid: dict
