// 위험 예측·식사 지원, 가구 한 곳 (05_FRONTEND.md §5.3, 06_DESIGN.md §6.3). 그래프를 그리지 않는다(결정 21).
import { ApiError, get, post, put } from '../lib/api'
import { dateLabel, shortDateDay } from '../lib/format'
import { h, replace, toast } from '../lib/dom'
import type { Cleanup } from '../lib/nav'
import { getUser } from '../lib/session'
import {
  ACTOR_ROLE,
  ELIGIBILITY_ADMIN,
  FOLLOW_UP_OUTCOMES,
  HOUSEHOLD_TYPE,
  MEAL_NAME,
  MEAL_ORDER,
  SERVICE_NAME,
  WEEKDAY_NAME,
  serviceShortLabel,
  slotShortLabel,
  statusText,
} from '../lib/text'
import type {
  HistoryView,
  HouseholdRow,
  MealNeeds,
  MealSlot,
  Policy,
  ScheduleDay,
  ScheduleView,
} from '../lib/types'
import { bowl, bowlKindOf, lockWhile, riskBadge, riskCell } from '../lib/ui'
import { flagsLine, messageOf, statusFlags, table, todayBowls } from './common'
import { findHousehold, getAdminState, reloadAdmin, subscribeAdmin } from './data'
import {
  forceLogout,
  openCancelPanel,
  openProfilePanel,
  openRequestPanel,
  openUrgentPanel,
  resetPassword,
} from './household-actions'

const CANCELLABLE = ['PENDING', 'CONFIRMED', 'PLANNED']

/** 가구를 아직 고르지 않았을 때: 목록에서 고른다 */
function mountPicker(content: HTMLElement): Cleanup {
  function paint(): void {
    const rows = getAdminState().households
    if (!rows) {
      replace(content, h('p', { class: 'soft' }, '불러오는 중이에요'))
      return
    }
    replace(
      content,
      h('p', { class: 'soft' }, '위험 예측과 식사 지원을 볼 가구를 고르세요'),
      table(
        ['이름', '동', '위험도', '확인할 일', ''],
        rows.map((row) =>
          h(
            'tr',
            null,
            h('td', null, h('strong', null, row.masked_name)),
            h('td', null, row.dong_name),
            h('td', null, riskCell(row.risk_band, row.today_risk)),
            h('td', { class: 'cell-flags' }, flagsLine(statusFlags(row)) || '-'),
            h('td', { class: 'actions' }, h('a', { class: 'btn btn--outline', href: `#/admin/household/${row.household_id}` }, '열기')),
          ),
        ),
      ),
    )
  }
  paint()
  return subscribeAdmin(paint)
}

export function mountHousehold(content: HTMLElement, householdId: number | null): Cleanup {
  if (householdId === null) return mountPicker(content)
  const id = householdId
  const userId = getUser('admin')?.user_id ?? 0

  let schedule: ScheduleView | null = null
  let policies: Policy[] = []
  let history: HistoryView | null = null
  let needsInfo: MealNeeds | null = null
  let draft: MealNeeds['grid'] | null = null
  let openDay: string | null = null
  let fixedSos: number | null = null
  let loadError: string | null = null
  let closed = false
  let timer: number | null = null

  const headBox = h('div', { class: 'section' })
  const sosBox = h('div', { class: 'section' })
  const riskBox = h('div', { class: 'section' })
  const mealBox = h('div', { class: 'section' })
  const needsBox = h('div', { class: 'section' })
  const policyBox = h('div', { class: 'section' })
  const listBox = h('div', { class: 'section' })

  function currentRow(): HouseholdRow | undefined {
    return findHousehold(id)
  }

  /* ----- 머리: 이름, 위험도, 상태, 조치 버튼 ----- */
  function paintHead(): void {
    const row = currentRow()
    if (!row) {
      replace(headBox, h('p', { class: 'soft' }, getAdminState().households ? '찾을 수 없는 가구예요' : '불러오는 중이에요'))
      return
    }
    const urgent = h('button', { class: 'btn btn--danger', type: 'button' }, '긴급 도시락 보내기')
    urgent.addEventListener('click', () =>
      openUrgentPanel({
        householdId: id,
        userId,
        reviewedSosLogId: findHousehold(id)?.active_sos_log_id ?? null,
        policies,
        onDone: () => void refreshAll(),
      }),
    )
    const request = h('button', { class: 'btn btn--outline', type: 'button' }, '식사 지원 신청')
    request.addEventListener('click', () => openRequestPanel({ householdId: id, userId, policies, onDone: () => void refreshAll() }))
    const profile = h('button', { class: 'btn btn--outline', type: 'button' }, '연락처 보기')
    profile.addEventListener('click', () => openProfilePanel(id))
    const reset = h('button', { class: 'btn btn--outline', type: 'button' }, '비밀번호 재설정')
    reset.addEventListener('click', () => void resetPassword(id))
    const logout = h('button', { class: 'btn btn--outline', type: 'button' }, '모든 기기 로그아웃')
    logout.addEventListener('click', () => void forceLogout(id))
    const flags = statusFlags(row)
    replace(
      headBox,
      h(
        'div',
        { class: 'hh-head' },
        h('h2', null, `${row.masked_name} 님`),
        h('span', { class: 'soft' }, `${row.dong_name}, ${HOUSEHOLD_TYPE[row.household_type] ?? row.household_type}`),
        riskCell(row.risk_band, row.today_risk),
        h('div', { class: 'hh-head__actions' }, urgent, request, profile, reset, logout),
      ),
      h('p', { class: 'text-narrow' }, flags.length > 0 ? flags.join(', ') : '지금 확인할 일이 없어요'),
      h('div', { class: 'summary-row small soft' }, h('span', null, '오늘 세 끼'), todayBowls(row.today_slots, 24)),
    )
  }

  /* ----- 도움 요청 처리 ----- */
  function paintSos(): void {
    const row = currentRow()
    if (!row || !row.sos_active) {
      replace(sosBox)
      return
    }
    if (fixedSos === null) fixedSos = row.active_sos_log_id
    const error = h('div', { class: 'notice notice--danger hidden', role: 'alert' })
    const buttons = FOLLOW_UP_OUTCOMES.map((outcome) => {
      const button = h('button', { class: 'btn btn--outline', type: 'button', 'data-outcome': outcome.code }, outcome.label)
      button.addEventListener('click', () => {
        void lockWhile(button, async () => {
          error.classList.add('hidden')
          try {
            await post(`/api/admin/households/${id}/sos/${fixedSos}/follow-up`, { outcome: outcome.code })
            toast('도움 요청을 처리했어요')
            await refreshAll()
          } catch (failure) {
            error.classList.remove('hidden')
            error.textContent = messageOf(failure, {
              SOS_NOT_LATEST_ACTIVE: '새 도움 요청이 들어왔어요. 화면을 새로 고쳐 주세요',
              OUTCOME_CONFLICT: '이미 해결로 처리된 요청이에요',
            })
            if (failure instanceof ApiError && failure.code === 'SOS_NOT_LATEST_ACTIVE') {
              await reloadAdmin()
              fixedSos = currentRow()?.active_sos_log_id ?? null
            }
          }
        })
      })
      return button
    })
    replace(sosBox, h('h2', null, '도움 요청 처리'), error, h('div', { class: 'btn-row' }, buttons))
  }

  /* ----- 향후 7일 위험도: 7일 밥상 띠(크게) ----- */
  function dayCell(day: ScheduleDay, index: number): HTMLElement {
    const unknown = day.projected_risk === null || day.projected_risk === undefined
    const bowls = h('span', { class: 'risk-day__bowls' })
    for (const meal of ['LUNCH', 'DINNER', 'BREAKFAST'] as MealSlot[]) {
      const slot = day.slots.find((item) => item.meal_slot === meal)
      const state = slot ? slot.slot_state : 'GAP'
      const label = `${MEAL_NAME[meal]} ${slot ? slotShortLabel(slot.slot_state) : '없음'}`
      const node = bowl(bowlKindOf(state), label, { size: meal === 'BREAKFAST' ? 16 : 24 })
      node.title = label
      bowls.appendChild(node)
    }
    const button = h(
      'button',
      {
        class: `risk-day${index === 0 ? ' risk-day--today' : ''}${openDay === day.date ? ' risk-day--open' : ''}`,
        type: 'button',
        'aria-expanded': String(openDay === day.date),
        'data-date': day.date,
        onclick: () => {
          openDay = openDay === day.date ? null : day.date
          paintRisk()
        },
      },
      h('span', { class: 'risk-day__date' }, shortDateDay(day.date)),
      h('span', { class: 'risk-day__num' }, unknown ? '—' : String(day.projected_risk)),
      riskBadge(unknown ? 'UNKNOWN' : day.risk_band),
      unknown ? h('span', { class: 'risk-day__note' }, `확보 ${day.covered} / 부족 ${day.shortage}`) : null,
      bowls,
    )
    return button
  }

  function paintRisk(): void {
    if (!schedule) {
      replace(riskBox, h('h2', null, '향후 7일 위험도'), h('p', { class: 'soft' }, loadError ?? '불러오는 중이에요'))
      return
    }
    const days = schedule.days
    const baseline = days[0]?.baseline_risk
    const opened = days.find((day) => day.date === openDay)
    replace(
      riskBox,
      h('h2', null, '향후 7일 위험도'),
      h('p', { class: 'strong' }, baseline === null || baseline === undefined ? '기본 위험 지수 정보 부족' : `기본 위험 지수 ${baseline}`),
      h('div', { class: 'risk-strip', 'data-risk-strip': '' }, days.map(dayCell)),
      opened
        ? h(
            'ul',
            { class: 'factors', 'data-factors': opened.date },
            opened.factors && opened.factors.length > 0
              ? opened.factors.map((text) => h('li', null, text))
              : h('li', null, '판단 근거가 없어요'),
          )
        : null,
    )
  }

  /* ----- 7일 식사표 ----- */
  function paintMeals(): void {
    if (!schedule) {
      replace(mealBox)
      return
    }
    replace(
      mealBox,
      h('h2', null, '7일 식사표'),
      table(
        ['날짜', ...MEAL_ORDER.map((meal) => MEAL_NAME[meal])],
        schedule.days.map((day) =>
          h(
            'tr',
            null,
            h('td', null, dateLabel(day.date)),
            MEAL_ORDER.map((meal) => {
              const slot = day.slots.find((item) => item.meal_slot === meal)
              const text = slot
                ? `${slotShortLabel(slot.slot_state)}${slot.service_type ? ` ${serviceShortLabel(slot.service_type)}` : ''}`
                : '없음'
              return h('td', null, h('span', { class: 'cell-bowls' }, bowl(bowlKindOf(slot?.slot_state ?? 'GAP'), `${MEAL_NAME[meal]} ${text}`, { size: 20 }), text))
            }),
          ),
        ),
      ),
    )
  }

  /* ----- 필요 끼니 바꾸기 ----- */
  function paintNeeds(): void {
    if (!needsInfo || !draft) {
      replace(needsBox, h('h2', null, '필요 끼니 바꾸기'), h('p', { class: 'soft' }, '불러오는 중이에요'))
      return
    }
    const grid = draft
    const save = h('button', { class: 'btn btn--primary', type: 'button' }, '저장하기')
    save.addEventListener('click', () => {
      void lockWhile(save, async () => {
        try {
          await put(`/api/admin/households/${id}/meal-needs`, { grid })
          toast('필요 끼니를 저장했어요')
          await refreshAll()
        } catch (failure) {
          toast(messageOf(failure))
        }
      })
    })
    replace(
      needsBox,
      h('h2', null, '필요 끼니 바꾸기'),
      h('p', { class: 'small soft' }, needsInfo.is_default ? '지금은 기본값이에요. 요일마다 지원이 필요한 끼니를 고르세요' : '요일마다 지원이 필요한 끼니를 고르세요'),
      h(
        'table',
        { class: 'need-grid' },
        h('thead', null, h('tr', null, h('th', null, '요일'), MEAL_ORDER.map((meal) => h('th', null, MEAL_NAME[meal])))),
        h(
          'tbody',
          null,
          WEEKDAY_NAME.map((name, index) => {
            const key = String(index + 1)
            return h(
              'tr',
              null,
              h('th', { scope: 'row' }, name),
              MEAL_ORDER.map((meal) => {
                const value = grid[key]?.[meal] ?? 'SELF'
                return h(
                  'td',
                  null,
                  h(
                    'button',
                    {
                      class: `need-cell${value === 'NEED' ? ' need-cell--need' : ''}`,
                      type: 'button',
                      'aria-pressed': String(value === 'NEED'),
                      'data-cell': `${key}-${meal}`,
                      onclick: () => {
                        grid[key] = { ...grid[key], [meal]: value === 'NEED' ? 'SELF' : 'NEED' }
                        paintNeeds()
                      },
                    },
                    value === 'NEED' ? '지원 필요' : '직접',
                  ),
                )
              }),
            )
          }),
        ),
      ),
      save,
    )
  }

  /* ----- 받을 수 있는 지원 ----- */
  function paintPolicies(): void {
    replace(
      policyBox,
      h('h2', null, '받을 수 있는 지원'),
      policies.length === 0
        ? h('p', { class: 'soft' }, '불러오는 중이에요')
        : table(
            ['지원', '판정', '확인할 점'],
            policies.map((policy) =>
              h(
                'tr',
                null,
                h('td', null, policy.name),
                h('td', null, h('strong', null, ELIGIBILITY_ADMIN[policy.eligibility] ?? policy.eligibility)),
                h(
                  'td',
                  { class: 'cell-flags' },
                  policy.unknown_requirements.length > 0
                    ? policy.unknown_requirements.map((item) => `${item.label}: ${item.how_to_confirm}`).join(' / ')
                    : '-',
                ),
              ),
            ),
          ),
    )
  }

  /* ----- 앞으로의 지원 목록과 취소 (N30) ----- */
  function paintList(): void {
    replace(
      listBox,
      h('h2', null, '앞으로의 지원'),
      !history
        ? h('p', { class: 'soft' }, '불러오는 중이에요')
        : table(
            ['날짜', '끼니', '종류', '기관', '상태', '요청자', ''],
            history.items.length === 0
              ? [h('tr', null, h('td', { colspan: 7, class: 'soft' }, '앞으로 14일 안에 잡힌 지원이 없어요'))]
              : history.items.map((item) => {
                  const cancel = CANCELLABLE.includes(item.status)
                    ? h('button', { class: 'btn btn--outline', type: 'button', 'data-cancel': item.schedule_id }, '취소')
                    : null
                  cancel?.addEventListener('click', () => openCancelPanel(item, () => void refreshAll()))
                  const by = item.cancelled_by_role ? ` (${ACTOR_ROLE[item.cancelled_by_role] ?? item.cancelled_by_role})` : ''
                  return h(
                    'tr',
                    null,
                    h('td', null, dateLabel(item.service_date)),
                    h('td', null, MEAL_NAME[item.meal_slot]),
                    h('td', null, `${SERVICE_NAME[item.service_type]}${item.is_urgent ? ' (긴급)' : ''}`),
                    h('td', null, item.institution_name ?? item.place_name ?? '-'),
                    h('td', null, `${statusText(item.display_status, item.status)}${by}`),
                    h('td', null, item.requester_role ? (ACTOR_ROLE[item.requester_role] ?? item.requester_role) : '-'),
                    h('td', { class: 'actions' }, cancel),
                  )
                }),
          ),
    )
  }

  function paintAll(): void {
    paintHead()
    paintSos()
    paintRisk()
    paintMeals()
    paintNeeds()
    paintPolicies()
    paintList()
  }

  async function loadData(): Promise<void> {
    const base = `/api/admin/households/${id}`
    const [scheduleResult, policyResult, needsResult, listResult] = await Promise.allSettled([
      get<ScheduleView>(`${base}/schedule`),
      get<Policy[]>(`${base}/policies`),
      get<MealNeeds>(`${base}/meal-needs`),
      get<HistoryView>(`${base}/schedules`),
    ])
    if (closed) return
    loadError = null
    if (scheduleResult.status === 'fulfilled') schedule = scheduleResult.value
    else loadError = messageOf(scheduleResult.reason)
    if (policyResult.status === 'fulfilled') policies = policyResult.value
    if (needsResult.status === 'fulfilled') {
      needsInfo = needsResult.value
      draft = JSON.parse(JSON.stringify(needsResult.value.grid)) as MealNeeds['grid']
    }
    if (listResult.status === 'fulfilled') history = listResult.value
    paintAll()
  }

  async function refreshAll(): Promise<void> {
    await reloadAdmin()
    await loadData()
  }

  /* 목록·SSE로 다시 조회했을 때: 머리와 도움 요청만 바로 다시 그리고, 일정은 잠시 뒤 한 번 다시 읽는다 */
  const off = subscribeAdmin(() => {
    if (closed) return
    paintHead()
    paintSos()
    if (timer !== null) window.clearTimeout(timer)
    timer = window.setTimeout(() => void loadData(), 400)
  })

  replace(content, headBox, sosBox, riskBox, mealBox, needsBox, policyBox, listBox)
  fixedSos = currentRow()?.active_sos_log_id ?? null
  paintAll()
  void loadData()
  if (!getAdminState().households) void reloadAdmin()

  return () => {
    closed = true
    if (timer !== null) window.clearTimeout(timer)
    off()
  }
}
