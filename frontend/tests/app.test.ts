import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { isPickable } from '../src/app/apply'
import { mountHome } from '../src/app/home'
import { get } from '../src/lib/api'
import { setClockForTest } from '../src/lib/clock'
import { ApiError } from '../src/lib/api'
import { withIdempotency } from '../src/lib/idem'
import { openSse, parseBlock } from '../src/lib/sse'
import { mountLogin } from '../src/login'
import { startApp } from '../src/router'
import {
  CLOCK,
  LOGIN_ADMIN,
  LOGIN_BENEFICIARY,
  POLICIES,
  clickText,
  homeRoutes,
  installFetch,
  jsonResponse,
  makeHome,
  mealSlot,
  setup,
  signIn,
  sseResponse,
  textOf,
} from './helpers'

let root: HTMLElement
let stop: (() => void) | null = null

beforeEach(() => {
  root = setup()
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

function clickContaining(text: string): HTMLElement {
  const nodes = Array.from(document.querySelectorAll<HTMLElement>('button, a'))
  const found = nodes.find((node) => (node.textContent ?? '').includes(text) && !(node as HTMLButtonElement).disabled)
  if (!found) throw new Error(`누를 곳을 찾지 못함: ${text}`)
  found.click()
  return found
}

function submitForm(): void {
  const form = document.querySelector('form') as HTMLFormElement
  form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }))
}

function closeSheets(): void {
  document.querySelectorAll('.overlay-root').forEach((node) => node.remove())
}

async function pressSos(): Promise<void> {
  closeSheets()
  const button = document.querySelector<HTMLButtonElement>('[data-action="sos"], [data-action="sos-again"]')!
  button.click()
  await vi.waitFor(() => expect(document.querySelector('.sheet')).not.toBeNull())
  clickText('도움 요청하기')
}

describe('F01 요청 공통', () => {
  it('모든 요청에 Authorization: Bearer가 붙고 기본 주소는 VITE_API_BASE_URL이다', async () => {
    signIn()
    const fake = installFetch({ 'GET /api/app/policies': { body: POLICIES } })
    await get('/api/app/policies')
    expect(fake.calls[0].headers.authorization).toBe('Bearer test-token')
    const first = (fetch as unknown as ReturnType<typeof vi.fn>).mock.calls[0][0]
    expect(String(first)).toBe('http://api.test/api/app/policies')
  })

  it('값이 /이면 같은 주소로 보낸다', async () => {
    signIn()
    vi.stubEnv('VITE_API_BASE_URL', '/')
    installFetch({ 'GET /api/app/policies': { body: POLICIES } })
    await get('/api/app/policies')
    const first = (fetch as unknown as ReturnType<typeof vi.fn>).mock.calls[0][0]
    expect(String(first)).toBe('/api/app/policies')
  })
})

describe('F02 401 처리', () => {
  it('TOKEN_REVOKED면 토큰을 지우고 로그인 화면에 안내를 보인다', async () => {
    signIn()
    installFetch(
      homeRoutes(undefined, {
        'POST /api/app/auth/refresh': { status: 401, body: { detail: { code: 'TOKEN_REVOKED' } } },
        'GET /api/app/home/1': { status: 401, body: { detail: { code: 'TOKEN_REVOKED' } } },
      }),
    )
    open('#/')
    await vi.waitFor(() => expect(textOf()).toContain('담당자가 로그아웃시켰어요'))
    expect(localStorage.getItem('dd_token_app')).toBeNull()
  })
})

describe('F03 역할 분기', () => {
  function fillAndSubmit(): void {
    ;(document.getElementById('login_id') as HTMLInputElement).value = 'someone'
    ;(document.getElementById('password') as HTMLInputElement).value = 'secret-pw'
    submitForm()
  }

  it('관제 로그인에서 ADMIN이면 관제로 간다', async () => {
    installFetch({ 'GET /api/system/clock': { body: CLOCK }, 'POST /api/auth/login': { body: LOGIN_ADMIN } })
    mountLogin(root, 'admin')
    fillAndSubmit()
    await vi.waitFor(() => expect(window.location.hash).toBe('#/admin'))
    expect(localStorage.getItem('dd_token_admin')).toBe('tok-a')
  })

  it('수혜자 로그인에서 BENEFICIARY면 홈으로 간다', async () => {
    installFetch({ 'GET /api/system/clock': { body: CLOCK }, 'POST /api/auth/login': { body: LOGIN_BENEFICIARY } })
    mountLogin(root, 'app')
    fillAndSubmit()
    await vi.waitFor(() => expect(window.location.hash).toBe('#/'))
    expect(localStorage.getItem('dd_token_app')).toBe('tok-b')
  })

  it('수혜자 로그인에서 ADMIN이면 안내만 보이고 토큰을 저장하지 않는다', async () => {
    installFetch({ 'GET /api/system/clock': { body: CLOCK }, 'POST /api/auth/login': { body: LOGIN_ADMIN } })
    mountLogin(root, 'app')
    fillAndSubmit()
    await vi.waitFor(() => expect(textOf()).toContain('담당자는 관제 웹에서 로그인하세요'))
    expect(localStorage.getItem('dd_token_app')).toBeNull()
    expect(localStorage.getItem('dd_token_admin')).toBeNull()
  })
})

describe('F04 Idempotency-Key 규칙', () => {
  it('응답을 못 받으면 같은 키, 응답을 받은 뒤에는 새 키', async () => {
    const keys: string[] = []
    const attempt = (fail: boolean) =>
      withIdempotency('scope:x', async (key) => {
        keys.push(key)
        if (fail) throw new ApiError(0, { code: 'NETWORK' })
        return 'ok'
      })
    await expect(attempt(true)).rejects.toBeInstanceOf(ApiError)
    await expect(attempt(true)).rejects.toBeInstanceOf(ApiError)
    await attempt(false)
    await attempt(false)
    expect(keys[0]).toBe(keys[1])
    expect(keys[1]).toBe(keys[2])
    expect(keys[3]).not.toBe(keys[2])
  })

  it('4xx 응답을 받아도 키를 버린다', async () => {
    const keys: string[] = []
    const attempt = () =>
      withIdempotency('scope:y', async (key) => {
        keys.push(key)
        throw new ApiError(409, { code: 'SCHEDULE_CONFLICT' })
      })
    await expect(attempt()).rejects.toBeInstanceOf(ApiError)
    await expect(attempt()).rejects.toBeInstanceOf(ApiError)
    expect(keys[0]).not.toBe(keys[1])
  })

  it('화면에서: 첫 전송이 네트워크 오류면 두 번째가 같은 키, 성공 뒤에는 새 키, 전송 중에는 버튼이 잠긴다', async () => {
    signIn()
    let count = 0
    let release: (() => void) | null = null
    const fake = installFetch(
      homeRoutes(undefined, {
        'POST /api/app/meal-check': () => {
          count += 1
          if (count === 1) throw new TypeError('Failed to fetch')
          if (count === 2) {
            return new Promise((resolve) => {
              release = () => resolve({ body: { log_id: 1, household_id: 1, check_status: 'SOS', sos_active: false, deduplicated: false } })
            })
          }
          return { body: { log_id: 2, household_id: 1, check_status: 'SOS', sos_active: false, deduplicated: false } }
        },
      }),
    )
    open('#/')
    await vi.waitFor(() => expect(document.querySelector('[data-action="sos"]')).not.toBeNull())
    const button = { get disabled() { return document.querySelector<HTMLButtonElement>('[data-action="sos"]')!.disabled } }

    await pressSos()
    await vi.waitFor(() => expect(fake.find('POST', '/api/app/meal-check')).toHaveLength(1))
    await vi.waitFor(() => expect(button.disabled).toBe(false))

    await pressSos()
    await vi.waitFor(() => expect(fake.find('POST', '/api/app/meal-check')).toHaveLength(2))
    expect(button.disabled).toBe(true)
    release!()
    await vi.waitFor(() => expect(button.disabled).toBe(false))

    await pressSos()
    await vi.waitFor(() => expect(fake.find('POST', '/api/app/meal-check')).toHaveLength(3))
    const keys = fake.find('POST', '/api/app/meal-check').map((call) => call.headers['idempotency-key'])
    expect(keys[0]).toBeTruthy()
    expect(keys[1]).toBe(keys[0])
    expect(keys[2]).not.toBe(keys[1])
  })
})

describe('F05 식사 체크 키', () => {
  it('GOOD·LOW는 키 헤더가 없고 SOS는 있다', async () => {
    signIn()
    const fake = installFetch(
      homeRoutes(undefined, {
        'POST /api/app/meal-check': (call) => ({
          body: { log_id: 1, household_id: 1, check_status: (call.body as { check_status: string }).check_status, sos_active: false, deduplicated: false },
        }),
      }),
    )
    open('#/')
    await vi.waitFor(() => expect(document.querySelector('[data-action="good"]')).not.toBeNull())
    document.querySelector<HTMLButtonElement>('[data-action="good"]')!.click()
    await vi.waitFor(() => expect(fake.find('POST', '/api/app/meal-check')).toHaveLength(1))
    await vi.waitFor(() => expect(document.querySelector('[data-action="low"]')!.hasAttribute('disabled')).toBe(false))
    document.querySelector<HTMLButtonElement>('[data-action="low"]')!.click()
    await vi.waitFor(() => expect(fake.find('POST', '/api/app/meal-check')).toHaveLength(2))
    await vi.waitFor(() => expect(document.querySelector('[data-action="sos"]')!.hasAttribute('disabled')).toBe(false))
    await pressSos()
    await vi.waitFor(() => expect(fake.find('POST', '/api/app/meal-check')).toHaveLength(3))
    const calls = fake.find('POST', '/api/app/meal-check')
    expect(calls.map((call) => (call.body as { check_status: string }).check_status)).toEqual(['GOOD', 'LOW', 'SOS'])
    expect(calls[0].headers['idempotency-key']).toBeUndefined()
    expect(calls[1].headers['idempotency-key']).toBeUndefined()
    expect(calls[2].headers['idempotency-key']).toBeTruthy()
  })
})

const LUNCHBOX = {
  institution_id: 1,
  service_type: 'LUNCHBOX',
  name: '테스트 도시락센터',
  address: '서울 중구',
  phone: null,
  target_text: '홀몸 어르신',
  meal_slot: 'LUNCH',
  meal_start: '11:00:00',
  meal_end: '12:00:00',
  operating_days: [1, 2, 3, 4, 5],
  capacity_per_slot: 30,
  is_virtual: false,
  data_ref_date: null,
  info: { operating_days: 'CONFIRMED', meal_window: 'CONFIRMED', capacity: 'CONFIRMED', apply_deadline: 'DEFAULT', cancel_deadline: 'DEFAULT', urgent_cutoff: 'DEFAULT' },
}

async function walkToDates(fake: ReturnType<typeof installFetch>): Promise<void> {
  open('#/support/apply')
  await vi.waitFor(() => expect(textOf()).toContain('어떤 식사를 받고 싶으세요?'))
  clickContaining('도시락 배달')
  clickText('다음')
  await vi.waitFor(() => expect(textOf()).toContain('테스트 도시락센터'))
  clickContaining('테스트 도시락센터')
  clickText('다음')
  clickContaining('하루')
  clickText('다음')
  await vi.waitFor(() => expect(document.querySelector('[data-date]')).not.toBeNull())
  void fake
}

describe('F06~F07 식사 신청', () => {
  const routes = (extra: Record<string, never> | Record<string, unknown> = {}) =>
    homeRoutes(undefined, {
      'GET /api/app/institutions': { body: [LUNCHBOX] },
      ...(extra as Record<string, never>),
    })

  it('F06 409 SCHEDULE_CONFLICT: 날짜순 이유와 저장되지 않았다는 안내', async () => {
    signIn()
    const fake = installFetch(
      routes({
        'POST /api/app/support-requests': {
          status: 409,
          body: {
            detail: {
              code: 'SCHEDULE_CONFLICT',
              failed_dates: [
                { date: '2026-12-23', meal_slot: 'LUNCH', reason: 'CAPACITY_FULL' },
                { date: '2026-12-22', meal_slot: 'LUNCH', reason: 'HOLIDAY' },
              ],
            },
          },
        },
      }),
    )
    await walkToDates(fake)
    document.querySelector<HTMLElement>('[data-date="2026-12-22"]')!.click()
    clickText('다음')
    await vi.waitFor(() => expect(textOf()).toContain('이대로 신청할까요?'))
    clickText('신청하기')
    await vi.waitFor(() => expect(document.querySelector('.sheet')).not.toBeNull())
    const sheet = document.querySelector('.sheet') as HTMLElement
    expect(textOf(sheet)).toContain('아무것도 저장되지 않았어요')
    const lines = Array.from(sheet.querySelectorAll('li')).map((li) => li.textContent)
    expect(lines).toEqual(['12월 22일 (화) 점심: 공휴일이라 운영하지 않아요', '12월 23일 (수) 점심: 정원이 찼어요'])
    const body = fake.find('POST', '/api/app/support-requests')[0].body as Record<string, unknown>
    expect(body).toMatchObject({ service_type: 'LUNCHBOX', request_type: 'ONCE', institution_id: 1, start_date: '2026-12-22', end_date: '2026-12-22', repeat_days: [] })
    expect(body).not.toHaveProperty('household_id')
    expect(fake.find('POST', '/api/app/support-requests')[0].headers['idempotency-key']).toBeTruthy()
  })

  it('F07 하루 신청에서 어제·오늘+7은 고를 수 없고 오늘~오늘+6은 고를 수 있다', async () => {
    signIn()
    const fake = installFetch(routes())
    await walkToDates(fake)
    const disabled = (iso: string) => document.querySelector<HTMLButtonElement>(`[data-date="${iso}"]`)!.disabled
    // 오늘이 월요일이면 어제(일요일) 칸은 달력에 없다. 있다면 고를 수 없어야 한다
    const yesterday = document.querySelector<HTMLButtonElement>('[data-date="2026-12-20"]')
    expect(yesterday === null || yesterday.disabled).toBe(true)
    expect(isPickable('2026-12-20', 'once')).toBe(false)
    expect(isPickable('2026-12-28', 'once')).toBe(false)
    expect(isPickable('2026-12-27', 'once')).toBe(true)
    expect(disabled('2026-12-28')).toBe(true)
    for (const iso of ['2026-12-21', '2026-12-22', '2026-12-24', '2026-12-27']) expect(disabled(iso)).toBe(false)
  })
})

describe('F08 식사처', () => {
  it('열 때는 검색을 부르지 않고, 종류를 누르면 한 번 부르며 홈 좌표를 쓴다', async () => {
    signIn()
    const place = {
      place_id: 1, place_name: '필동 급식소', category: 'FREE_MEAL', address: '서울 중구', dong_name: '필동', lat: 37.56, lng: 126.99,
      operating_hours: '11:00-13:00', today_menu: null, is_low_sodium: false, is_child_card_ok: false, distance_m: 320, phone: '02-000-0000',
      tags: null, is_virtual: false,
    }
    const fake = installFetch(
      homeRoutes(makeHome({ recommended_places: [place] }), {
        'GET /api/app/places': { body: { places: [], unmet_need_logged: true, message: '주변에 식사처가 없어요' } },
      }),
    )
    open('#/places')
    await vi.waitFor(() => expect(textOf()).toContain('필동 급식소'))
    expect(fake.find('GET', '/api/app/places')).toHaveLength(0)
    clickText('무료급식소')
    await vi.waitFor(() => expect(fake.find('GET', '/api/app/places')).toHaveLength(1))
    const query = fake.find('GET', '/api/app/places')[0].query
    expect(query.get('lat')).toBe('37.5594')
    expect(query.get('lng')).toBe('126.9942')
    expect(query.get('category')).toBe('FREE_MEAL')
    expect(query.get('radius')).toBe('1000')
    expect(query.has('dong_name')).toBe(false)
    await vi.waitFor(() => expect(textOf()).toContain('5km까지 넓혀서 찾기'))
    expect(fake.find('GET', '/api/app/places')).toHaveLength(1)
  })
})

describe('F09 출석', () => {
  const freeMeal = { ...LUNCHBOX, institution_id: 5, service_type: 'FREE_MEAL', name: '신당 경로식당' }
  async function openAttend(attendance: unknown) {
    signIn()
    const fake = installFetch(
      homeRoutes(undefined, {
        'GET /api/app/institutions': { body: [freeMeal] },
        'POST /api/app/attendance': attendance as never,
        'POST /api/app/meal-check': { body: { log_id: 1, household_id: 1, check_status: 'SOS', sos_active: true, deduplicated: false } },
      }),
    )
    open('#/attend')
    await vi.waitFor(() => expect(document.getElementById('attend-code')).not.toBeNull())
    ;(document.getElementById('attend-code') as HTMLInputElement).value = '0427'
    submitForm()
    return fake
  }

  it('200 already: true는 출석 완료로 본다', async () => {
    const fake = await openAttend({
      body: { schedule_id: 1, status: 'ATTENDED', already: true, is_walkin: false, meal_slot: 'LUNCH', institution_name: '신당 경로식당' },
    })
    await vi.waitFor(() => expect(textOf()).toContain('출석 완료'))
    expect(fake.find('POST', '/api/app/attendance')[0].body).toEqual({ institution_id: 5, code: '0427' })
  })

  it('409 SLOT_ALREADY_COVERED면 거절 화면과 키 있는 SOS 버튼', async () => {
    const fake = await openAttend({
      status: 409,
      body: { detail: { code: 'SLOT_ALREADY_COVERED', existing: { service_type: 'LUNCHBOX', institution_name: '도시락센터', meal_slot: 'LUNCH' } } },
    })
    await vi.waitFor(() => expect(textOf()).toContain('오늘 점심은 도시락으로 등록되어 있어요'))
    clickText('도시락을 못 받았어요')
    await vi.waitFor(() => expect(fake.find('POST', '/api/app/meal-check')).toHaveLength(1))
    const call = fake.find('POST', '/api/app/meal-check')[0]
    expect(call.body).toMatchObject({ check_status: 'SOS' })
    expect(call.headers['idempotency-key']).toBeTruthy()
  })
})

describe('F10 오늘 식사 칸', () => {
  async function bowlsText(slots: ReturnType<typeof mealSlot>[], extra: Partial<ReturnType<typeof makeHome>> = {}): Promise<string> {
    signIn()
    installFetch(homeRoutes(makeHome({ today: { date: '2026-12-21', slots }, ...extra })))
    const cleanup = mountHome(root)
    await vi.waitFor(() => expect(document.querySelector('[data-bowls]')).not.toBeNull())
    const text = textOf(document.querySelector('[data-bowls]') as HTMLElement)
    cleanup()
    return text
  }

  it('slot_state·service_type 조합이 표의 문구로 나온다', async () => {
    const first = await bowlsText([
      mealSlot('BREAKFAST', 'COVERED_SERVICE', { service_type: 'LUNCHBOX' }),
      mealSlot('LUNCH', 'COVERED_SERVICE', { service_type: 'FREE_MEAL', status: 'ATTENDED' }),
      mealSlot('DINNER', 'COVERED_SELF'),
    ])
    expect(first).toContain('도시락')
    expect(first).toContain('출석 완료')
    expect(first).toContain('직접')
    document.body.innerHTML = '<div id="app"></div>'
    root = document.getElementById('app') as HTMLElement
    const second = await bowlsText(
      [mealSlot('BREAKFAST', 'PENDING', { service_type: 'LUNCHBOX' }), mealSlot('LUNCH', 'PLANNED', { service_type: 'MEAL_CARD' }), mealSlot('DINNER', 'GAP')],
      { checked_today: true },
    )
    expect(second).toContain('승인 대기')
    expect(second).toContain('카드 이용 계획')
    expect(second).toContain('비어 있어요')
    expect(second).not.toContain('먹었어요')
    expect(second).not.toContain('조금 부족')
  })
})

describe('F11 바우처', () => {
  async function homeText(balance: number, policies = POLICIES): Promise<string> {
    signIn()
    installFetch(homeRoutes(makeHome({ voucher_balance: balance }), { 'GET /api/app/policies': { body: policies } }))
    const cleanup = mountHome(root)
    await vi.waitFor(() => expect(document.querySelector('[data-bowls]')).not.toBeNull())
    const text = textOf()
    cleanup()
    return text
  }

  it('잔액 9,999원이면 경고, 10,000원이면 경고 없음, 이름은 꿈나무카드', async () => {
    const low = await homeText(9999)
    expect(low).toContain('잔액이 얼마 남지 않았어요')
    expect(low).toContain('꿈나무카드')
    document.body.innerHTML = '<div id="app"></div>'
    root = document.getElementById('app') as HTMLElement
    const enough = await homeText(10000)
    expect(enough).not.toContain('잔액이 얼마 남지 않았어요')
  })

  it('카드 정책이 없으면 카드 대신 안내 버튼', async () => {
    const text = await homeText(8000, POLICIES.filter((policy) => policy.service_type !== 'MEAL_CARD'))
    expect(text).toContain('받을 수 있는 지원 보기')
    expect(text).not.toContain('원 남았어요')
  })
})

describe('F12 내 신청', () => {
  const item = (id: number, status: string, extra: Record<string, unknown> = {}) => ({
    schedule_id: id, support_request_id: id, service_type: 'LUNCHBOX', service_date: '2026-12-22', meal_slot: 'LUNCH', delivery_date: null,
    status, display_status: status, institution_name: '테스트 도시락센터', place_name: null, is_urgent: false, is_walkin: false,
    can_cancel: false, cancel_deadline: null, deadline_info: null, requester_role: 'BENEFICIARY', cancelled_by_role: null, cancel_reason_code: null,
    ...extra,
  })

  it('REJECTED·CANCELLED(담당자/본인) 문구가 다르고 can_cancel false면 취소 버튼이 없다', async () => {
    signIn()
    installFetch(
      homeRoutes(undefined, {
        'GET /api/app/schedule': { body: { household_id: 1, start_date: '2026-12-21', end_date: '2026-12-27', denominator: 21, days: [] } },
        'GET /api/app/schedules': {
          body: {
            household_id: 1, start_date: '2026-12-21', end_date: '2027-01-03',
            items: [
              item(1, 'REJECTED'),
              item(2, 'CANCELLED', { cancelled_by_role: 'ADMIN' }),
              item(3, 'CANCELLED', { cancelled_by_role: 'BENEFICIARY' }),
              item(4, 'CONFIRMED', { can_cancel: true, cancel_deadline: '2026-12-22T09:00:00+09:00' }),
              item(5, 'CONFIRMED'),
            ],
          },
        },
      }),
    )
    open('#/support/mine')
    await vi.waitFor(() => expect(document.querySelector('[data-history]')).not.toBeNull())
    await vi.waitFor(() => expect(textOf()).toContain('담당자가 승인하지 않았어요'))
    const text = textOf()
    expect(text).toContain('담당자가 취소했어요')
    expect(text).toContain('내가 취소했어요')
    expect(text).toContain('까지 취소할 수 있어요')
    expect(document.querySelectorAll('[data-cancel]')).toHaveLength(1)
  })
})

describe('F19 뺀 기능 (수혜자 화면)', () => {
  it('식사기록·알레르기·시연 초기화·한파 같은 것이 화면에 없다', async () => {
    signIn()
    installFetch(homeRoutes())
    open('#/')
    await vi.waitFor(() => expect(document.querySelector('[data-bowls]')).not.toBeNull())
    const homeText = textOf()
    window.history.replaceState(null, '', '#/settings')
    window.dispatchEvent(new HashChangeEvent('hashchange'))
    await vi.waitFor(() => expect(textOf()).toContain('내 설정'))
    const all = homeText + textOf()
    for (const word of ['식사기록', '알레르기', '시연 초기화', '한파', '못 먹는 음식', '씹기']) expect(all).not.toContain(word)
    const tabs = Array.from(document.querySelectorAll('.tab')).map((tab) => tab.textContent?.trim())
    expect(tabs).toEqual(['홈', '식사처', '지원', '내 설정'])
  })
})

describe('F20 SSE', () => {
  it('heartbeat는 무시하고 이벤트를 읽는다', () => {
    expect(parseBlock(': heartbeat')).toBeNull()
    expect(parseBlock('event: SCHEDULE_CHANGED\ndata: {"household_id":1}')).toEqual({
      name: 'SCHEDULE_CHANGED',
      data: { household_id: 1 },
    })
  })

  it('스트림이 헤더(Authorization)와 함께 열리고 이벤트가 오면 이벤트 핸들러가 불린다', async () => {
    signIn()
    const fake = installFetch({
      'GET /api/sse/app/1': () => sseResponse([': heartbeat\n\n', 'event: SOS_RESOLVED\ndata: {"household_id":1,"log_id":3}\n\n']),
    })
    const seen: string[] = []
    const handle = openSse('/api/sse/app/1', 'app', (event) => seen.push(event.name), { retryMs: 10000 })
    await vi.waitFor(() => expect(seen).toEqual(['SOS_RESOLVED']))
    handle.close()
    expect(fake.calls[0].headers.authorization).toBe('Bearer test-token')
  })

  it('SCHEDULE_CHANGED를 받으면 홈을 REST로 다시 조회한다(화면 데이터를 이벤트로 고치지 않는다)', async () => {
    signIn()
    const fake = installFetch(
      homeRoutes(undefined, {
        'GET /api/sse/app/1': () => sseResponse(['event: SCHEDULE_CHANGED\ndata: {"household_id":1,"support_request_id":1,"schedule_ids":[1],"date_from":"2026-12-22","date_to":"2026-12-22","change":"APPROVED"}\n\n']),
      }),
    )
    open('#/')
    await vi.waitFor(() => expect(fake.find('GET', '/api/app/home/1').length).toBeGreaterThanOrEqual(2))
  })
})

describe('F22 간편 로그인', () => {
  async function quickCount(role: 'app' | 'admin', demo: boolean): Promise<number> {
    installFetch({ 'GET /api/system/clock': { body: { ...CLOCK, demo_auto_login: demo } } })
    setClockForTest({ ...CLOCK, demo_auto_login: demo })
    const cleanup = mountLogin(root, role)
    await new Promise((resolve) => setTimeout(resolve, 20))
    const count = document.querySelectorAll('[data-login-id]').length
    expect(document.getElementById('login_id')).not.toBeNull()
    expect(document.getElementById('password')).not.toBeNull()
    cleanup()
    return count
  }

  it('demo_auto_login이 false면 묶음이 없고 true면 수혜자 4개·관제 1개', async () => {
    expect(await quickCount('app', false)).toBe(0)
    expect(await quickCount('app', true)).toBe(4)
    expect(await quickCount('admin', true)).toBe(1)
  })

  it('누르면 /api/auth/login에 그 login_id와 Demo1234가 간다', async () => {
    const fake = installFetch({
      'GET /api/system/clock': { body: CLOCK },
      'POST /api/auth/login': { body: LOGIN_BENEFICIARY },
    })
    mountLogin(root, 'app')
    document.querySelector<HTMLElement>('[data-login-id="user_c"]')!.click()
    await vi.waitFor(() => expect(fake.find('POST', '/api/auth/login')).toHaveLength(1))
    expect(fake.find('POST', '/api/auth/login')[0].body).toEqual({ login_id: 'user_c', password: 'Demo1234' })
  })
})

describe('F24 수혜자 위험도 숨김', () => {
  it('어느 수혜자 화면에도 위험 글자와 risk_band·projected_risk 값이 없다', async () => {
    signIn()
    installFetch(
      homeRoutes(makeHome(), {
        'GET /api/app/schedule': {
          body: {
            household_id: 1, start_date: '2026-12-21', end_date: '2026-12-27', denominator: 21,
            days: [{ date: '2026-12-21', covered: 1, shortage: 2, planned: 0, pending: 0, baseline_risk: 20, projected_risk: 77, factors: ['x'], risk_band: 'HIGH', slots: [] }],
          },
        },
        'GET /api/app/schedules': { body: { household_id: 1, start_date: '2026-12-21', end_date: '2027-01-03', items: [] } },
        'GET /api/app/institutions': { body: [] },
      }),
    )
    open('#/')
    const seen: string[] = []
    for (const hash of ['#/', '#/places', '#/support/policies', '#/support/apply', '#/support/mine', '#/attend', '#/settings']) {
      window.history.replaceState(null, '', hash)
      window.dispatchEvent(new HashChangeEvent('hashchange'))
      await vi.waitFor(() => expect(document.querySelector('.app-main')?.children.length ?? 0).toBeGreaterThan(0))
      await new Promise((resolve) => setTimeout(resolve, 30))
      seen.push(document.body.innerHTML)
    }
    for (const html of seen) {
      expect(html).not.toContain('위험')
      expect(html).not.toContain('HIGH')
      expect(html).not.toContain('risk_band')
      expect(html).not.toContain('projected_risk')
    }
  })
})

void jsonResponse
