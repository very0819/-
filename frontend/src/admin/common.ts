// 관제 화면 공통 부품: 상태 문구, 오늘 세 끼, 7일 밥상 띠, 표, 오류 문구.
import { ApiError } from '../lib/api'
import { h, svgFromMarkup } from '../lib/dom'
import type { Child } from '../lib/dom'
import { shortDate } from '../lib/format'
import {
  MEAL_NAME,
  MEAL_ORDER,
  errorText,
  serviceShortLabel,
  slotShortLabel,
} from '../lib/text'
import type { HouseholdRow, Slot, WeekDay } from '../lib/types'
import { bowl, bowlKindOf } from '../lib/ui'

/** 상태 표시(05_FRONTEND.md §5.2 "확인할 일"). 위험 예측 화면에도 같은 문구를 쓴다. */
export function statusFlags(row: HouseholdRow): string[] {
  const flags: string[] = []
  if (row.sos_category === 'URGENT_SUPPORT_NEEDED') flags.push('긴급 지원 필요')
  if (row.sos_category === 'FOLLOW_UP_NEEDED') flags.push('후속 확인 필요')
  if (row.attended_after_sos) flags.push('SOS 뒤 출석')
  if (row.today_not_eaten) flags.push('오늘 식사 못 함')
  if (row.meal_check_needed) flags.push('식사 확인 필요')
  if (row.repeated_no_show) flags.push('반복 미출석')
  if (!row.has_contact_person) flags.push('연락인 없음')
  if (row.pending_request_count > 0) flags.push(`승인 대기 ${row.pending_request_count}건`)
  return flags
}

/** 표 칸용: 두 개를 넘으면 "외 n건" */
export function flagsLine(flags: string[]): string {
  if (flags.length <= 2) return flags.join(', ')
  return `${flags.slice(0, 2).join(', ')} 외 ${flags.length - 2}건`
}

function slotTitle(slot: Slot): string {
  const service = serviceShortLabel(slot.service_type)
  return `${MEAL_NAME[slot.meal_slot]} ${slotShortLabel(slot.slot_state)}${service ? ` (${service})` : ''}`
}

/** 오늘 아침·점심·저녁 그릇 (20px). 글자는 title과 읽기 이름으로만. */
export function todayBowls(slots: Slot[], size = 20): HTMLElement {
  const wrap = h('span', { class: 'cell-bowls' })
  for (const meal of MEAL_ORDER) {
    const slot = slots.find((item) => item.meal_slot === meal)
    const state = slot ? slot.slot_state : 'GAP'
    const label = slot ? slotTitle(slot) : `${MEAL_NAME[meal]} 없음`
    const node = bowl(bowlKindOf(state), label, { size })
    node.title = label
    wrap.appendChild(node)
  }
  return wrap
}

const HATCH =
  '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 14 20" width="14" height="20" aria-hidden="true" focusable="false">' +
  '<rect x="0.5" y="0.5" width="13" height="19" fill="none" stroke="currentColor"/>' +
  '<path d="M0 14L14 4M0 20L14 10M0 8L8 2M6 20L14 14" stroke="currentColor" stroke-width="1" fill="none"/></svg>'

export type WeekKind = 'ok' | 'pending' | 'planned' | 'gap'

export function weekKind(day: WeekDay): WeekKind {
  if (day.shortage === 0) return 'ok'
  if (day.pending > 0) return 'pending'
  if (day.planned > 0) return 'planned'
  return 'gap'
}

const WEEK_TEXT: Record<WeekKind, string> = {
  ok: '확보',
  pending: '승인 대기',
  planned: '이용 계획',
  gap: '부족',
}

/** 7일 밥상 띠. 칸 하나 14x20px. */
export function weekStrip(days: WeekDay[]): HTMLElement {
  const strip = h('span', { class: 'week-strip', role: 'img', 'aria-label': '7일 식사 확보' })
  for (const day of days) {
    const kind = weekKind(day)
    const text = `${shortDate(day.date)} ${WEEK_TEXT[kind]}, 확보 ${day.covered}끼, 부족 ${day.shortage}끼`
    const cell = h('span', { class: `week-cell week-cell--${kind}`, title: text })
    if (kind === 'pending') cell.appendChild(svgFromMarkup(HATCH))
    strip.appendChild(cell)
  }
  return strip
}

export function weekCell(row: HouseholdRow): HTMLElement {
  return h(
    'span',
    null,
    weekStrip(row.week_days),
    h('span', { class: 'week-note' }, `부족 ${row.uncovered_meals_7d}끼`),
  )
}

export function table(headers: string[], rows: HTMLElement[]): HTMLElement {
  return h(
    'table',
    { class: 'admin-table' },
    h('thead', null, h('tr', null, headers.map((text) => h('th', { scope: 'col' }, text)))),
    h('tbody', null, rows),
  )
}

export function row(...cells: Child[]): HTMLTableRowElement {
  return h('tr', null, cells.map((cell) => h('td', null, cell)))
}

export function emptyRow(columns: number, text: string): HTMLElement {
  return h('tr', null, h('td', { colspan: columns, class: 'soft' }, text))
}

/** 오류 → 화면 문구. special에 이 화면에서만 쓰는 문구를 준다. */
export function messageOf(error: unknown, special?: Record<string, string>): string {
  if (error instanceof ApiError) return errorText(error.code, special)
  return errorText(undefined)
}

