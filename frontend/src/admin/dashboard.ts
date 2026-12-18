// 관제 대시보드 (05_FRONTEND.md §5.2, 06_DESIGN.md §6.2)
import { h, replace } from '../lib/dom'
import type { Cleanup } from '../lib/nav'
import { shortDate } from '../lib/format'
import { HOUSEHOLD_TYPE, RISK_NAME } from '../lib/text'
import type { HouseholdRow, RiskBand } from '../lib/types'
import { riskCell } from '../lib/ui'
import { flagsLine, statusFlags, table, todayBowls, weekCell } from './common'
import { getAdminState, reloadAdmin, subscribeAdmin } from './data'
import { openRegisterPanel } from './register'

type FilterId = 'all' | 'sos' | 'high' | 'check' | 'pending' | 'nosupport'

const FILTERS: Array<{ id: FilterId; label: string; test: (row: HouseholdRow) => boolean }> = [
  { id: 'all', label: '전체', test: () => true },
  { id: 'sos', label: '긴급 도움 요청', test: (row) => row.sos_active },
  { id: 'high', label: '위험도 긴급', test: (row) => row.risk_band === 'HIGH' },
  { id: 'check', label: '식사 확인 필요', test: (row) => row.meal_check_needed },
  { id: 'pending', label: '승인 대기', test: (row) => row.pending_request_count > 0 },
  { id: 'nosupport', label: '예정된 지원 없음', test: (row) => row.next_support_date === null },
]

const PAGE_SIZE = 20
const BANDS: RiskBand[] = ['HIGH', 'MEDIUM', 'LOW', 'UNKNOWN']

export function mountDashboard(content: HTMLElement): Cleanup {
  let filter: FilterId = 'all'
  let search = ''
  let band: '' | RiskBand = ''
  let sort: 'risk' | 'name' = 'risk'
  let page = 1

  const searchInput = h('input', { class: 'input', type: 'search', placeholder: '이름·동 찾기', 'aria-label': '이름 또는 동 찾기' })
  const bandSelect = h(
    'select',
    { class: 'select', 'aria-label': '위험도 고르기' },
    h('option', { value: '' }, '위험도 전체'),
    BANDS.map((item) => h('option', { value: item }, RISK_NAME[item])),
  )
  const sortSelect = h(
    'select',
    { class: 'select', 'aria-label': '정렬' },
    h('option', { value: 'risk' }, '위험도순'),
    h('option', { value: 'name' }, '이름순'),
  )
  const register = h('button', { class: 'btn btn--primary', type: 'button' }, '가구 등록')
  const filterBar = h('div', { class: 'filters', role: 'group', 'aria-label': '요약 거르기' })
  const body = h('div', null)

  searchInput.addEventListener('input', () => {
    search = searchInput.value.trim()
    page = 1
    paint()
  })
  bandSelect.addEventListener('change', () => {
    band = bandSelect.value as '' | RiskBand
    page = 1
    paint()
  })
  sortSelect.addEventListener('change', () => {
    sort = sortSelect.value as 'risk' | 'name'
    paint()
  })
  register.addEventListener('click', () => openRegisterPanel(() => void reloadAdmin()))

  function visibleRows(rows: HouseholdRow[]): HouseholdRow[] {
    const test = FILTERS.find((item) => item.id === filter)!.test
    let result = rows.filter(test)
    if (search) result = result.filter((row) => row.masked_name.includes(search) || row.dong_name.includes(search))
    if (band) result = result.filter((row) => row.risk_band === band)
    if (sort === 'name') result = [...result].sort((a, b) => a.masked_name.localeCompare(b.masked_name, 'ko'))
    return result
  }

  function rowView(row: HouseholdRow): HTMLElement {
    return h(
      'tr',
      { 'data-household-id': row.household_id },
      h('td', null, h('strong', null, row.masked_name)),
      h('td', null, HOUSEHOLD_TYPE[row.household_type] ?? row.household_type),
      h('td', null, row.dong_name),
      h('td', null, riskCell(row.risk_band, row.today_risk)),
      h('td', null, todayBowls(row.today_slots)),
      h('td', null, weekCell(row)),
      h('td', { class: 'cell-num' }, row.next_support_date ? shortDate(row.next_support_date) : '-'),
      h('td', { class: 'cell-flags' }, flagsLine(statusFlags(row)) || '-'),
      h('td', { class: 'actions' }, h('a', { class: 'btn btn--outline', href: `#/admin/household/${row.household_id}` }, '자세히 보기')),
    )
  }

  function pager(total: number): HTMLElement | null {
    const pages = Math.max(1, Math.ceil(total / PAGE_SIZE))
    if (pages <= 1) return null
    const buttons: HTMLElement[] = []
    for (let number = 1; number <= pages; number += 1) {
      buttons.push(
        h(
          'button',
          {
            class: `btn btn--text${number === page ? ' btn--current' : ''}`,
            type: 'button',
            'aria-current': number === page ? 'page' : null,
            onclick: () => {
              page = number
              paint()
            },
          },
          String(number),
        ),
      )
    }
    if (page < pages) {
      buttons.push(
        h(
          'button',
          {
            class: 'btn btn--text',
            type: 'button',
            onclick: () => {
              page += 1
              paint()
            },
          },
          '다음',
        ),
      )
    }
    return h('div', { class: 'pager' }, buttons)
  }

  function paint(): void {
    const state = getAdminState()
    const rows = state.households
    replace(
      filterBar,
      FILTERS.map((item) => {
        const count = rows ? rows.filter(item.test).length : 0
        return h(
          'button',
          {
            class: `filter${item.id === filter ? ' filter--active' : ''}`,
            type: 'button',
            'aria-pressed': String(item.id === filter),
            'data-filter': item.id,
            onclick: () => {
              filter = item.id
              page = 1
              paint()
            },
          },
          item.label,
          h('b', null, String(count)),
        )
      }),
    )
    if (!rows) {
      replace(body, h('p', { class: 'soft' }, state.failed ? '목록을 불러오지 못했어요. 잠시 후 다시 해 주세요' : '불러오는 중이에요'))
      return
    }
    const shown = visibleRows(rows)
    const pages = Math.max(1, Math.ceil(shown.length / PAGE_SIZE))
    if (page > pages) page = pages
    const slice = shown.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE)
    replace(
      body,
      table(
        ['이름', '가구 유형', '동', '위험도', '오늘 아침·점심·저녁', '7일 식사 확보', '다음 지원', '확인할 일', ''],
        slice.length > 0
          ? slice.map(rowView)
          : [h('tr', null, h('td', { colspan: 9, class: 'soft' }, '조건에 맞는 가구가 없어요'))],
      ),
      pager(shown.length),
    )
  }

  replace(
    content,
    filterBar,
    h('div', { class: 'toolbar' }, searchInput, bandSelect, sortSelect, h('span', { class: 'toolbar__spacer' }), register),
    body,
  )
  paint()
  const off = subscribeAdmin(paint)
  return () => off()
}
