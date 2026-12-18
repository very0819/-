import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { reloadAdmin, resetAdminState } from '../src/admin/data'
import type { HouseholdRow, ScheduleDay } from '../src/lib/types'
import { startApp } from '../src/router'
import { CLOCK, POLICIES, clickText, installFetch, mealSlot, setup, signIn, sseResponse, textOf } from './helpers'
import type { Route } from './helpers'

let root: HTMLElement
let stop: (() => void) | null = null

beforeEach(() => {
  root = setup()
  resetAdminState()
})

afterEach(() => {
  stop?.()
  stop = null
  vi.useRealTimers()
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
  document.body.innerHTML = ''
})

function open(hash: string): void {
  window.history.replaceState(null, '', hash)
  stop = startApp(root)
}

function householdRow(overrides: Partial<HouseholdRow> = {}): HouseholdRow {
  return {
    household_id: 1,
    masked_name: '김*철',
    dong_name: '필동',
    household_type: 'ELDERLY_ALONE',
    baseline_risk: 22,
    today_risk: 42,
    risk_band: 'MEDIUM',
    sos_active: false,
    active_sos_log_id: null,
    sos_category: null,
    needs_follow_up: false,
    attended_after_sos: false,
    today_not_eaten: false,
    meal_check_needed: false,
    repeated_no_show: false,
    has_contact_person: true,
    pending_request_count: 0,
    uncovered_meals_7d: 5,
    next_support_date: '2026-12-22',
    today_slots: [mealSlot('BREAKFAST', 'COVERED_SELF'), mealSlot('LUNCH', 'COVERED_SERVICE'), mealSlot('DINNER', 'GAP')],
    week_days: [0, 1, 2, 3, 4, 5, 6].map((index) => ({
      date: `2026-12-${21 + index}`,
      covered: index === 0 ? 3 : 1,
      shortage: index === 0 ? 0 : index === 1 ? 2 : 1,
      planned: index === 2 ? 1 : 0,
      pending: index === 1 ? 1 : 0,
    })),
    ...overrides,
  }
}

function adminRoutes(rows: () => HouseholdRow[], extra: Record<string, Route> = {}): Record<string, Route> {
  return {
    'GET /api/system/clock': { body: CLOCK },
    'GET /api/admin/households': () => ({ body: rows() }),
    'GET /api/admin/support-requests': { body: [] },
    'GET /api/admin/meal-checks': { body: [] },
    'GET /api/sse/admin': () => sseResponse([': heartbeat\n\n']),
    ...extra,
  }
}

function rowOf(id: number): HTMLElement {
  return document.querySelector(`tr[data-household-id="${id}"]`) as HTMLElement
}

describe('F13~F14 관제 위험도와 표', () => {
  const rows = () => [
    householdRow({ household_id: 1, masked_name: '가*나', today_risk: 85, risk_band: 'LOW' }),
    householdRow({ household_id: 2, masked_name: '다*라', today_risk: 90, risk_band: 'HIGH' }),
    householdRow({ household_id: 3, masked_name: '마*바', today_risk: null, risk_band: 'UNKNOWN' }),
    householdRow({ household_id: 4, masked_name: '사*아', today_risk: 42, risk_band: 'MEDIUM' }),
  ]

  it('F13 risk_band 4값이 이름으로 나오고 숫자로 단계를 다시 계산하지 않는다', async () => {
    signIn('admin')
    installFetch(adminRoutes(rows))
    open('#/admin')
    await vi.waitFor(() => expect(rowOf(1)).not.toBeNull())
    const lowRow = textOf(rowOf(1))
    expect(lowRow).toContain('낮음')
    expect(lowRow).toContain('85')
    expect(lowRow).not.toContain('긴급')
    expect(textOf(rowOf(2))).toContain('긴급')
    expect(textOf(rowOf(4))).toContain('주의')
    const unknown = textOf(rowOf(3))
    expect(unknown).toContain('정보 부족')
    expect(rowOf(3).querySelector('.risk-cell__num')).toBeNull()
  })

  it('F14 오늘 세 끼 3칸과 7일 7칸이 표에 나온다', async () => {
    signIn('admin')
    installFetch(adminRoutes(rows))
    open('#/admin')
    await vi.waitFor(() => expect(rowOf(1)).not.toBeNull())
    const row = rowOf(1)
    expect(row.querySelectorAll('.cell-bowls .bowl')).toHaveLength(3)
    expect(row.querySelectorAll('.week-cell')).toHaveLength(7)
    expect(row.querySelectorAll('.week-cell--ok')).toHaveLength(1)
    expect(row.querySelectorAll('.week-cell--pending')).toHaveLength(1)
    expect(row.querySelectorAll('.week-cell--planned')).toHaveLength(1)
    expect(row.querySelectorAll('.week-cell--gap')).toHaveLength(4)
    expect(textOf(row)).toContain('부족 5끼')
  })
})

describe('F15~F16, F23 위험 예측 화면과 신청 관리', () => {
  const day = (index: number, risk: number | null): ScheduleDay => ({
    date: `2026-12-${21 + index}`,
    covered: 1,
    shortage: 2,
    planned: 0,
    pending: 0,
    baseline_risk: 22,
    projected_risk: risk,
    factors: risk === null ? null : ['점심이 비어 있어요'],
    risk_band: risk === null ? 'UNKNOWN' : risk >= 70 ? 'HIGH' : 'MEDIUM',
    slots: [mealSlot('BREAKFAST', 'GAP'), mealSlot('LUNCH', 'GAP'), mealSlot('DINNER', 'GAP')],
  })

  function householdRoutes(rows: () => HouseholdRow[], extra: Record<string, Route> = {}): Record<string, Route> {
    return adminRoutes(rows, {
      'GET /api/admin/households/1/schedule': {
        body: { household_id: 1, start_date: '2026-12-21', end_date: '2026-12-27', denominator: 21, days: [day(0, 42), day(1, null), day(2, 77), day(3, 77), day(4, 77), day(5, 77), day(6, 77)] },
      },
      'GET /api/admin/households/1/policies': { body: POLICIES },
      'GET /api/admin/households/1/meal-needs': { body: { household_id: 1, is_default: true, grid: {} } },
      'GET /api/admin/households/1/schedules': { body: { household_id: 1, start_date: '2026-12-21', end_date: '2027-01-03', items: [] } },
      ...extra,
    })
  }

  it('F23 7일 위험도는 글자 띠로 나오고 null인 날은 정보 부족과 끼니 수', async () => {
    signIn('admin')
    installFetch(householdRoutes(() => [householdRow()]))
    open('#/admin/household/1')
    await vi.waitFor(() => expect(document.querySelector('[data-risk-strip]')).not.toBeNull())
    await vi.waitFor(() => expect(document.querySelectorAll('[data-risk-strip] .risk-day')).toHaveLength(7))
    const strip = document.querySelector('[data-risk-strip]') as HTMLElement
    expect(strip.querySelector('canvas')).toBeNull()
    expect(document.querySelector('canvas')).toBeNull()
    const cells = Array.from(strip.querySelectorAll('.risk-day')).map((cell) => textOf(cell as HTMLElement))
    expect(cells[0]).toContain('42')
    expect(cells[0]).toContain('주의')
    expect(cells[2]).toContain('77')
    expect(cells[2]).toContain('긴급')
    expect(cells[1]).toContain('정보 부족')
    expect(cells[1]).toContain('확보 1 / 부족 2')
    expect(textOf()).toContain('기본 위험 지수 22')
    ;(strip.querySelectorAll('.risk-day')[0] as HTMLElement).click()
    await vi.waitFor(() => expect(document.querySelector('[data-factors]')).not.toBeNull())
    expect(textOf(document.querySelector('[data-factors]') as HTMLElement)).toContain('점심이 비어 있어요')
  })

  it('F15 긴급 도시락은 창을 연 순간의 active_sos_log_id를 보낸다', async () => {
    signIn('admin')
    let logId = 5
    const rows = () => [householdRow({ sos_active: true, active_sos_log_id: logId, sos_category: 'URGENT_SUPPORT_NEEDED' })]
    const fake = installFetch(
      householdRoutes(rows, {
        'GET /api/admin/institutions': { body: [{ institution_id: 3, service_type: 'LUNCHBOX', name: '도시락센터', meal_slot: 'LUNCH', info: {} }] },
        'POST /api/admin/supports/urgent': { body: { schedule: {}, sos_released: false, household: householdRow(), deadline_info: 'DEFAULT' } },
      }),
    )
    open('#/admin/household/1')
    await vi.waitFor(() => expect(Array.from(document.querySelectorAll('button')).some((b) => b.textContent === '긴급 도시락 보내기')).toBe(true))
    clickText('긴급 도시락 보내기')
    await vi.waitFor(() => expect(document.querySelector('.side-panel #urgent-institution option[value="3"]')).not.toBeNull())
    logId = 9
    await reloadAdmin()
    const select = document.getElementById('urgent-institution') as HTMLSelectElement
    select.value = '3'
    select.dispatchEvent(new Event('change', { bubbles: true }))
    const send = document.querySelector('.side-panel button.btn--danger') as HTMLButtonElement
    await vi.waitFor(() => expect(send.disabled).toBe(false))
    send.click()
    await vi.waitFor(() => expect(fake.find('POST', '/api/admin/supports/urgent')).toHaveLength(1))
    const call = fake.find('POST', '/api/admin/supports/urgent')[0]
    expect((call.body as { reviewed_sos_log_id: number }).reviewed_sos_log_id).toBe(5)
    expect(call.headers['idempotency-key']).toBeTruthy()
  })

  it('F16 거절 사유는 정확히 4개이고 직접 입력칸이 없다', async () => {
    signIn('admin')
    const pending = {
      support_request_id: 11, household_id: 1, masked_name: '김*철', service_type: 'LUNCHBOX', request_type: 'ONCE', dates: ['2026-12-22'],
      first_due_date: '2026-12-21', created_at: '2026-12-21T09:00:00+09:00', requester_role: 'BENEFICIARY', eligibility: 'ELIGIBLE', warnings: [],
    }
    const fake = installFetch(
      adminRoutes(() => [householdRow()], {
        'GET /api/admin/support-requests': { body: [pending] },
        'POST /api/admin/supports/reject': { body: { support_request_id: 11, schedules: [], already: false } },
      }),
    )
    open('#/admin/requests')
    await vi.waitFor(() => expect(document.querySelector('[data-reject="11"]')).not.toBeNull())
    ;(document.querySelector('[data-reject="11"]') as HTMLElement).click()
    await vi.waitFor(() => expect(document.querySelector('.side-panel')).not.toBeNull())
    const radios = Array.from(document.querySelectorAll<HTMLInputElement>('.side-panel input[type="radio"]'))
    expect(radios.map((radio) => radio.value)).toEqual(['INELIGIBLE', 'NOT_AVAILABLE', 'DUPLICATE', 'OTHER'])
    expect(document.querySelector('.side-panel textarea')).toBeNull()
    expect(document.querySelector('.side-panel input[type="text"]')).toBeNull()
    radios[2].checked = true
    clickText('거절하기')
    await vi.waitFor(() => expect(fake.find('POST', '/api/admin/supports/reject')).toHaveLength(1))
    expect(fake.find('POST', '/api/admin/supports/reject')[0].body).toEqual({ support_request_id: 11, reason_code: 'DUPLICATE' })
  })
})

describe('F17 가구 등록', () => {
  it('login_id를 보내지 않고 장애 정도 기본값은 NONE, 소득 구간 칸이 있고, 성공 값은 저장소에 남지 않는다', async () => {
    signIn('admin')
    const fake = installFetch(
      adminRoutes(() => [householdRow()], {
        'POST /api/admin/households': {
          body: { household_id: 9, user_id: 20, login_id: 'dd123456', initial_password: 'Zz9-first-pw', masked_name: '홍*동', dong_name: '명동', lat: 37.5, lng: 127 },
        },
      }),
    )
    open('#/admin')
    await vi.waitFor(() => expect(rowOf(1)).not.toBeNull())
    clickText('가구 등록')
    await vi.waitFor(() => expect(document.getElementById('full_name')).not.toBeNull())
    expect(document.getElementById('income_band')).not.toBeNull()
    expect(document.getElementById('login_id')).toBeNull()
    const set = (id: string, value: string) => {
      ;(document.getElementById(id) as HTMLInputElement).value = value
    }
    set('full_name', '홍길동')
    set('phone', '010-0000-0000')
    set('detail_address', '서울 중구 어딘가 1')
    set('dong_name', '명동')
    set('age', '70')
    set('household_size', '1')
    ;(document.querySelector('.side-panel form') as HTMLFormElement).dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
    await vi.waitFor(() => expect(fake.find('POST', '/api/admin/households')).toHaveLength(1))
    const body = fake.find('POST', '/api/admin/households')[0].body as Record<string, unknown>
    expect(body).not.toHaveProperty('login_id')
    expect(body.disability_severity).toBe('NONE')
    expect(body).toMatchObject({ full_name: '홍길동', dong_name: '명동', age: 70, household_size: 1 })
    await vi.waitFor(() => expect(document.getElementById('new-password')).not.toBeNull())
    expect(textOf(document.getElementById('new-password') as HTMLElement)).toBe('Zz9-first-pw')
    expect(textOf()).toContain('이 화면을 닫으면 다시 볼 수 없어요')
    const stored = JSON.stringify({ ...localStorage })
    expect(stored).not.toContain('Zz9-first-pw')
    expect(stored).not.toContain('dd123456')
    expect(stored).not.toContain('홍길동')
  })
})

describe('F18 감사 로그', () => {
  it('actor_name·target_label이 열에 나오고 action_type이 문구로 바뀐다', async () => {
    signIn('admin')
    installFetch(
      adminRoutes(() => [householdRow()], {
        'GET /api/admin/audit-logs': {
          body: [
            { audit_id: 2, actor_user_id: 1, actor_role: 'ADMIN', action_type: 'PROFILE_VIEW', target_table: 'households', target_id: 1, summary: 'VIEW', created_at: '2026-12-21T09:31:00+09:00', actor_name: '김복지', target_label: '김*철' },
            { audit_id: 1, actor_user_id: null, actor_role: 'SYSTEM', action_type: 'SUPPORT_APPROVED', target_table: null, target_id: null, summary: 'OK', created_at: '2026-12-21T09:30:00+09:00', actor_name: null, target_label: null },
          ],
        },
      }),
    )
    open('#/admin/audit')
    await vi.waitFor(() => expect(document.querySelector('[data-audit-id="2"]')).not.toBeNull())
    const first = textOf(document.querySelector('[data-audit-id="2"]') as HTMLElement)
    expect(first).toContain('김복지')
    expect(first).toContain('김*철')
    expect(first).toContain('연락처 열람')
    expect(first).not.toContain('PROFILE_VIEW')
    const second = textOf(document.querySelector('[data-audit-id="1"]') as HTMLElement)
    expect(second).toContain('신청 승인')
    expect(second).toContain('시스템')
  })
})

describe('F21 기관 화면', () => {
  const page = (code: string) => ({
    institution_name: '신당 경로식당', business_date: '2026-12-21', is_operating_day: true, meal_slot: 'LUNCH',
    meal_start: '11:30:00', meal_end: '13:00:00', code, message: null, demo_notice: true,
  })

  it('출석 번호 화면이 30초마다 다시 조회하고 번호를 바꾼다', async () => {
    let code = '4271'
    const intervals: Array<[() => void, number]> = []
    const realSetInterval = window.setInterval.bind(window)
    vi.spyOn(window, 'setInterval').mockImplementation(((handler: () => void, delay?: number) => {
      intervals.push([handler, delay ?? 0])
      return realSetInterval(() => undefined, 1000000)
    }) as unknown as typeof window.setInterval)
    const fake = installFetch({ 'GET /api/inst/display/abc': () => ({ body: page(code) }), 'GET /api/system/clock': { body: CLOCK } })
    window.history.replaceState(null, '', '/inst/display/abc')
    stop = startApp(root)
    await vi.waitFor(() => expect(textOf()).toContain('4271'))
    expect(textOf()).toContain('예약·출석은 시연용 가상 데이터')
    expect(textOf()).toContain('11:30')
    code = '5555'
    const refresh = intervals.find(([, delay]) => delay === 30000)
    expect(refresh).toBeDefined()
    refresh![0]()
    await vi.waitFor(() => expect(textOf()).toContain('5555'))
    expect(fake.find('GET', '/api/inst/display/abc').length).toBeGreaterThanOrEqual(2)
    expect(fake.find('GET', '/api/inst/display/abc')[0].headers.authorization).toBeUndefined()
  })

  it('401이면 만료 안내를 보인다', async () => {
    installFetch({ 'GET /api/inst/display/old': { status: 401, body: { detail: { code: 'INVALID_LINK' } } }, 'GET /api/system/clock': { body: CLOCK } })
    window.history.replaceState(null, '', '/inst/display/old')
    stop = startApp(root)
    await vi.waitFor(() => expect(textOf()).toContain('링크가 만료됐거나 잘못됐어요'))
    expect(textOf()).toContain('담당자에게 새 링크를 받아 주세요')
  })

  it('정원 입력 화면: 숫자 저장과 제한 없애기', async () => {
    const fake = installFetch({
      'GET /api/inst/manage/tok': { body: { institution_name: '신당 경로식당', meal_slot: 'LUNCH', capacity_per_slot: 30, capacity_info_status: 'CONFIRMED' } },
      'PUT /api/inst/manage/tok/capacity': { body: { institution_name: '신당 경로식당', meal_slot: 'LUNCH', capacity_per_slot: 40, capacity_info_status: 'CONFIRMED' } },
      'GET /api/system/clock': { body: CLOCK },
    })
    window.history.replaceState(null, '', '/inst/manage/tok')
    stop = startApp(root)
    await vi.waitFor(() => expect(textOf()).toContain('신당 경로식당'))
    const input = document.querySelector('input') as HTMLInputElement
    input.value = '40'
    clickText('저장')
    await vi.waitFor(() => expect(fake.find('PUT', '/api/inst/manage/tok/capacity')).toHaveLength(1))
    expect(fake.find('PUT', '/api/inst/manage/tok/capacity')[0].body).toEqual({ capacity_per_slot: 40 })
    clickText('정원 제한 없애기')
    await vi.waitFor(() => expect(fake.find('PUT', '/api/inst/manage/tok/capacity')).toHaveLength(2))
    expect(fake.find('PUT', '/api/inst/manage/tok/capacity')[1].body).toEqual({ capacity_per_slot: null })
  })
})
