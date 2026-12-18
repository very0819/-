// 관제 웹의 뼈대: 왼쪽 메뉴 7개, SOS 띠, 시연 시각 버튼, SSE. 06_DESIGN.md §6.1
import { ApiError, put } from '../lib/api'
import { getClock, refreshClock, subscribeClock, today } from '../lib/clock'
import { addDays, dateTimeShort } from '../lib/format'
import { h, replace, toast } from '../lib/dom'
import { go } from '../lib/nav'
import { clearSession } from '../lib/session'
import { openSse } from '../lib/sse'
import { openPanel } from '../lib/ui'
import { errorText } from '../lib/text'
import { findHousehold, getAdminState, reloadAdmin, subscribeAdmin } from './data'
import type { AdminState } from './data'

export type MenuId = 'dashboard' | 'household' | 'requests' | 'meal-checks' | 'institutions' | 'status' | 'audit'

const MENU: Array<{ id: MenuId; label: string; href: string }> = [
  { id: 'dashboard', label: '대시보드', href: '#/admin' },
  { id: 'household', label: '위험 예측·식사 지원', href: '#/admin/household' },
  { id: 'requests', label: '신청 관리', href: '#/admin/requests' },
  { id: 'meal-checks', label: '식사 확인 필요', href: '#/admin/meal-checks' },
  { id: 'institutions', label: '기관·링크', href: '#/admin/institutions' },
  { id: 'status', label: '처리 현황', href: '#/admin/status' },
  { id: 'audit', label: '감사 로그', href: '#/admin/audit' },
]

export const MENU_TITLE: Record<MenuId, string> = {
  dashboard: '대시보드',
  household: '위험 예측·식사 지원',
  requests: '신청 관리',
  'meal-checks': '식사 확인 필요',
  institutions: '기관·링크',
  status: '처리 현황',
  audit: '감사 로그',
}

export interface AdminShell {
  content: HTMLElement
  setTitle(title: string): void
  dispose(): void
}

function beep(): void {
  try {
    const Context = window.AudioContext
    if (!Context) return
    const context = new Context()
    const oscillator = context.createOscillator()
    oscillator.frequency.value = 880
    oscillator.connect(context.destination)
    oscillator.start()
    oscillator.stop(context.currentTime + 0.25)
  } catch {
    // 소리를 낼 수 없는 환경에서는 표시만 한다
  }
}

const CLOCK_BUTTONS: Array<{ label: string; time: string }> = [
  { label: '09:30', time: '09:30' },
  { label: '11:40', time: '11:40' },
  { label: '13:40', time: '13:40' },
  { label: '19:00', time: '19:00' },
]

export function mountAdminShell(root: HTMLElement, active: MenuId): AdminShell {
  const title = h('h1', null, MENU_TITLE[active])
  const clockLabel = h('span', null)
  const clockButtons = h('span', { class: 'admin-head__tools' })
  const band = h('div', { class: 'sos-band hidden', role: 'alert' })
  const content = h('main', { class: 'admin-main' })
  const counts = new Map<MenuId, HTMLElement>()
  let clockHidden = false
  let lastSosKey = ''

  const links = MENU.map((item) => {
    const count = h('span', { class: 'admin-nav__count' })
    counts.set(item.id, count)
    return h(
      'a',
      {
        class: `admin-nav__link${item.id === active ? ' admin-nav__link--active' : ''}`,
        href: item.href,
        'aria-current': item.id === active ? 'page' : null,
      },
      h('span', null, item.label),
      item.id === 'requests' || item.id === 'meal-checks' ? count : null,
    )
  })

  const logout = h('button', { class: 'admin-nav__link', type: 'button' }, '로그아웃')
  logout.addEventListener('click', () => {
    clearSession('admin')
    go('#/admin/login')
  })

  async function setClock(iso: string): Promise<void> {
    try {
      await put('/api/admin/demo/clock', { business_now: iso })
      await refreshClock()
      await reloadAdmin()
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) {
        clockHidden = true
        paintClock()
        return
      }
      toast(errorText(error instanceof ApiError ? error.code : undefined))
    }
  }

  function pickClock(): void {
    const panel = openPanel('시연 시각 직접 고르기')
    const input = h('input', { class: 'input', type: 'datetime-local', id: 'demo-clock-input' })
    const clock = getClock()
    if (clock) input.value = clock.business_now.slice(0, 16)
    const apply = h('button', { class: 'btn btn--primary btn--block', type: 'button' }, '시각 바꾸기')
    apply.addEventListener('click', () => {
      if (!input.value) return
      const value = input.value.length === 16 ? `${input.value}:00` : input.value
      panel.close()
      void setClock(`${value}+09:00`)
    })
    panel.body.append(h('label', { class: 'field' }, h('span', { class: 'field__label' }, '시연 시각'), input), apply)
  }

  function paintClock(): void {
    const clock = getClock()
    if (!clock || !clock.demo_mode) {
      clockLabel.textContent = ''
      replace(clockButtons)
      return
    }
    clockLabel.textContent = `시연 시각 ${dateTimeShort(clock.business_now)}`
    if (clockHidden) {
      replace(clockButtons)
      return
    }
    const buttons = CLOCK_BUTTONS.map((item) =>
      h(
        'button',
        {
          class: 'btn btn--outline',
          type: 'button',
          onclick: () => void setClock(`${today()}T${item.time}:00+09:00`),
        },
        item.label,
      ),
    )
    buttons.push(
      h(
        'button',
        { class: 'btn btn--outline', type: 'button', onclick: () => void setClock(`${addDays(today(), 1)}T09:30:00+09:00`) },
        '다음 날',
      ),
      h('button', { class: 'btn btn--outline', type: 'button', onclick: pickClock }, '직접 고르기'),
    )
    replace(clockButtons, buttons)
  }

  function paintState(next: AdminState): void {
    counts.get('requests')!.textContent = next.households ? String(next.pendingCount) : ''
    counts.get('meal-checks')!.textContent = next.households ? String(next.mealCheckCount) : ''
    const sos = (next.households ?? []).filter((row) => row.sos_active)
    if (sos.length === 0) {
      band.classList.add('hidden')
      replace(band)
      lastSosKey = ''
      return
    }
    const first = sos[0]
    const key = sos.map((row) => `${row.household_id}:${row.active_sos_log_id}`).join(',')
    const more = sos.length > 1 ? ` 외 ${sos.length - 1}가구` : ''
    band.classList.remove('hidden')
    replace(
      band,
      h('span', null, `${first.masked_name} 님(${first.dong_name})이 도움을 요청했어요${more}`),
      h('a', { class: 'btn btn--danger', href: `#/admin/household/${first.household_id}` }, '바로 조치'),
    )
    if (key !== lastSosKey && lastSosKey !== '') flash()
    lastSosKey = key
  }

  function flash(): void {
    band.classList.remove('sos-band--flash')
    void band.offsetWidth
    band.classList.add('sos-band--flash')
  }

  replace(
    root,
    h(
      'div',
      { class: 'admin-root theme-admin' },
      h(
        'aside',
        { class: 'admin-nav' },
        h('div', { class: 'admin-nav__brand' }, '든든한끼', h('small', null, '관제')),
        h('nav', { class: 'admin-nav__list', 'aria-label': '관제 메뉴' }, links),
        h(
          'div',
          { class: 'admin-nav__foot' },
          h('a', { class: 'admin-nav__link', href: '/', target: '_blank', rel: 'noopener' }, '수혜자 웹'),
          logout,
        ),
      ),
      h(
        'div',
        { class: 'admin-body' },
        h('header', { class: 'admin-head' }, title, h('div', { class: 'admin-head__tools' }, clockLabel, clockButtons)),
        band,
        content,
      ),
    ),
  )

  paintClock()
  paintState(getAdminState())
  const offClock = subscribeClock(paintClock)
  const offState = subscribeAdmin(paintState)

  const sse = openSse(
    '/api/sse/admin',
    'admin',
    (event) => {
      if (event.name === 'EMERGENCY_SOS') {
        flash()
        beep()
        const name = String(event.data['masked_name'] ?? '')
        const dong = String(event.data['dong_name'] ?? '')
        toast(`${name} 님(${dong})이 도움을 요청했어요`)
      }
      if (event.name === 'EMERGENCY_SOS' || event.name === 'SOS_RESOLVED' || event.name === 'SCHEDULE_CHANGED') {
        void reloadAdmin()
      }
    },
    { onReconnect: () => void reloadAdmin() },
  )
  void reloadAdmin()

  return {
    content,
    setTitle(text: string) {
      title.textContent = text
    },
    dispose() {
      sse.close()
      offClock()
      offState()
    },
  }
}

export function householdName(householdId: number): string {
  return findHousehold(householdId)?.masked_name ?? `가구 ${householdId}`
}
