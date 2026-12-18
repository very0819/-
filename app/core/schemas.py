"""요청 Pydantic 모델. 모두 extra="forbid"."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

ServiceType = Literal["LUNCHBOX", "FREE_MEAL", "MEAL_CARD"]
MealSlot = Literal["BREAKFAST", "LUNCH", "DINNER"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginIn(StrictModel):
    login_id: str
    password: str


class SupportRequestIn(StrictModel):
    service_type: ServiceType
    request_type: Literal["ONCE", "RECURRING"]
    institution_id: int | None = None
    place_id: int | None = None
    start_date: date
    end_date: date
    repeat_days: list[int] = []
    meal_slot: MealSlot


class AdminSupportRequestIn(SupportRequestIn):
    household_id: int


class ApproveIn(StrictModel):
    support_request_id: int


class RejectIn(StrictModel):
    support_request_id: int
    reason_code: Literal["INELIGIBLE", "NOT_AVAILABLE", "DUPLICATE", "OTHER"]


class UrgentIn(StrictModel):
    household_id: int
    institution_id: int
    reviewed_sos_log_id: int | None = None
    eligibility_exception: bool = False
    reason_code: Literal["SOS_RESPONSE", "DELIVERY_FAILED", "OTHER"] | None = None


class AdminCancelIn(StrictModel):
    reason_code: Literal["USER_REQUEST", "NOT_AVAILABLE", "OTHER"] | None = None


class MealCheckIn(StrictModel):
    household_id: int
    check_status: Literal["GOOD", "LOW", "SOS"]


class FollowUpIn(StrictModel):
    outcome: Literal["NO_CONTACT", "REFERRED", "RESOLVED"]


class AttendanceIn(StrictModel):
    institution_id: int
    code: str


class MealCheckResultIn(StrictModel):
    outcome: Literal["ATE", "NOT_EATEN", "NO_CONTACT"]


class MealNeedsIn(StrictModel):
    grid: dict


class LinkIssueIn(StrictModel):
    kind: Literal["DISPLAY", "MANAGE"]


class CapacityIn(StrictModel):
    capacity_per_slot: int | None = None


class ClockIn(StrictModel):
    business_now: datetime


class HouseholdRegisterIn(StrictModel):
    full_name: str
    phone: str
    detail_address: str
    medical_note: str | None = None
    dong_name: str
    household_type: Literal["ELDERLY_ALONE", "CHILD_RISK", "OTHER"]
    age: int
    household_size: int
    recognized_income: int | None = None
    has_mobility_issue: bool | None = None
    disability_severity: Literal["NONE", "MILD", "SEVERE"]
    has_child_meal_risk: bool | None = None
    has_contact_person: bool = False
    voucher_balance: int | None = None
    monthly_voucher_limit: int | None = None
    income_band: int | None = None
    self_rated_health: int | None = None
