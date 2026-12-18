// 테스트 도우미: 가짜 fetch, 화면 조작, 샘플 응답. 실제 백엔드 없이 돌아간다.
import { vi } from 'vitest'
import { setClockForTest } from '../src/lib/clock'
import type { ClockInfo, Home, Policy, Slot } from '../src/lib/types'

export interface Call {
  method: string
  path: string
  query: URLSearchParams
  headers: Record<string, string>
  body: unknown
}

export type RouteResult = { status?: number; body?: unknown } | Response
export type Route = RouteResult | ((call: Call) => RouteResult | Promise<RouteResult>)

export const BASE = 'http://api.test'

export const CLOCK: ClockInfo = {
  business_now: '2026-12-21T09:30:00+09:00',
  business_today: '2026-12-21',
  demo_mode: true,
  demo_auto_login: true,
}

export function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

export function networkError(): never {
  throw new TypeError('Failed to fetch')
}

/** routes 키는 "GET /api/app/home/1" 모양. 없는 경로는 404. */
export function installFetch(routes: Record<string, Route>): { calls: Call[]; find(method: string, path: string): Call[] } {
  const calls: Call[] = []
  const handler = async (input: RequestInfo | URL, init: RequestInit = {}): Promise<Response> => {
    const url = new URL(String(input), BASE)
    const headers: Record<string, string> = {}
    for (const [key, value] of Object.entries((init.headers ?? {}) as Record<string, string>)) {
      headers[key.toLowerCase()] = value
    }
    const call: Call = {
      method: (init.method ?? 'GET').toUpperCase(),
      path: url.pathname,
      query: url.searchParams,
      headers,
      body: init.body ? JSON.parse(String(init.body)) : undefined,
    }
    calls.push(call)
    const route = routes[`${call.method} ${call.path}`]
    if (route === undefined) return jsonResponse(404, { detail: { code: 'NOT_FOUND' } })
    const result = typeof route === 'function' ? await route(call) : route
    if (result instanceof Response) return result
    return jsonResponse(result.status ?? 200, result.body ?? {})
  }
  vi.stubGlobal('fetch', vi.fn(handler))
  return {
    calls,
    find: (method, path) => calls.filter((call) => call.method === method && call.path === path),
  }
}

export function setup(): HTMLElement {
  localStorage.clear()
  document.body.innerHTML = '<div id="app"></div>'
  document.documentElement.className = ''
  window.history.replaceState(null, '', '/')
  vi.stubEnv('VITE_API_BASE_URL', BASE)
  setClockForTest({ ...CLOCK })
  return document.getElementById('app') as HTMLElement
}

export function signIn(role: 'app' | 'admin' = 'app', householdId: number | null = 1): void {
  localStorage.setItem(`dd_token_${role}`, 'test-token')
  localStorage.setItem(
    `dd_user_${role}`,
    JSON.stringify({ user_id: 7, household_id: role === 'app' ? householdId : null, display_name: '김*철 (수혜자)' }),
  )
}

export async function tick(ms = 0): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, ms))
}

export function textOf(node: Element = document.body): string {
  return node.textContent ?? ''
}

export function clickText(label: string, root: ParentNode = document): HTMLElement {
  const nodes = Array.from(root.querySelectorAll<HTMLElement>('button, a, [role="button"]'))
  const found = nodes.find((node) => (node.textContent ?? '').trim() === label)
  if (!found) throw new Error(`누를 곳을 찾지 못함: ${label}`)
  found.click()
  return found
}

export const mealSlot = (meal: 'BREAKFAST' | 'LUNCH' | 'DINNER', state: Slot['slot_state'], extra: Partial<Slot> = {}): Slot => ({
  meal_slot: meal,
  need: 'NEED',
  slot_state: state,
  source: null,
  ...extra,
})

export function makeHome(overrides: Partial<Home> = {}): Home {
  return {
    household_id: 1,
    dong_name: '필동',
    lat: 37.5594,
    lng: 126.9942,
    voucher_balance: 8000,
    monthly_voucher_limit: 150000,
    sos_active: false,
    checked_today: false,
    today: {
      date: '2026-12-21',
      slots: [mealSlot('BREAKFAST', 'COVERED_SELF'), mealSlot('LUNCH', 'COVERED_SERVICE', { service_type: 'LUNCHBOX' }), mealSlot('DINNER', 'GAP')],
    },
    next_support: null,
    week: {
      days: [{ date: '2026-12-21', covered: 2, shortage: 1, planned: 0, pending: 0, projected_risk: 77, risk_band: 'HIGH' }],
      covered_total: 2,
      shortage_total: 19,
      denominator: 21,
    },
    recommended_places: [],
    ...overrides,
  }
}

export const POLICIES: Policy[] = [
  { policy_id: 1, name: '도시락 배달', service_type: 'LUNCHBOX', eligibility: 'ELIGIBLE', unknown_requirements: [], source_note: '중구청' },
  { policy_id: 2, name: '무료급식소', service_type: 'FREE_MEAL', eligibility: 'ELIGIBLE', unknown_requirements: [], source_note: '중구청' },
  { policy_id: 3, name: '아동급식카드', service_type: 'MEAL_CARD', eligibility: 'UNKNOWN', unknown_requirements: [], source_note: '서울시' },
]

export const LOGIN_BENEFICIARY = {
  access_token: 'tok-b',
  token_type: 'bearer',
  role: 'BENEFICIARY',
  user_id: 7,
  household_id: 1,
  display_name: '김*철 (수혜자)',
}

export const LOGIN_ADMIN = {
  access_token: 'tok-a',
  token_type: 'bearer',
  role: 'ADMIN',
  user_id: 1,
  household_id: null,
  display_name: '김복지 (담당자)',
}

/** SSE 응답: 주어진 조각들을 차례로 흘려 보내고 열어 둔다. */
export function sseResponse(chunks: string[]): Response {
  const encoder = new TextEncoder()
  const stream = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk))
    },
  })
  return new Response(stream, { status: 200, headers: { 'Content-Type': 'text/event-stream' } })
}

export function homeRoutes(home: Home = makeHome(), extra: Record<string, Route> = {}): Record<string, Route> {
  return {
    'GET /api/system/clock': { body: CLOCK },
    'POST /api/app/auth/refresh': { body: LOGIN_BENEFICIARY },
    'GET /api/app/home/1': { body: home },
    'GET /api/app/policies': { body: POLICIES },
    'GET /api/sse/app/1': () => sseResponse([': heartbeat\n\n']),
    ...extra,
  }
}
