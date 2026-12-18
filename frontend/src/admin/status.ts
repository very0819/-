// 처리 현황 (05_FRONTEND.md §5.7). 요약은 관제 목록에서 센다. 동네별 미충족 수요는 regional-gaps.
import { get } from '../lib/api'
import { dateTimeShort, shortDate } from '../lib/format'
import { h, replace } from '../lib/dom'
import type { Cleanup } from '../lib/nav'
import { NEED_TYPE_TEXT, TIME_SLOT_TEXT } from '../lib/text'
import type { HouseholdRow, RegionalGaps } from '../lib/types'
import { riskCell } from '../lib/ui'
import { flagsLine, messageOf, statusFlags, table } from './common'
import { getAdminState, subscribeAdmin } from './data'

export function mountStatus(content: HTMLElement): Cleanup {
  let gaps: RegionalGaps | null = null
  let failed: string | null = null
  let closed = false
  const summary = h('div', { class: 'summary-row' })
  const households = h('div', null)
  const gapBox = h('div', { class: 'section' })

  function paintHouseholds(): void {
    const rows = getAdminState().households
    if (!rows) {
      replace(summary)
      replace(households, h('p', { class: 'soft' }, '불러오는 중이에요'))
      return
    }
    const count = (test: (row: HouseholdRow) => boolean) => rows.filter(test).length
    const items: Array<[string, number]> = [
      ['전체 가구', rows.length],
      ['위험도 긴급', count((row) => row.risk_band === 'HIGH')],
      ['긴급 도움 요청', count((row) => row.sos_active)],
      ['승인 대기', count((row) => row.pending_request_count > 0)],
      ['식사 확인 필요', count((row) => row.meal_check_needed)],
    ]
    replace(
      summary,
      items.map(([label, value]) => h('span', null, `${label} `, h('b', { class: 'cell-num' }, String(value)))),
    )
    replace(
      households,
      table(
        ['이름', '위험도', '부족 끼니', '다음 지원', '확인할 일', ''],
        rows.map((row) =>
          h(
            'tr',
            null,
            h('td', null, h('strong', null, row.masked_name), ` ${row.dong_name}`),
            h('td', null, riskCell(row.risk_band, row.today_risk)),
            h('td', { class: 'cell-num' }, `${row.uncovered_meals_7d}끼`),
            h('td', { class: 'cell-num' }, row.next_support_date ? shortDate(row.next_support_date) : '-'),
            h('td', { class: 'cell-flags' }, flagsLine(statusFlags(row)) || '-'),
            h('td', { class: 'actions' }, h('a', { class: 'btn btn--outline', href: `#/admin/household/${row.household_id}` }, '열기')),
          ),
        ),
      ),
    )
  }

  function paintGaps(): void {
    if (!gaps) {
      replace(gapBox, h('h2', null, '동네별 미충족 수요'), h('p', { class: 'soft' }, failed ?? '불러오는 중이에요'))
      return
    }
    replace(
      gapBox,
      h('h2', null, '동네별 미충족 수요'),
      table(
        ['동', '가구', '긴급 도움 요청', '식사처', '무료급식소', '저염식', '아동급식카드', '미충족 수요'],
        gaps.gaps.map((gap) =>
          h(
            'tr',
            null,
            h('td', null, h('strong', null, gap.dong_name)),
            h('td', { class: 'cell-num' }, String(gap.household_count)),
            h('td', { class: 'cell-num' }, String(gap.active_sos_count)),
            h('td', { class: 'cell-num' }, String(gap.total_places)),
            h('td', { class: 'cell-num' }, String(gap.free_meal_count)),
            h('td', { class: 'cell-num' }, String(gap.low_sodium_count)),
            h('td', { class: 'cell-num' }, String(gap.child_card_count)),
            h('td', { class: 'cell-num' }, String(gap.unmet_need_count)),
          ),
        ),
      ),
      h('h2', null, '최근 미충족 수요'),
      table(
        ['접수 시각', '동', '종류', '시간대', '내용'],
        gaps.recent_unmet_needs.length === 0
          ? [h('tr', null, h('td', { colspan: 5, class: 'soft' }, '최근 기록이 없어요'))]
          : gaps.recent_unmet_needs.map((item) =>
              h(
                'tr',
                null,
                h('td', null, dateTimeShort(item.created_at)),
                h('td', null, item.dong_name),
                h('td', null, NEED_TYPE_TEXT[item.need_type] ?? item.need_type),
                h('td', null, TIME_SLOT_TEXT[item.time_slot] ?? item.time_slot),
                h('td', null, item.summary),
              ),
            ),
      ),
    )
  }

  async function loadGaps(): Promise<void> {
    try {
      const result = await get<RegionalGaps>('/api/admin/regional-gaps')
      if (closed) return
      gaps = result
      failed = null
    } catch (error) {
      if (closed) return
      failed = messageOf(error)
    }
    paintGaps()
  }

  replace(content, summary, households, gapBox)
  paintHouseholds()
  paintGaps()
  void loadGaps()
  const off = subscribeAdmin(() => {
    paintHouseholds()
    void loadGaps()
  })
  return () => {
    closed = true
    off()
  }
}
