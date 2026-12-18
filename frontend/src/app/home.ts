// 수혜자 홈 (05_FRONTEND.md §4.2, 06_DESIGN.md §5.2). 위험 지수·위험 단계는 이 화면에 나오지 않는다.
import { ApiError, get } from '../lib/api'
import { dateLabel, won } from '../lib/format'
import { h, replace, toast } from '../lib/dom'
import { go } from '../lib/nav'
import type { Cleanup } from '../lib/nav'
import { getUser, maskedNameOf } from '../lib/session'
import { openSse } from '../lib/sse'
import {
  MEAL_NAME,
  MEAL_ORDER,
  errorText,
  homeSlotLabel,
  slotAria,
  statusText,
} from '../lib/text'
import type { Home, MealSlot, Policy, Slot } from '../lib/types'
import { bowl, bowlKindOf, confirmSheet, lockWhile, openSheet } from '../lib/ui'
import { sendMealCheck, sendSos } from './sos'
import { buildAppShell } from './shell'

const LOW_BALANCE_LIMIT = 10000

function serviceShort(service: string): string {
  if (service === 'LUNCHBOX') return '도시락'
  if (service === 'FREE_MEAL') return '급식소'
  return '카드'
}

export function mountHome(root: HTMLElement): Cleanup {
  const user = getUser('app')
  const householdId = user?.household_id ?? 0
  const shell = buildAppShell(root, 'home')
  let previous: Map<MealSlot, string> | null = null
  let closed = false

  async function runSos(button: HTMLButtonElement): Promise<void> {
    const ok = await confirmSheet('도움을 요청할까요?', '담당 복지사에게 바로 알려요.', '도움 요청하기', {
      danger: true,
    })
    if (!ok) return
    await lockWhile(button, async () => {
      try {
        await sendSos(user!.user_id, householdId)
        toast('담당 복지사님께 알렸어요')
      } catch (error) {
        toast(errorText(error instanceof ApiError ? error.code : undefined))
      }
      await load()
    })
  }

  async function runCheck(button: HTMLButtonElement, status: 'GOOD' | 'LOW'): Promise<void> {
    await lockWhile(button, async () => {
      try {
        await sendMealCheck(householdId, status)
      } catch (error) {
        toast(errorText(error instanceof ApiError ? error.code : undefined))
        return
      }
      const sheet = openSheet('기록했어요')
      if (status === 'LOW') {
        sheet.body.append(
          h('p', null, '기록했어요. 필요하면 지원을 신청해 보세요'),
          h(
            'button',
            {
              class: 'btn btn--primary btn--block',
              type: 'button',
              onclick: () => {
                sheet.close()
                go('#/support/apply')
              },
            },
            '식사 신청하기',
          ),
        )
      } else {
        sheet.body.append(
          h('p', null, '기록했어요'),
          h('button', { class: 'btn btn--primary btn--block', type: 'button', onclick: () => sheet.close() }, '확인'),
        )
      }
      await load()
    })
  }

  function bowlCell(mealSlot: MealSlot, slot: Slot, animate: boolean): HTMLElement {
    const kind = bowlKindOf(slot.slot_state)
    const before = previous?.get(mealSlot)
    const rise = animate && before !== undefined && before !== 'full' && kind === 'full'
    const label = homeSlotLabel(slot)
    return h(
      'div',
      { class: 'bowl-cell' },
      bowl(kind, slotAria(mealSlot, slot), { rise }),
      h('h3', null, MEAL_NAME[mealSlot]),
      h('p', null, label),
      slot.display_status === 'ATTENDANCE_UNCONFIRMED' ? h('p', { class: 'small soft' }, '출석 확인 안 됨') : null,
    )
  }

  function nextSupportLine(home: Home): HTMLElement {
    const next = home.next_support
    if (!next) {
      return h('p', { class: 'next-support' }, h('span', { class: 'soft' }, '예정된 지원이 없어요'))
    }
    const status = statusText(next.display_status, next.status)
    const delivery = next.delivery_date ? ` 배송일 ${dateLabel(next.delivery_date)}` : ''
    return h(
      'p',
      { class: 'next-support' },
      h('span', { class: 'soft' }, '다음 지원'),
      h(
        'span',
        { class: 'strong' },
        `${dateLabel(next.service_date)} ${MEAL_NAME[next.meal_slot]} ${serviceShort(next.service_type)} (${status})${delivery}`,
      ),
    )
  }

  function checkBand(home: Home): HTMLElement {
    if (home.sos_active) {
      const again = h(
        'button',
        { class: 'btn btn--outline btn--block', type: 'button', 'data-action': 'sos-again' },
        '아직 도움이 필요해요, 다시 알리기',
      )
      again.addEventListener('click', () => void runSos(again))
      return h(
        'section',
        { class: 'band band--paper', 'aria-labelledby': 'check-title' },
        h(
          'div',
          { class: 'sos-box', role: 'status' },
          h('h2', { id: 'check-title' }, '담당 복지사님께 알렸어요'),
          h('p', null, '연락을 기다려 주세요. 급하면 119에 전화하세요.'),
          again,
        ),
      )
    }
    const good = h('button', { class: 'btn btn--outline btn--block', type: 'button', 'data-action': 'good' }, '잘 먹었어요!')
    const low = h('button', { class: 'btn btn--outline btn--block', type: 'button', 'data-action': 'low' }, '조금 부족해요')
    const sos = h(
      'button',
      { class: 'btn btn--danger btn--block btn--sos', type: 'button', 'data-action': 'sos' },
      '식사 어려움',
      h('span', { class: 'btn-sub' }, '담당 복지사에게 바로 알려요'),
    )
    good.addEventListener('click', () => void runCheck(good, 'GOOD'))
    low.addEventListener('click', () => void runCheck(low, 'LOW'))
    sos.addEventListener('click', () => void runSos(sos))
    return h(
      'section',
      { class: 'band band--paper', 'aria-labelledby': 'check-title' },
      h('h2', { id: 'check-title' }, '오늘 식사는 어떠셨어요?'),
      home.checked_today ? h('p', { class: 'small soft' }, '오늘 이미 알려 주셨어요. 다시 눌러도 돼요') : null,
      h('div', { class: 'mealcheck' }, good, low, sos),
    )
  }

  function voucherBand(home: Home, hasCard: boolean): HTMLElement {
    if (!hasCard) {
      return h(
        'section',
        { class: 'band' },
        h('h2', null, '꿈나무카드'),
        h('p', { class: 'soft' }, '지금은 이용할 수 있는 카드 지원이 없어요'),
        h(
          'a',
          { class: 'btn btn--outline btn--block', href: '#/support/policies' },
          '받을 수 있는 지원 보기',
        ),
      )
    }
    const limit = home.monthly_voucher_limit
    const balance = home.voucher_balance
    const used = Math.max(0, limit - balance)
    const ratio = limit > 0 ? Math.min(1, Math.max(0, balance / limit)) : 0
    const limitText = limit % 10000 === 0 ? `${limit / 10000}만 원 중` : `${won(limit)} 중`
    const bar = h('div', { class: 'voucher__bar', role: 'img', 'aria-label': `남은 금액 ${Math.round(ratio * 100)}퍼센트` })
    const fill = h('div', { class: 'voucher__fill' })
    fill.style.width = `${Math.round(ratio * 100)}%`
    bar.appendChild(fill)
    return h(
      'section',
      { class: 'band', 'aria-labelledby': 'voucher-title' },
      h('h2', { id: 'voucher-title' }, '꿈나무카드'),
      h('p', { class: 'num' }, `${won(balance)} 남았어요`),
      bar,
      h('p', { class: 'small soft' }, `${limitText}, 이번 달 쓴 금액 ${won(used)}`),
      balance < LOW_BALANCE_LIMIT ? h('p', { class: 'low-balance strong' }, '잔액이 얼마 남지 않았어요') : null,
    )
  }

  function render(home: Home, policies: Policy[]): void {
    const hasCard = policies.some((policy) => policy.service_type === 'MEAL_CARD')
    const name = maskedNameOf(user?.display_name ?? '')
    const slots = MEAL_ORDER.map((meal) => {
      const found = home.today.slots.find((slot) => slot.meal_slot === meal)
      return { meal, slot: found ?? ({ meal_slot: meal, need: 'NEED', slot_state: 'GAP', source: null } as Slot) }
    })
    const animate = previous !== null
    const cells = slots.map(({ meal, slot }) => bowlCell(meal, slot, animate))
    previous = new Map(slots.map(({ meal, slot }) => [meal, bowlKindOf(slot.slot_state)]))

    const attend = h('a', { class: 'btn btn--outline', href: '#/attend' }, '무료급식소 출석하기')
    const apply = h('a', { class: 'btn btn--primary', href: '#/support/apply' }, '식사 신청하기')
    replace(
      shell.content,
      h(
        'section',
        { class: 'band' },
        h('h1', { class: 'greet' }, `${name} 님,`),
        h('p', { class: 'soft' }, '오늘 세 끼를 같이 볼게요'),
        h('div', { class: 'bowls', 'data-bowls': '' }, cells),
        nextSupportLine(home),
      ),
      checkBand(home),
      voucherBand(home, hasCard),
      h('section', { class: 'band band--paper' }, h('div', { class: 'btn-row' }, attend, apply)),
    )
  }

  async function load(): Promise<void> {
    if (closed) return
    try {
      const [home, policies] = await Promise.all([
        get<Home>(`/api/app/home/${householdId}`),
        get<Policy[]>('/api/app/policies').catch(() => [] as Policy[]),
      ])
      if (closed) return
      render(home, policies)
    } catch (error) {
      if (closed) return
      if (error instanceof ApiError && error.status === 401) return
      const retry = h('button', { class: 'btn btn--primary btn--block', type: 'button' }, '다시 불러오기')
      retry.addEventListener('click', () => void load())
      replace(
        shell.content,
        h(
          'section',
          { class: 'band' },
          h('p', null, errorText(error instanceof ApiError ? error.code : undefined)),
          retry,
        ),
      )
    }
  }

  void load()
  const sse = openSse(
    `/api/sse/app/${householdId}`,
    'app',
    (event) => {
      if (event.name === 'SOS_RESOLVED' || event.name === 'SCHEDULE_CHANGED') void load()
    },
    { onReconnect: () => void load() },
  )

  return () => {
    closed = true
    sse.close()
    shell.dispose()
  }
}
