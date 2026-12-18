// 백엔드 응답 모양(명세 §10, app/core/schemas_out.py). 이 문서에 없는 칸을 지어내지 않는다.

export type Role = 'app' | 'admin'
export type MealSlot = 'BREAKFAST' | 'LUNCH' | 'DINNER'
export type ServiceType = 'LUNCHBOX' | 'FREE_MEAL' | 'MEAL_CARD'
export type RiskBand = 'HIGH' | 'MEDIUM' | 'LOW' | 'UNKNOWN'
export type SlotState = 'COVERED_SERVICE' | 'COVERED_SELF' | 'PENDING' | 'PLANNED' | 'GAP'
export type InfoStatus = 'CONFIRMED' | 'DEFAULT' | 'UNKNOWN'

export interface ErrorDetail {
  code: string
  message?: string
  reason?: string
  failed_dates?: FailedDate[]
  existing?: ExistingCover
}

export interface FailedDate {
  date: string
  meal_slot?: MealSlot
  reason: string
}

export interface ExistingCover {
  service_type: ServiceType
  institution_name: string | null
  meal_slot: MealSlot
}

export interface LoginResult {
  access_token: string
  token_type: string
  role: 'BENEFICIARY' | 'ADMIN'
  user_id: number
  household_id: number | null
  display_name: string
}

export interface ClockInfo {
  business_now: string
  business_today: string
  demo_mode: boolean
  demo_auto_login: boolean
}

export interface Slot {
  meal_slot: MealSlot
  need: 'NEED' | 'SELF'
  slot_state: SlotState
  source: string | null
  schedule_id?: number | null
  service_type?: ServiceType | null
  institution_name?: string | null
  status?: string | null
  display_status?: string | null
  delivery_date?: string | null
  is_urgent?: boolean | null
  can_cancel?: boolean | null
  cancel_deadline?: string | null
  deadline_info?: string | null
}

export interface WeekDay {
  date: string
  covered: number
  shortage: number
  planned: number
  pending: number
}

export interface Place {
  place_id: number
  place_name: string
  category: string
  address: string
  dong_name: string
  lat: number
  lng: number
  operating_hours: string | null
  today_menu: string | null
  is_low_sodium: boolean
  is_child_card_ok: boolean
  distance_m: number
  phone: string | null
  tags: unknown
  is_virtual: boolean
}

export interface PlacesResult {
  places: Place[]
  unmet_need_logged: boolean
  message: string | null
}

export interface NextSupport {
  schedule_id: number
  service_type: ServiceType
  service_date: string
  meal_slot: MealSlot
  status: string
  display_status: string
  institution_name: string | null
  delivery_date: string | null
}

export interface Home {
  household_id: number
  dong_name: string
  lat: number
  lng: number
  voucher_balance: number
  monthly_voucher_limit: number
  sos_active: boolean
  checked_today: boolean
  today: { date: string; slots: Slot[] }
  next_support: NextSupport | null
  week: {
    days: unknown[]
    covered_total: number
    shortage_total: number
    denominator: number
  }
  recommended_places: Place[]
}

export interface UnknownRequirement {
  code: string
  label: string
  how_to_confirm: string
}

export interface Policy {
  policy_id: number
  name: string
  service_type: ServiceType
  eligibility: 'ELIGIBLE' | 'UNKNOWN' | 'INELIGIBLE'
  unknown_requirements: UnknownRequirement[]
  source_note: string
}

export interface InstitutionInfo {
  operating_days: InfoStatus
  meal_window: InfoStatus
  capacity: InfoStatus
  apply_deadline: InfoStatus
  cancel_deadline: InfoStatus
  urgent_cutoff: InfoStatus
}

export interface Institution {
  institution_id: number
  service_type: ServiceType
  name: string
  address: string
  phone: string | null
  target_text: string | null
  meal_slot: MealSlot
  meal_start: string | null
  meal_end: string | null
  operating_days: number[] | null
  capacity_per_slot: number | null
  is_virtual: boolean
  data_ref_date: string | null
  info: InstitutionInfo
  links?: { display_issued: boolean; manage_issued: boolean }
}

export interface ScheduleItem {
  schedule_id: number
  service_date: string
  meal_slot: MealSlot
  delivery_date: string | null
  status: string
  display_status: string
  can_cancel: boolean
  cancel_deadline: string | null
  deadline_info: string | null
}

export interface Warning {
  code: string
}

export interface SupportRequestResult {
  support_request_id: number
  service_type: ServiceType
  deduplicated: boolean
  schedules: ScheduleItem[]
  institution: { name: string; target_text: string | null } | null
  warnings: Warning[]
}

export interface ScheduleDay {
  date: string
  covered: number
  shortage: number
  planned: number
  pending: number
  baseline_risk: number | null
  projected_risk: number | null
  factors: string[] | null
  risk_band: RiskBand
  slots: Slot[]
}

export interface ScheduleView {
  household_id: number
  start_date: string
  end_date: string
  denominator: number
  days: ScheduleDay[]
}

export interface HistoryItem {
  schedule_id: number
  support_request_id: number | null
  service_type: ServiceType
  service_date: string
  meal_slot: MealSlot
  delivery_date: string | null
  status: string
  display_status: string
  institution_name: string | null
  place_name: string | null
  is_urgent: boolean
  is_walkin: boolean
  can_cancel: boolean
  cancel_deadline: string | null
  deadline_info: string | null
  requester_role: string | null
  cancelled_by_role: string | null
  cancel_reason_code: string | null
}

export interface HistoryView {
  household_id: number
  start_date: string
  end_date: string
  items: HistoryItem[]
}

export interface MealCheckResult {
  log_id: number
  household_id: number
  check_status: 'GOOD' | 'LOW' | 'SOS'
  sos_active: boolean
  deduplicated: boolean
}

export interface AttendanceResult {
  schedule_id: number
  status: string
  already: boolean
  is_walkin: boolean
  meal_slot: MealSlot
  institution_name: string
}

export interface HouseholdRow {
  household_id: number
  masked_name: string
  dong_name: string
  household_type: 'ELDERLY_ALONE' | 'CHILD_RISK' | 'OTHER'
  baseline_risk: number | null
  today_risk: number | null
  risk_band: RiskBand
  sos_active: boolean
  active_sos_log_id: number | null
  sos_category: 'URGENT_SUPPORT_NEEDED' | 'FOLLOW_UP_NEEDED' | null
  needs_follow_up: boolean
  attended_after_sos: boolean
  today_not_eaten: boolean
  meal_check_needed: boolean
  repeated_no_show: boolean
  has_contact_person: boolean
  pending_request_count: number
  uncovered_meals_7d: number
  next_support_date: string | null
  today_slots: Slot[]
  week_days: WeekDay[]
}

export interface PendingRequest {
  support_request_id: number
  household_id: number
  masked_name: string
  service_type: ServiceType
  request_type: 'ONCE' | 'RECURRING'
  dates: string[]
  first_due_date: string
  created_at: string
  requester_role: string
  eligibility: string
  warnings: Warning[]
}

export interface MealCheckItem {
  schedule_id: number
  household_id: number
  masked_name: string
  dong_name: string
  reason: 'ATTENDANCE_MISSING' | 'URGENT_CANCELLED'
  institution_name: string | null
  meal_slot: MealSlot
  meal_end: string
  has_contact_person: boolean
  sos_active: boolean
  today_risk: number | null
  risk_band: RiskBand
  check_attempts: number
}

export interface RegionalGap {
  dong_name: string
  household_count: number
  active_sos_count: number
  total_places: number
  free_meal_count: number
  low_sodium_count: number
  child_card_count: number
  unmet_need_count: number
}

export interface UnmetNeed {
  unmet_id: number
  dong_name: string
  need_type: 'SEARCH_EMPTY' | 'SOS_EMERGENCY'
  time_slot: 'DAYTIME' | 'NIGHT' | 'WEEKEND'
  search_filter: unknown
  summary: string
  created_at: string
}

export interface RegionalGaps {
  gaps: RegionalGap[]
  recent_unmet_needs: UnmetNeed[]
}

export interface AuditItem {
  audit_id: number
  actor_user_id: number | null
  actor_role: string
  action_type: string
  target_table: string | null
  target_id: number | null
  summary: string
  created_at: string
  actor_name: string | null
  target_label: string | null
}

export interface DisplayPage {
  institution_name: string
  business_date: string
  is_operating_day: boolean
  meal_slot: MealSlot
  meal_start: string
  meal_end: string
  code: string | null
  message: string | null
  demo_notice: boolean
}

export interface ManagePage {
  institution_name: string
  meal_slot: MealSlot
  capacity_per_slot: number | null
  capacity_info_status: InfoStatus
}

export interface MealNeeds {
  household_id: number
  is_default: boolean
  grid: Record<string, Record<MealSlot, 'NEED' | 'SELF'>>
}

export interface Profile {
  household_id: number
  full_name: string
  phone: string
  detail_address: string
  medical_note: string | null
}

export interface RegisterResult {
  household_id: number
  user_id: number
  login_id: string
  initial_password: string
  masked_name: string
  dong_name: string
  lat: number
  lng: number
}

export interface UrgentResult {
  schedule: ScheduleItem
  sos_released: boolean
  household: HouseholdRow
  deadline_info: string
}

export interface ApproveResult {
  support_request_id: number
  schedules: ScheduleItem[]
  household: HouseholdRow
  already: boolean
}

export interface SseEvent {
  name: 'EMERGENCY_SOS' | 'SOS_RESOLVED' | 'SCHEDULE_CHANGED' | string
  data: Record<string, unknown>
}
