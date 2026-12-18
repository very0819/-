// 값 → 화면 문구. 05_FRONTEND.md §7(오류), §8(값)이 원문이다.
import type { ExistingCover, FailedDate, MealSlot, RiskBand, ServiceType, SlotState } from './types'

/* §2.2 로그인 401 안내 */
export const LOGIN_NOTICE: Record<string, string> = {
  TOKEN_EXPIRED: '로그인 기간이 끝났어요. 다시 로그인해 주세요',
  TOKEN_REVOKED: '담당자가 로그아웃시켰어요. 다시 로그인해 주세요',
  UNAUTHORIZED: '다시 로그인해 주세요',
}
export const LOGIN_WRONG = '아이디 또는 비밀번호가 맞지 않아요'
export const LOGIN_LOCKED = '여러 번 틀려서 10분 동안 로그인할 수 없어요'

/* §7.1 공통·입력 */
const COMMON_ERRORS: Record<string, string> = {
  INVALID_LINK: '링크가 만료됐거나 잘못됐어요',
  FORBIDDEN: '볼 수 없는 화면이에요',
  NOT_FOUND: '찾을 수 없어요. 화면을 새로 고쳐 주세요',
  IDEMPOTENCY_KEY_REUSED: '요청이 꼬였어요. 화면을 새로 고친 뒤 다시 해 주세요',
  INVALID_STATE_TRANSITION: '이미 처리된 항목이에요',
  VALIDATION_ERROR: '입력값을 확인해 주세요',
  PAST_DATE: '지난 날짜는 신청할 수 없어요',
  OUT_OF_RANGE: '신청할 수 있는 기간(하루 7일, 여러 날 14일)을 벗어났어요',
  NO_MATCHING_DATES: '고른 기간에 고른 요일이 없어요',
  INVALID_REPEAT_DAYS: '요일을 다시 골라 주세요',
  INVALID_RANGE: '조회 기간은 14일까지예요',
  IDEMPOTENCY_KEY_REQUIRED: '다시 시도해 주세요',
  TOO_MANY_ATTEMPTS: '시도 횟수를 넘었어요. 잠시 후 다시 해 주세요',
  DB_UNAVAILABLE: '서버에 연결할 수 없어요. 잠시 후 다시 해 주세요',
}
export const GENERIC_ERROR = '잠시 후 다시 해 주세요'

export function errorText(code: string | undefined, special?: Record<string, string>): string {
  if (code && special && special[code]) return special[code]
  if (code && COMMON_ERRORS[code]) return COMMON_ERRORS[code]
  return GENERIC_ERROR
}

/* §7.2 failed_dates[].reason */
export const FAILED_REASON: Record<string, string> = {
  HOLIDAY: '공휴일이라 운영하지 않아요',
  NOT_OPERATING_DAY: '기관이 운영하지 않는 요일이에요',
  MEAL_NOT_PROVIDED: '이 기관은 그 끼니를 제공하지 않아요',
  DELIVERY_DATE_PASSED: '배송일이 지나 신청할 수 없어요',
  APPLY_DEADLINE_PASSED: '신청 마감이 지났어요',
  SLOT_ALREADY_COVERED: '이미 다른 지원이 잡힌 끼니예요',
  SLOT_PENDING_EXISTS: '승인 대기 중인 도시락이 있어요',
  PLAN_ALREADY_EXISTS: '이미 이용 계획이 있어요',
  CAPACITY_FULL: '정원이 찼어요',
}

/* §7.3 warnings[].code */
export const WARNING_TEXT: Record<string, string> = {
  ELIGIBILITY_UNKNOWN: '지원 요건 확인이 필요해요. 담당 복지사가 확인할 거예요',
  LOW_BALANCE: '카드 잔액이 1만 원보다 적어요',
  AFTER_HOURS_QUEUED: '근무시간이 끝나 다음 근무 시작 때 순서대로 확인해요',
}

/* §8.1 회차 상태 */
export const STATUS_TEXT: Record<string, string> = {
  PENDING: '승인 대기',
  EXPIRED: '기간 지남 (승인되지 않음)',
  CONFIRMED: '확정',
  ATTENDED: '출석 완료',
  ATTENDANCE_UNCONFIRMED: '출석 확인 안 됨',
  PLANNED: '이용 계획',
  NO_SHOW: '미출석 확인됨',
  CANCELLED: '취소됨',
  REJECTED: '승인되지 않음',
  SUPERSEDED: '다른 지원으로 바뀜',
}

export function statusText(displayStatus: string | null | undefined, status?: string | null): string {
  const key = displayStatus || status || ''
  return STATUS_TEXT[key] ?? key
}

/* §8.2 서비스·끼니 */
export const SERVICE_NAME: Record<ServiceType, string> = {
  LUNCHBOX: '도시락 배달',
  FREE_MEAL: '무료급식소',
  MEAL_CARD: '아동급식카드(꿈나무카드)',
}
export const MEAL_NAME: Record<MealSlot, string> = {
  BREAKFAST: '아침',
  LUNCH: '점심',
  DINNER: '저녁',
}
export const MEAL_ORDER: MealSlot[] = ['BREAKFAST', 'LUNCH', 'DINNER']

/* §8.3 정보 상태 배지 (CONFIRMED는 배지 없음) */
export function infoBadge(status: string | null | undefined): string | null {
  if (status === 'DEFAULT') return '기본값'
  if (status === 'UNKNOWN') return '이용 정보 없음'
  return null
}

/* §8.4 */
export const ELIGIBILITY_TEXT: Record<string, string> = {
  ELIGIBLE: '받을 수 있어요',
  UNKNOWN: '확인이 필요해요',
  INELIGIBLE: '대상 아님',
}
export const ELIGIBILITY_ADMIN: Record<string, string> = {
  ELIGIBLE: '대상',
  UNKNOWN: '확인 필요',
  INELIGIBLE: '대상 아님',
}

/* §8.5 감사 action_type */
export const AUDIT_TEXT: Record<string, string> = {
  PROFILE_VIEW: '연락처 열람',
  EMERGENCY_SOS: '긴급 도움 요청',
  SOS_FOLLOW_UP: '도움 요청 처리',
  SUPPORT_REQUEST_CREATED: '식사 지원 신청',
  SUPPORT_APPROVED: '신청 승인',
  SUPPORT_REJECTED: '신청 거절',
  SCHEDULE_CANCELLED: '지원 취소',
  URGENT_LUNCHBOX_CREATED: '긴급 도시락',
  ATTENDANCE_RECORDED: '급식소 출석',
  MEAL_CHECK_RESOLVED: '식사 확인 결과',
  MEAL_CHECK_ATTEMPT: '식사 확인 연락 시도',
  MEAL_NEED_CHANGED: '필요 끼니 변경',
  INSTITUTION_LINK_ISSUED: '기관 링크 발급',
  CAPACITY_CHANGED: '정원 변경',
  FORCE_LOGOUT: '모든 기기 로그아웃',
  DEMO_CLOCK_CHANGED: '시연 시각 변경',
  HOUSEHOLD_REGISTERED: '가구 등록',
  PASSWORD_RESET: '비밀번호 재설정',
}

/* §5.1 위험 단계 이름 */
export const RISK_NAME: Record<RiskBand, string> = {
  HIGH: '긴급',
  MEDIUM: '주의',
  LOW: '낮음',
  UNKNOWN: '정보 부족',
}

export const HOUSEHOLD_TYPE: Record<string, string> = {
  ELDERLY_ALONE: '홀몸 어르신',
  CHILD_RISK: '아동',
  OTHER: '기타',
}

export const ACTOR_ROLE: Record<string, string> = {
  ADMIN: '담당자',
  BENEFICIARY: '수혜자',
  SYSTEM: '시스템',
}

/* §4.2 오늘 식사 칸 (수혜자) */
export interface SlotView {
  kind: 'full' | 'dashed' | 'empty'
  label: string
  aria: string
}

export function slotLabel(slot: {
  slot_state: SlotState
  service_type?: ServiceType | null
  is_urgent?: boolean | null
  status?: string | null
  display_status?: string | null
}): string {
  switch (slot.slot_state) {
    case 'COVERED_SERVICE':
      if (slot.service_type === 'LUNCHBOX') return slot.is_urgent ? '긴급 도시락' : '도시락'
      if (slot.service_type === 'FREE_MEAL') return slot.status === 'ATTENDED' ? '출석 완료' : '급식소'
      return '지원'
    case 'COVERED_SELF':
      return '직접'
    case 'PENDING':
      return '승인 대기'
    case 'PLANNED':
      return '카드 이용 계획'
    default:
      return '잡혀 있지 않아요'
  }
}

/* 06_DESIGN.md §5.2: 홈의 그릇 아래 글자는 GAP을 짧게 쓴다 */
export function homeSlotLabel(slot: Parameters<typeof slotLabel>[0]): string {
  return slot.slot_state === 'GAP' ? '비어 있어요' : slotLabel(slot)
}

/* 그릇마다 화면 읽기 프로그램용 이름: "점심, 도시락으로 챙겨졌어요" / "저녁, 아직 비어 있어요" */
export function slotAria(mealSlot: MealSlot, slot: Parameters<typeof slotLabel>[0]): string {
  const meal = MEAL_NAME[mealSlot]
  switch (slotLabel(slot)) {
    case '도시락':
      return `${meal}, 도시락으로 챙겨졌어요`
    case '긴급 도시락':
      return `${meal}, 긴급 도시락으로 챙겨졌어요`
    case '급식소':
      return `${meal}, 급식소로 챙겨졌어요`
    case '출석 완료':
      return `${meal}, 급식소 출석을 마쳤어요`
    case '직접':
      return `${meal}, 직접 챙기기로 되어 있어요`
    case '승인 대기':
      return `${meal}, 승인을 기다리고 있어요`
    case '카드 이용 계획':
      return `${meal}, 카드 이용 계획이 있어요`
    default:
      return `${meal}, 아직 비어 있어요`
  }
}

/* §5.2 담당자용 짧은 문구 */
export function slotShortLabel(state: SlotState): string {
  switch (state) {
    case 'COVERED_SERVICE':
      return '지원'
    case 'COVERED_SELF':
      return '직접'
    case 'PENDING':
      return '대기'
    case 'PLANNED':
      return '계획'
    default:
      return '없음'
  }
}

export function serviceShortLabel(service?: ServiceType | null): string {
  if (service === 'LUNCHBOX') return '도시락'
  if (service === 'FREE_MEAL') return '급식소'
  if (service === 'MEAL_CARD') return '카드'
  return ''
}

/* §4.3 출석 거절 화면 */
export function existingServiceName(service: ServiceType): string {
  if (service === 'LUNCHBOX') return '도시락'
  if (service === 'FREE_MEAL') return '급식소 예약'
  return '카드 이용'
}

export function rejectedAttendanceText(existing: ExistingCover): { lines: string[]; button: string } {
  const meal = MEAL_NAME[existing.meal_slot]
  const name = existingServiceName(existing.service_type)
  return {
    lines: [
      `오늘 ${meal}은 ${name}으로 등록되어 있어요. 식사는 기관 안내에 따라 주세요.`,
      `${name}을 받지 못하셨다면 아래 버튼을 눌러 주세요.`,
    ],
    button: existing.service_type === 'LUNCHBOX' ? '도시락을 못 받았어요' : '식사를 못 받았어요',
  }
}

/* §7.2 날짜별 이유 한 줄 (날짜순) */
export function failedDateLines(failed: FailedDate[], formatDate: (iso: string) => string): string[] {
  return [...failed]
    .sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0))
    .map((item) => {
      const meal = item.meal_slot ? ` ${MEAL_NAME[item.meal_slot]}` : ''
      return `${formatDate(item.date)}${meal}: ${FAILED_REASON[item.reason] ?? item.reason}`
    })
}

/* §5.4 거절 사유 (선택지 4개뿐, 직접 입력 없음) */
export const REJECT_REASONS: Array<{ code: string; label: string }> = [
  { code: 'INELIGIBLE', label: '지원 대상 아님' },
  { code: 'NOT_AVAILABLE', label: '지원 불가' },
  { code: 'DUPLICATE', label: '중복 신청' },
  { code: 'OTHER', label: '기타' },
]

export const CANCEL_REASONS: Array<{ code: string; label: string }> = [
  { code: 'USER_REQUEST', label: '본인 요청' },
  { code: 'NOT_AVAILABLE', label: '지원 불가' },
  { code: 'OTHER', label: '기타' },
]

export const URGENT_REASONS: Array<{ code: string; label: string }> = [
  { code: 'SOS_RESPONSE', label: 'SOS 대응' },
  { code: 'DELIVERY_FAILED', label: '배달 실패' },
  { code: 'OTHER', label: '기타' },
]

export const FOLLOW_UP_OUTCOMES: Array<{ code: string; label: string }> = [
  { code: 'NO_CONTACT', label: '연락 안 됨' },
  { code: 'REFERRED', label: '다른 기관에 연계' },
  { code: 'RESOLVED', label: '해결됨' },
]

export const MEAL_CHECK_OUTCOMES: Array<{ code: string; label: string }> = [
  { code: 'ATE', label: '식사함' },
  { code: 'NOT_EATEN', label: '식사 못 함' },
  { code: 'NO_CONTACT', label: '연락 안 됨' },
]

export const MEAL_CHECK_REASON: Record<string, string> = {
  ATTENDANCE_MISSING: '급식소 출석 확인 안 됨',
  URGENT_CANCELLED: '긴급 도시락 취소됨',
}

export const NEED_TYPE_TEXT: Record<string, string> = {
  SEARCH_EMPTY: '식사처 검색 0건',
  SOS_EMERGENCY: '긴급 도움 요청',
}

export const TIME_SLOT_TEXT: Record<string, string> = {
  DAYTIME: '낮',
  NIGHT: '밤',
  WEEKEND: '주말',
}

export const DONG_LIST = [
  '소공동',
  '회현동',
  '명동',
  '필동',
  '장충동',
  '광희동',
  '을지로동',
  '신당동',
  '다산동',
  '약수동',
  '청구동',
  '신당5동',
  '동화동',
  '황학동',
  '중림동',
]

export const WEEKDAY_NAME = ['월', '화', '수', '목', '금', '토', '일']
