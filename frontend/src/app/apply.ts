// 식사 신청: 한 화면에 질문 하나 (05_FRONTEND.md §4.5, 06_DESIGN.md §5.4).
// 프론트가 막는 것은 오늘 이전 날짜와 범위 밖 날짜뿐이다. 마감·공휴일·배송일·정원은 서버가 판단한다.
import { ApiError, get, post } from '../lib/api'
import { todayPlus, today } from '../lib/clock'
import { dateLabel, daysText, parseIsoDate, timeHM, weekdayIndex } from '../lib/format'
import { h, replace } from '../lib/dom'
import { withIdempotency } from '../lib/idem'
import type { Cleanup } from '../lib/nav'
import { getUser } from '../lib/session'
import {
  MEAL_NAME,
  MEAL_ORDER,
  SERVICE_NAME,
  WARNING_TEXT,
  WEEKDAY_NAME,
  errorText,
  failedDateLines,
  infoBadge,
  statusText,
} from '../lib/text'
import type { Institution, MealSlot, Policy, ServiceType, SupportRequestResult } from '../lib/types'
import { lockWhile, openSheet } from '../lib/ui'

type StepId = 'service' | 'institution' | 'mode' | 'dates' | 'meal' | 'confirm'

export const ONCE_RANGE_DAYS = 7
export const MULTI_RANGE_DAYS = 14

export interface ApplyState {
  service: ServiceType | null
  institution: Institution | null
  mode: 'once' | 'multi' | null
  start: string | null
  end: string | null
  repeatDays: number[]
  meal: MealSlot | null
}

export function stepsFor(state: ApplyState): StepId[] {
  const steps: StepId[] = ['service']
  if (state.service && state.service !== 'MEAL_CARD') steps.push('institution')
  steps.push('mode', 'dates')
  if (state.service === 'MEAL_CARD') steps.push('meal')
  steps.push('confirm')
  return steps
}

/** 고를 수 있는 날: 하루는 오늘~오늘+6, 여러 날은 오늘~오늘+13 */
export function isPickable(iso: string, mode: 'once' | 'multi'): boolean {
  const limit = mode === 'once' ? ONCE_RANGE_DAYS - 1 : MULTI_RANGE_DAYS - 1
  return iso >= today() && iso <= todayPlus(limit)
}

function calendar(
  mode: 'once' | 'multi',
  isSelected: (iso: string) => boolean,
  onPick: (iso: string) => void,
): HTMLElement {
  const weeks = Math.ceil((weekdayIndex(today()) + MULTI_RANGE_DAYS) / 7)
  const grid = h('div', { class: 'daygrid', role: 'group', 'aria-label': '날짜 고르기' })
  for (const name of WEEKDAY_NAME) grid.appendChild(h('span', { class: 'daygrid__head' }, name))
  for (let index = 0; index < weeks * 7; index += 1) {
    const iso = todayPlus(index - weekdayIndex(today()))
    const pickable = isPickable(iso, mode)
    const { m, d } = parseIsoDate(iso)
    const cell = h(
      'button',
      {
        class: `day${pickable ? '' : ' day--off'}${isSelected(iso) ? ' day--selected' : ''}${iso === today() ? ' day--today' : ''}`,
        type: 'button',
        disabled: !pickable,
        'data-date': iso,
        'aria-label': dateLabel(iso),
        'aria-pressed': String(isSelected(iso)),
      },
      h('span', null, String(d)),
      d === 1 || index === 0 ? h('span', { class: 'small' }, `${m}월`) : null,
    )
    cell.addEventListener('click', () => onPick(iso))
    grid.appendChild(cell)
  }
  return grid
}

function institutionLine(institution: Institution): string {
  const days = daysText(institution.operating_days)
  const time =
    institution.meal_start && institution.meal_end
      ? `${MEAL_NAME[institution.meal_slot]} ${timeHM(institution.meal_start)}~${timeHM(institution.meal_end)}`
      : MEAL_NAME[institution.meal_slot]
  return [days ? `운영 ${days}` : '', time].filter(Boolean).join(', ')
}

export function mountApply(content: HTMLElement, policies: Policy[]): Cleanup {
  const user = getUser('app')
  const state: ApplyState = {
    service: null,
    institution: null,
    mode: null,
    start: null,
    end: null,
    repeatDays: [1, 2, 3, 4, 5, 6, 7],
    meal: null,
  }
  let step: StepId = 'service'
  let institutions: Institution[] = []
  let closed = false

  const services = Array.from(new Set(policies.map((policy) => policy.service_type)))

  function canNext(): boolean {
    switch (step) {
      case 'service':
        return state.service !== null
      case 'institution':
        return state.institution !== null
      case 'mode':
        return state.mode !== null
      case 'dates':
        if (state.mode === 'once') return state.start !== null
        return state.start !== null && state.end !== null && state.repeatDays.length > 0
      case 'meal':
        return state.meal !== null
      default:
        return true
    }
  }

  function goStep(delta: number): void {
    const steps = stepsFor(state)
    const next = steps[steps.indexOf(step) + delta]
    if (next) {
      step = next
      if (step === 'institution' && state.service) {
        institutions = []
        void loadInstitutions(state.service)
      }
      render()
    }
  }

  function chooseButton(label: string, sub: string | null, selected: boolean, onClick: () => void): HTMLElement {
    const button = h(
      'button',
      { class: `choice${selected ? ' choice--selected' : ''}`, type: 'button', 'aria-pressed': String(selected) },
      h('span', null, h('span', null, label), sub ? h('span', { class: 'small soft' }, sub) : null),
    )
    button.addEventListener('click', onClick)
    return button
  }

  function questionBody(): { title: string; body: HTMLElement } {
    switch (step) {
      case 'service': {
        if (services.length === 0) {
          return {
            title: '어떤 식사를 받고 싶으세요?',
            body: h('p', { class: 'soft' }, '지금 신청할 수 있는 식사 지원이 없어요. 담당 복지사에게 문의해 주세요'),
          }
        }
        return {
          title: '어떤 식사를 받고 싶으세요?',
          body: h(
            'div',
            { class: 'stack' },
            services.map((service) =>
              chooseButton(SERVICE_NAME[service], null, state.service === service, () => {
                if (state.service !== service) {
                  state.service = service
                  state.institution = null
                  state.meal = null
                }
                render()
              }),
            ),
          ),
        }
      }
      case 'institution':
        return {
          title: '어디에서 받으세요?',
          body: h(
            'div',
            { class: 'stack' },
            institutions.length === 0 ? h('p', { class: 'soft' }, '불러오는 중이에요') : null,
            institutions.map((institution) => {
              const info = [
                infoBadge(institution.info.operating_days),
                infoBadge(institution.info.meal_window),
                infoBadge(institution.info.capacity),
              ].filter((text): text is string => Boolean(text))
              return chooseButton(
                institution.name,
                [
                  institution.target_text ? `대상: ${institution.target_text}` : '',
                  institutionLine(institution),
                  institution.capacity_per_slot === null ? '정원 정보 없음' : '',
                  info.length ? `(${Array.from(new Set(info)).join(', ')})` : '',
                ]
                  .filter(Boolean)
                  .join(' '),
                state.institution?.institution_id === institution.institution_id,
                () => {
                  state.institution = institution
                  render()
                },
              )
            }),
          ),
        }
      case 'mode':
        return {
          title: '하루만 받으세요, 여러 날 받으세요?',
          body: h('div', { class: 'stack' }, [
            chooseButton('하루', '오늘부터 7일 안에서 하루', state.mode === 'once', () => {
              state.mode = 'once'
              state.start = null
              state.end = null
              render()
            }),
            chooseButton('여러 날', '오늘부터 14일 안에서 요일을 골라요', state.mode === 'multi', () => {
              state.mode = 'multi'
              state.start = null
              state.end = null
              render()
            }),
          ]),
        }
      case 'dates': {
        const mode = state.mode ?? 'once'
        const inRange = (iso: string): boolean =>
          mode === 'once'
            ? iso === state.start
            : state.start !== null && iso >= state.start && iso <= (state.end ?? state.start)
        const grid = calendar(mode, inRange, (iso) => {
          if (mode === 'once') {
            state.start = iso
            state.end = iso
          } else if (state.start === null || state.end !== null) {
            state.start = iso
            state.end = null
          } else if (iso >= state.start) {
            state.end = iso
          } else {
            state.start = iso
          }
          render()
        })
        const parts: Array<HTMLElement | string | null> = [grid]
        if (mode === 'multi') {
          const picks = WEEKDAY_NAME.map((name, index) => {
            const number = index + 1
            const on = state.repeatDays.includes(number)
            const button = h(
              'button',
              { class: `day${on ? ' day--selected' : ''}`, type: 'button', 'aria-pressed': String(on), 'data-weekday': String(number) },
              name,
            )
            button.addEventListener('click', () => {
              state.repeatDays = on
                ? state.repeatDays.filter((value) => value !== number)
                : [...state.repeatDays, number].sort((a, b) => a - b)
              render()
            })
            return button
          })
          parts.push(
            h('p', { class: 'soft' }, state.start ? `${dateLabel(state.start)}부터 ${state.end ? `${dateLabel(state.end)}까지` : '끝나는 날을 골라 주세요'}` : '시작하는 날을 골라 주세요'),
            h('h2', null, '받을 요일'),
            h('div', { class: 'weekday-picks' }, picks),
          )
        } else {
          parts.push(h('p', { class: 'soft' }, state.start ? dateLabel(state.start) : '받을 날을 골라 주세요'))
        }
        return {
          title: mode === 'once' ? '언제 받으세요?' : '언제부터 언제까지 받으세요?',
          body: h('div', { class: 'stack' }, parts),
        }
      }
      case 'meal':
        return {
          title: '어느 끼니에 쓰세요?',
          body: h(
            'div',
            { class: 'stack' },
            MEAL_ORDER.map((meal) =>
              chooseButton(MEAL_NAME[meal], null, state.meal === meal, () => {
                state.meal = meal
                render()
              }),
            ),
          ),
        }
      default:
        return { title: '이대로 신청할까요?', body: summary() }
    }
  }

  function mealSlot(): MealSlot {
    return state.service === 'MEAL_CARD' ? (state.meal as MealSlot) : (state.institution as Institution).meal_slot
  }

  function requestBody(): Record<string, unknown> {
    const once = state.mode === 'once'
    return {
      service_type: state.service,
      request_type: once ? 'ONCE' : 'RECURRING',
      institution_id: state.service === 'MEAL_CARD' ? null : state.institution?.institution_id,
      place_id: null,
      start_date: state.start,
      end_date: once ? state.start : state.end,
      repeat_days: once ? [] : state.repeatDays,
      meal_slot: mealSlot(),
    }
  }

  function summary(): HTMLElement {
    const once = state.mode === 'once'
    const lines = [
      ['식사', SERVICE_NAME[state.service as ServiceType]],
      state.service === 'MEAL_CARD' ? null : ['장소', state.institution?.name ?? ''],
      ['끼니', MEAL_NAME[mealSlot()]],
      [
        '날짜',
        once
          ? dateLabel(state.start as string)
          : `${dateLabel(state.start as string)}부터 ${dateLabel(state.end as string)}까지, ${state.repeatDays
              .map((day) => WEEKDAY_NAME[day - 1])
              .join(' ')}`,
      ],
    ].filter((line): line is string[] => line !== null)
    return h(
      'dl',
      { class: 'stack' },
      lines.map(([name, value]) => h('div', null, h('dt', { class: 'small soft' }, name), h('dd', { style: 'margin:0' }, value))),
    )
  }

  async function submit(button: HTMLButtonElement): Promise<void> {
    await lockWhile(button, async () => {
      const scope = `app:${user?.user_id ?? 0}:request`
      try {
        const result = await withIdempotency(scope, (key) =>
          post<SupportRequestResult>('/api/app/support-requests', requestBody(), key),
        )
        renderResult(result)
      } catch (error) {
        if (error instanceof ApiError) showFailure(error)
        else showFailure(new ApiError(0, { code: 'NETWORK' }))
      }
    })
  }

  function showFailure(error: ApiError): void {
    const sheet = openSheet(error.code === 'SCHEDULE_CONFLICT' ? '신청하지 못했어요. 아무것도 저장되지 않았어요' : '신청하지 못했어요')
    if (error.code === 'SCHEDULE_CONFLICT') {
      const lines = failedDateLines(error.detail.failed_dates ?? [], dateLabel)
      sheet.body.append(
        h('p', null, '아래 날짜를 빼고 다시 신청해 주세요'),
        h('ul', { class: 'result-list' }, lines.map((line) => h('li', null, line))),
      )
    } else {
      const special = { INELIGIBLE: '이 지원의 대상이 아니에요. 담당 복지사에게 문의해 주세요' }
      sheet.body.append(h('p', null, errorText(error.code, special)))
    }
    sheet.body.append(
      h('button', { class: 'btn btn--primary btn--block', type: 'button', onclick: () => sheet.close() }, '확인'),
    )
  }

  function renderResult(result: SupportRequestResult): void {
    if (closed) return
    const heading: Record<string, string> = {
      LUNCHBOX: '신청했어요. 담당자 승인을 기다려요',
      FREE_MEAL: '예약이 확정됐어요',
      MEAL_CARD: '이용 계획을 저장했어요',
    }
    replace(
      content,
      h(
        'section',
        { class: 'band' },
        h('h1', null, heading[result.service_type] ?? '신청했어요'),
        result.service_type === 'FREE_MEAL' && result.institution?.target_text
          ? h('p', null, `대상: ${result.institution.target_text}`)
          : null,
        h(
          'ul',
          { class: 'result-list' },
          result.schedules.map((item) =>
            h('li', null, `${dateLabel(item.service_date)} ${MEAL_NAME[item.meal_slot]}: ${statusText(item.display_status, item.status)}`),
          ),
        ),
        result.warnings.map((warning) => h('p', { class: 'notice' }, WARNING_TEXT[warning.code] ?? warning.code)),
        h('a', { class: 'btn btn--primary btn--block', href: '#/support/mine' }, '내 신청 보기'),
      ),
    )
  }

  function render(): void {
    if (closed) return
    const steps = stepsFor(state)
    const position = steps.indexOf(step) + 1
    const { title, body } = questionBody()
    const back = h('button', { class: 'btn btn--text', type: 'button', disabled: position === 1 }, '이전')
    back.addEventListener('click', () => goStep(-1))
    const isLast = step === 'confirm'
    const next = h(
      'button',
      { class: 'btn btn--primary', type: 'button', disabled: !canNext() },
      isLast ? '신청하기' : '다음',
    )
    next.addEventListener('click', () => {
      if (isLast) void submit(next)
      else goStep(1)
    })
    const fill = h('div', { class: 'wizard__progress-fill' })
    fill.style.width = `${(position / steps.length) * 100}%`
    replace(
      content,
      h('div', { class: 'wizard__progress', role: 'img', 'aria-label': `${steps.length}단계 중 ${position}단계` }, fill),
      h(
        'section',
        { class: 'band' },
        h('p', { class: 'small soft' }, `${position} / ${steps.length}`),
        h('h1', null, title),
        body,
        h('div', { class: 'wizard__nav' }, back, next),
      ),
    )
  }

  async function loadInstitutions(service: ServiceType): Promise<void> {
    try {
      institutions = await get<Institution[]>('/api/app/institutions', { service_type: service })
    } catch {
      institutions = []
    }
    if (!closed && step === 'institution') render()
  }

  render()
  return () => {
    closed = true
  }
}
