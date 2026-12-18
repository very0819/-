// 식사 확인 필요 (05_FRONTEND.md §5.5)
import { get, post } from '../lib/api'
import { timeHM } from '../lib/format'
import { h, replace, toast } from '../lib/dom'
import type { Cleanup } from '../lib/nav'
import { MEAL_CHECK_OUTCOMES, MEAL_CHECK_REASON, MEAL_NAME } from '../lib/text'
import type { MealCheckItem } from '../lib/types'
import { lockWhile, riskCell } from '../lib/ui'
import { messageOf, table } from './common'
import { reloadAdmin, subscribeAdmin } from './data'

interface ResultOut {
  schedule_id: number
  status: string
  check_outcome: string | null
  check_attempts: number
  in_list: boolean
}

export function mountMealChecks(content: HTMLElement): Cleanup {
  let items: MealCheckItem[] | null = null
  let failed: string | null = null
  let closed = false
  let timer: number | null = null
  const body = h('div', null)

  async function load(): Promise<void> {
    try {
      const list = await get<MealCheckItem[]>('/api/admin/meal-checks')
      if (closed) return
      items = list
      failed = null
    } catch (error) {
      if (closed) return
      failed = messageOf(error)
    }
    paint()
  }

  function send(item: MealCheckItem, outcome: string, button: HTMLButtonElement): void {
    void lockWhile(button, async () => {
      try {
        const result = await post<ResultOut>(`/api/admin/meal-checks/${item.schedule_id}/result`, { outcome })
        if (!result.in_list && items) items = items.filter((row) => row.schedule_id !== item.schedule_id)
        toast(result.in_list ? `연락 시도를 기록했어요 (${result.check_attempts}번째)` : '결과를 남겼어요')
        paint()
        await reloadAdmin()
        await load()
      } catch (error) {
        toast(messageOf(error, { INVALID_STATE_TRANSITION: '이미 다른 결과로 처리됐어요' }))
        await load()
      }
    })
  }

  function paint(): void {
    if (!items) {
      replace(body, h('p', { class: 'soft' }, failed ?? '불러오는 중이에요'))
      return
    }
    replace(
      body,
      failed ? h('p', { class: 'notice notice--danger' }, failed) : null,
      table(
        ['가구', '동', '이유', '기관', '끼니', '위험도', '확인할 일', '시도', ''],
        items.length === 0
          ? [h('tr', null, h('td', { colspan: 9, class: 'soft' }, '지금 확인할 식사가 없어요'))]
          : items.map((item) => {
              const buttons = MEAL_CHECK_OUTCOMES.map((outcome) => {
                const button = h(
                  'button',
                  { class: 'btn btn--outline', type: 'button', 'data-outcome': outcome.code },
                  outcome.label,
                )
                button.addEventListener('click', () => send(item, outcome.code, button))
                return button
              })
              const flags = [item.sos_active ? '긴급 도움 요청' : null, item.has_contact_person ? null : '연락인 없음'].filter(Boolean)
              return h(
                'tr',
                { 'data-schedule-id': item.schedule_id },
                h('td', null, h('strong', null, item.masked_name)),
                h('td', null, item.dong_name),
                h('td', null, MEAL_CHECK_REASON[item.reason] ?? item.reason),
                h('td', null, item.institution_name ?? '-'),
                h('td', null, `${MEAL_NAME[item.meal_slot]} ${timeHM(item.meal_end)}까지`),
                h('td', null, riskCell(item.risk_band, item.today_risk)),
                h('td', { class: 'cell-flags' }, flags.length > 0 ? flags.join(', ') : '-'),
                h('td', { class: 'cell-num' }, `${item.check_attempts}번`),
                h(
                  'td',
                  { class: 'actions' },
                  buttons,
                  h('a', { class: 'btn btn--text', href: `#/admin/household/${item.household_id}` }, '가구 열기'),
                ),
              )
            }),
      ),
    )
  }

  replace(content, body)
  paint()
  void load()
  const off = subscribeAdmin(() => {
    if (timer !== null) window.clearTimeout(timer)
    timer = window.setTimeout(() => void load(), 300)
  })
  return () => {
    closed = true
    if (timer !== null) window.clearTimeout(timer)
    off()
  }
}
