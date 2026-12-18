// 지원: 지원사업 / 식사 신청 / 내 신청 (05_FRONTEND.md §4.5).
import { ApiError, get, post } from '../lib/api'
import { dateLabel, dateTimeLabel } from '../lib/format'
import { h, replace, toast } from '../lib/dom'
import type { Cleanup } from '../lib/nav'
import { openSse } from '../lib/sse'
import { getUser } from '../lib/session'
import {
  ELIGIBILITY_TEXT,
  MEAL_NAME,
  MEAL_ORDER,
  SERVICE_NAME,
  errorText,
  slotAria,
  statusText,
} from '../lib/text'
import type { HistoryItem, HistoryView, Policy, ScheduleView, Slot } from '../lib/types'
import { bowl, bowlKindOf, lockWhile } from '../lib/ui'
import { mountApply } from './apply'
import { buildAppShell } from './shell'

export type SupportTab = 'policies' | 'apply' | 'mine'

const CANCEL_ERRORS: Record<string, string> = {
  CANCEL_DEADLINE_PASSED: '취소 마감이 지났어요. 담당 복지사에게 연락해 주세요',
  URGENT_CANCEL_NOT_ALLOWED: '긴급 도시락은 담당자만 취소할 수 있어요',
  INVALID_STATE_TRANSITION: '이미 처리된 식사예요',
}

/* 서버와 무관한 고정 안내. 전화번호와 출처가 정확한지는 프론트 담당이 배포 전에 확인한다. */
const AVAILABLE_NOW = [
  { name: '그냥드림', text: '끼니가 어려울 때 먼저 이용할 수 있는 식료품 지원이에요. 이용 방법은 담당 복지사에게 물어보세요.' },
  { name: '긴급복지지원', text: '갑자기 생활이 어려워졌을 때 신청해요. 보건복지상담센터 129로 문의할 수 있어요.' },
  { name: '서울시 푸드뱅크·마켓', text: '가까운 푸드뱅크·마켓에서 식료품을 받을 수 있어요. 이용 조건은 담당 복지사에게 확인하세요.' },
  { name: '아동급식 지원', text: '아동이 있는 가구는 아동급식 지원을 받을 수 있는지 확인해 보세요.' },
]
const OPENING_SOON = [{ name: '농식품 바우처', text: '곧 열려요. 열리면 이곳에서 알려 드려요.' }]

function tabLinks(active: SupportTab): HTMLElement {
  const tabs: Array<[SupportTab, string, string]> = [
    ['policies', '지원사업', '#/support/policies'],
    ['apply', '식사 신청', '#/support/apply'],
    ['mine', '내 신청', '#/support/mine'],
  ]
  return h(
    'nav',
    { class: 'subtabs', 'aria-label': '지원 메뉴' },
    tabs.map(([id, label, href]) =>
      h('a', { class: `subtab${id === active ? ' subtab--active' : ''}`, href, 'aria-current': id === active ? 'page' : null }, label),
    ),
  )
}

function policiesView(content: HTMLElement, policies: Policy[]): void {
  replace(
    content,
    h(
      'section',
      { class: 'band' },
      h('h1', null, '받을 수 있는 식사 지원'),
      policies.length === 0 ? h('p', { class: 'soft' }, '지금 받을 수 있는 식사 지원이 없어요') : null,
      h(
        'ul',
        { class: 'rows' },
        policies.map((policy) =>
          h(
            'li',
            null,
            h(
              'div',
              { class: 'rows__main' },
              h('h3', null, policy.name),
              h('p', { class: policy.eligibility === 'ELIGIBLE' ? 'strong' : '' }, ELIGIBILITY_TEXT[policy.eligibility] ?? policy.eligibility),
              policy.unknown_requirements.map((requirement) =>
                h('p', { class: 'soft' }, `${requirement.label}: ${requirement.how_to_confirm}`),
              ),
              h('p', { class: 'small soft' }, `출처: ${policy.source_note}`),
            ),
          ),
        ),
      ),
      h('a', { class: 'btn btn--primary btn--block', href: '#/support/apply' }, '식사 신청하기'),
    ),
    h(
      'section',
      { class: 'band band--paper' },
      h('h2', null, '지금 이용 가능'),
      h('ul', { class: 'rows' }, AVAILABLE_NOW.map((item) => h('li', null, h('div', { class: 'rows__main' }, h('h3', null, item.name), h('p', { class: 'soft' }, item.text))))),
      h('h2', null, '곧 열려요'),
      h('ul', { class: 'rows' }, OPENING_SOON.map((item) => h('li', null, h('div', { class: 'rows__main' }, h('h3', null, item.name), h('p', { class: 'soft' }, item.text))))),
    ),
  )
}

export function historyStatusText(item: HistoryItem): string {
  if (item.status === 'REJECTED' || item.display_status === 'REJECTED') return '담당자가 승인하지 않았어요'
  if (item.status === 'CANCELLED' || item.display_status === 'CANCELLED') {
    if (item.cancelled_by_role === 'ADMIN') return '담당자가 취소했어요'
    if (item.cancelled_by_role === 'BENEFICIARY') return '내가 취소했어요'
  }
  return statusText(item.display_status, item.status)
}

function mineView(
  content: HTMLElement,
  plan: ScheduleView,
  history: HistoryView,
  onCancel: (item: HistoryItem, button: HTMLButtonElement) => void,
): void {
  const covered = plan.days.reduce((sum, day) => sum + day.covered, 0)
  const rows = plan.days.map((day) => {
    const cells = MEAL_ORDER.map((meal) => {
      const slot = day.slots.find((entry) => entry.meal_slot === meal) ?? ({ meal_slot: meal, slot_state: 'GAP' } as Slot)
      return bowl(bowlKindOf(slot.slot_state), slotAria(meal, slot), { size: 32 })
    })
    return h('div', { class: 'plan-row' }, h('span', null, dateLabel(day.date)), cells)
  })
  const items = history.items.map((item) => {
    const button = item.can_cancel
      ? h('button', { class: 'btn btn--outline', type: 'button', 'data-cancel': String(item.schedule_id) }, '취소하기')
      : null
    button?.addEventListener('click', () => onCancel(item, button as HTMLButtonElement))
    const where = item.service_type === 'MEAL_CARD' ? item.place_name : item.institution_name
    return h(
      'li',
      null,
      h(
        'div',
        { class: 'rows__main' },
        h('h3', null, `${dateLabel(item.service_date)} ${MEAL_NAME[item.meal_slot]}`),
        h('p', null, `${SERVICE_NAME[item.service_type]}${where ? `, ${where}` : ''}`),
        h('p', { class: 'strong' }, historyStatusText(item)),
        item.delivery_date ? h('p', { class: 'soft' }, `배송일 ${dateLabel(item.delivery_date)}`) : null,
        item.can_cancel && item.cancel_deadline
          ? h('p', { class: 'small soft' }, `${dateTimeLabel(item.cancel_deadline)}까지 취소할 수 있어요`)
          : null,
      ),
      button,
    )
  })
  replace(
    content,
    h(
      'section',
      { class: 'band' },
      h('h1', null, '이번 주 식사 계획'),
      h('p', { class: 'soft' }, `확보한 끼니 ${covered}끼 / ${plan.denominator}끼`),
      h(
        'div',
        { 'data-plan': '' },
        h('div', { class: 'plan-row plan-head' }, h('span', null, '날짜'), MEAL_ORDER.map((meal) => h('span', null, MEAL_NAME[meal]))),
        rows,
      ),
    ),
    h(
      'section',
      { class: 'band band--paper' },
      h('h2', null, '신청 내역'),
      items.length === 0 ? h('p', { class: 'soft' }, '신청한 내역이 없어요') : null,
      h('ul', { class: 'rows', 'data-history': '' }, items),
    ),
  )
}

export function mountSupport(root: HTMLElement, tab: SupportTab): Cleanup {
  const user = getUser('app')
  const householdId = user?.household_id ?? 0
  const shell = buildAppShell(root, 'support')
  const body = h('div')
  replace(shell.content, tabLinks(tab), body)
  let closed = false
  let sse: { close(): void } | null = null
  let cleanupApply: Cleanup | void

  async function loadPolicies(): Promise<Policy[]> {
    try {
      return await get<Policy[]>('/api/app/policies')
    } catch (error) {
      if (!closed) toast(errorText(error instanceof ApiError ? error.code : undefined))
      return []
    }
  }

  async function loadMine(): Promise<void> {
    try {
      const [plan, history] = await Promise.all([
        get<ScheduleView>('/api/app/schedule'),
        get<HistoryView>('/api/app/schedules'),
      ])
      if (closed) return
      mineView(body, plan, history, (item, button) => {
        void lockWhile(button, async () => {
          try {
            await post(`/api/app/schedules/${item.schedule_id}/cancel`)
            await loadMine()
          } catch (error) {
            toast(errorText(error instanceof ApiError ? error.code : undefined, CANCEL_ERRORS))
          }
        })
      })
    } catch (error) {
      if (closed) return
      replace(body, h('section', { class: 'band' }, h('p', null, errorText(error instanceof ApiError ? error.code : undefined))))
    }
  }

  if (tab === 'policies') {
    void loadPolicies().then((policies) => {
      if (!closed) policiesView(body, policies)
    })
  } else if (tab === 'apply') {
    void loadPolicies().then((policies) => {
      if (!closed) cleanupApply = mountApply(body, policies)
    })
  } else {
    void loadMine()
    sse = openSse(
      `/api/sse/app/${householdId}`,
      'app',
      (event) => {
        if (event.name === 'SCHEDULE_CHANGED' || event.name === 'SOS_RESOLVED') void loadMine()
      },
      { onReconnect: () => void loadMine() },
    )
  }

  return () => {
    closed = true
    sse?.close()
    if (typeof cleanupApply === 'function') cleanupApply()
    shell.dispose()
  }
}
