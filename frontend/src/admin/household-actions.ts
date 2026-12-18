// 가구 한 곳의 조치 패널들 (05_FRONTEND.md §5.3, §5.3.1). 모달 대신 오른쪽 480px 패널로 연다.
import { ApiError, get, post } from '../lib/api'
import { addDays, dateLabel } from '../lib/format'
import { withIdempotency } from '../lib/idem'
import { h, replace, toast } from '../lib/dom'
import {
  CANCEL_REASONS,
  MEAL_NAME,
  MEAL_ORDER,
  SERVICE_NAME,
  URGENT_REASONS,
  WARNING_TEXT,
  WEEKDAY_NAME,
  failedDateLines,
  statusText,
} from '../lib/text'
import { today } from '../lib/clock'
import type {
  HistoryItem,
  Institution,
  MealSlot,
  Policy,
  Profile,
  ServiceType,
  SupportRequestResult,
  UrgentResult,
} from '../lib/types'
import { confirmSheet, lockWhile, openPanel } from '../lib/ui'
import { messageOf } from './common'

function labelled(label: string, control: HTMLElement): HTMLElement {
  return h('label', { class: 'field' }, h('span', { class: 'field__label' }, label), control)
}

function errorBox(): { node: HTMLElement; show(text: string | null): void } {
  const node = h('div', { class: 'notice notice--danger hidden', role: 'alert' })
  return {
    node,
    show(text) {
      node.classList.toggle('hidden', text === null)
      node.textContent = text ?? ''
    },
  }
}

/* ---------- 긴급 도시락 보내기 (§5.3.1) ---------- */

const URGENT_REASON_TEXT: Record<string, string> = {
  NOT_WORKING_DAY: '오늘은 근무일이 아니라 긴급 도시락을 보낼 수 없어요',
  AFTER_CUTOFF: '오늘 긴급 접수 시간이 지났어요',
  ELIGIBILITY_EXCEPTION_REQUIRED: '요건 예외 체크와 사유가 필요해요',
}

export function urgentErrorText(error: unknown): string {
  if (error instanceof ApiError) {
    const reason = error.detail.reason ?? (error.code === 'ELIGIBILITY_EXCEPTION_REQUIRED' ? error.code : undefined)
    if (reason && URGENT_REASON_TEXT[reason]) return URGENT_REASON_TEXT[reason]
    if (reason === 'SLOT_ALREADY_COVERED' || error.code === 'SLOT_ALREADY_COVERED') {
      const existing = error.detail.existing
      if (existing) {
        return `오늘 ${MEAL_NAME[existing.meal_slot]}에 이미 ${SERVICE_NAME[existing.service_type]} 지원이 있어요`
      }
      return '오늘 이 끼니에 이미 다른 지원이 있어요'
    }
  }
  return messageOf(error)
}

export interface UrgentContext {
  householdId: number
  userId: number
  /** 창을 여는 순간 고정한 active_sos_log_id (SOS가 없으면 null) */
  reviewedSosLogId: number | null
  policies: Policy[]
  onDone(): void
}

export function openUrgentPanel(ctx: UrgentContext): void {
  const reviewed = ctx.reviewedSosLogId
  const panel = openPanel('긴급 도시락 보내기')
  const error = errorBox()
  const institution = h('select', { class: 'select', id: 'urgent-institution' }, h('option', { value: '' }, '불러오는 중'))
  const reason = h(
    'select',
    { class: 'select', id: 'urgent-reason' },
    URGENT_REASONS.map((item) => h('option', { value: item.code }, item.label)),
  )
  const lunch = ctx.policies.find((policy) => policy.service_type === 'LUNCHBOX')
  const needException = !lunch || lunch.eligibility !== 'ELIGIBLE'
  const exception = h('input', { type: 'checkbox', id: 'urgent-exception' })
  const send = h('button', { class: 'btn btn--danger btn--block', type: 'button', disabled: true }, '긴급 도시락 보내기')

  function ready(): void {
    send.disabled = !institution.value || (needException && !exception.checked)
  }
  institution.addEventListener('change', ready)
  exception.addEventListener('change', ready)

  void get<Institution[]>('/api/admin/institutions', { service_type: 'LUNCHBOX' })
    .then((list) => {
      replace(
        institution,
        h('option', { value: '' }, '도시락 기관을 고르세요'),
        list.map((item) => h('option', { value: String(item.institution_id) }, item.name)),
      )
      ready()
    })
    .catch((failure) => error.show(messageOf(failure)))

  send.addEventListener('click', () => {
    void lockWhile(send, async () => {
      error.show(null)
      try {
        const result = await withIdempotency(`admin:${ctx.userId}:urgent:${ctx.householdId}`, (key) =>
          post<UrgentResult>(
            '/api/admin/supports/urgent',
            {
              household_id: ctx.householdId,
              institution_id: Number(institution.value),
              reviewed_sos_log_id: reviewed,
              eligibility_exception: needException ? exception.checked : false,
              reason_code: reason.value,
            },
            key,
          ),
        )
        const lines: string[] = ['긴급 도시락을 보냈어요']
        if (result.sos_released) lines.push('도움 요청이 해결 처리됐어요')
        else if (reviewed !== null) lines.push('새 도움 요청이 있어 SOS는 유지돼요')
        if (result.deadline_info === 'UNKNOWN') lines.push('긴급 마감 정보 없음, 기관 확인 필요')
        replace(
          panel.body,
          lines.map((line) => h('p', null, line)),
          h('button', { class: 'btn btn--primary btn--block', type: 'button', onclick: () => panel.close() }, '닫기'),
        )
        ctx.onDone()
      } catch (failure) {
        error.show(urgentErrorText(failure))
      }
    })
  })

  panel.body.append(
    h(
      'div',
      { class: 'panel-form' },
      error.node,
      labelled('도시락 기관', institution),
      labelled('사유', reason),
      needException
        ? h('label', { class: 'check' }, exception, '지원 요건 예외로 보냄 (요건을 채우지 못해도 보내요)')
        : null,
      send,
    ),
  )
}

/* ---------- 식사 지원 신청 (N2) ---------- */

export interface RequestContext {
  householdId: number
  userId: number
  policies: Policy[]
  onDone(): void
}

export function openRequestPanel(ctx: RequestContext): void {
  const panel = openPanel('식사 지원 신청')
  const error = errorBox()
  const offered = ctx.policies.filter((policy) => policy.eligibility !== 'INELIGIBLE').map((policy) => policy.service_type)
  const services: ServiceType[] = Array.from(new Set(offered.length > 0 ? offered : (['LUNCHBOX', 'FREE_MEAL', 'MEAL_CARD'] as ServiceType[])))
  const service = h(
    'select',
    { class: 'select', id: 'req-service' },
    services.map((item) => h('option', { value: item }, SERVICE_NAME[item])),
  )
  const institution = h('select', { class: 'select', id: 'req-institution' })
  const mode = h(
    'select',
    { class: 'select', id: 'req-mode' },
    h('option', { value: 'ONCE' }, '하루'),
    h('option', { value: 'RECURRING' }, '여러 날'),
  )
  const base = today()
  const dayOptions = (count: number) =>
    Array.from({ length: count }, (_, index) => {
      const iso = addDays(base, index)
      return h('option', { value: iso }, dateLabel(iso))
    })
  const once = h('select', { class: 'select', id: 'req-date' }, dayOptions(7))
  const start = h('select', { class: 'select', id: 'req-start' }, dayOptions(14))
  const end = h('select', { class: 'select', id: 'req-end' }, dayOptions(14))
  end.value = addDays(base, 6)
  const meal = h(
    'select',
    { class: 'select', id: 'req-meal' },
    MEAL_ORDER.map((slot) => h('option', { value: slot }, MEAL_NAME[slot])),
  )
  meal.value = 'LUNCH'
  const dayChecks = WEEKDAY_NAME.map((name, index) => {
    const box = h('input', { type: 'checkbox', value: String(index + 1), checked: true })
    return { box, node: h('label', { class: 'check' }, box, name) }
  })
  const institutionField = labelled('기관', institution)
  const mealField = labelled('끼니', meal)
  const onceField = labelled('날짜', once)
  const multiBox = h(
    'div',
    { class: 'panel-form' },
    labelled('시작일', start),
    labelled('종료일', end),
    h('div', { class: 'field' }, h('span', { class: 'field__label' }, '요일'), h('div', { class: 'summary-row' }, dayChecks.map((item) => item.node))),
  )
  const send = h('button', { class: 'btn btn--primary btn--block', type: 'button' }, '신청하기')
  let institutions: Institution[] = []

  function sync(): void {
    const kind = service.value as ServiceType
    institutionField.classList.toggle('hidden', kind === 'MEAL_CARD')
    mealField.classList.toggle('hidden', kind !== 'MEAL_CARD')
    const recurring = mode.value === 'RECURRING'
    onceField.classList.toggle('hidden', recurring)
    multiBox.classList.toggle('hidden', !recurring)
  }

  async function loadInstitutions(): Promise<void> {
    const kind = service.value as ServiceType
    if (kind === 'MEAL_CARD') {
      institutions = []
      replace(institution)
      return
    }
    try {
      institutions = await get<Institution[]>('/api/admin/institutions', { service_type: kind })
      replace(
        institution,
        h('option', { value: '' }, '기관을 고르세요'),
        institutions.map((item) => h('option', { value: String(item.institution_id) }, item.name)),
      )
    } catch (failure) {
      error.show(messageOf(failure))
    }
  }

  service.addEventListener('change', () => {
    sync()
    void loadInstitutions()
  })
  mode.addEventListener('change', sync)

  function body(): Record<string, unknown> | null {
    const kind = service.value as ServiceType
    const recurring = mode.value === 'RECURRING'
    let mealSlot: MealSlot = meal.value as MealSlot
    let institutionId: number | null = null
    if (kind !== 'MEAL_CARD') {
      const chosen = institutions.find((item) => String(item.institution_id) === institution.value)
      if (!chosen) return null
      institutionId = chosen.institution_id
      mealSlot = chosen.meal_slot
    }
    const days = dayChecks.filter((item) => item.box.checked).map((item) => Number(item.box.value))
    if (recurring && days.length === 0) return null
    return {
      household_id: ctx.householdId,
      service_type: kind,
      request_type: recurring ? 'RECURRING' : 'ONCE',
      institution_id: institutionId,
      place_id: null,
      start_date: recurring ? start.value : once.value,
      end_date: recurring ? end.value : once.value,
      repeat_days: recurring ? days : [],
      meal_slot: mealSlot,
    }
  }

  function showResult(result: SupportRequestResult): void {
    replace(
      panel.body,
      h('p', { class: 'strong' }, result.deduplicated ? '이미 접수된 신청이에요' : '신청을 접수했어요'),
      h(
        'ul',
        { class: 'result-list' },
        result.schedules.map((item) =>
          h('li', null, `${dateLabel(item.service_date)} ${MEAL_NAME[item.meal_slot]}: ${statusText(item.display_status, item.status)}`),
        ),
      ),
      result.warnings.map((warning) => h('p', { class: 'notice' }, WARNING_TEXT[warning.code] ?? warning.code)),
      h('button', { class: 'btn btn--primary btn--block', type: 'button', onclick: () => panel.close() }, '닫기'),
    )
  }

  send.addEventListener('click', () => {
    void lockWhile(send, async () => {
      error.show(null)
      const payload = body()
      if (!payload) {
        error.show('입력값을 확인해 주세요')
        return
      }
      try {
        const result = await withIdempotency(`admin:${ctx.userId}:request:${ctx.householdId}`, (key) =>
          post<SupportRequestResult>('/api/admin/support-requests', payload, key),
        )
        showResult(result)
        ctx.onDone()
      } catch (failure) {
        if (failure instanceof ApiError && failure.code === 'SCHEDULE_CONFLICT' && failure.detail.failed_dates) {
          replace(
            panel.body,
            h('p', { class: 'strong' }, '신청하지 못했어요. 아무것도 저장되지 않았어요'),
            h('ul', { class: 'result-list' }, failedDateLines(failure.detail.failed_dates, dateLabel).map((line) => h('li', null, line))),
            h('button', { class: 'btn btn--primary btn--block', type: 'button', onclick: () => panel.close() }, '닫기'),
          )
          return
        }
        error.show(messageOf(failure, { INELIGIBLE: '지원 대상이 아니에요' }))
      }
    })
  })

  panel.body.append(
    h(
      'div',
      { class: 'panel-form' },
      error.node,
      labelled('어떤 식사', service),
      institutionField,
      mealField,
      labelled('하루 또는 여러 날', mode),
      onceField,
      multiBox,
      h('p', { class: 'small soft' }, '도시락도 담당자가 신청하면 바로 확정돼요'),
      send,
    ),
  )
  sync()
  void loadInstitutions()
}

/* ---------- 연락처 보기, 비밀번호 재설정, 모든 기기 로그아웃 ---------- */

export function openProfilePanel(householdId: number): void {
  const panel = openPanel('연락처 보기')
  panel.body.append(h('p', { class: 'soft' }, '불러오는 중이에요'))
  void get<Profile>(`/api/admin/households/${householdId}/profile`)
    .then((profile) => {
      replace(
        panel.body,
        h('p', { class: 'small soft' }, '열람 기록이 감사 로그에 남아요'),
        h('dl', { class: 'stack' },
          h('div', null, h('dt', { class: 'small soft' }, '이름'), h('dd', { style: 'margin:0' }, profile.full_name)),
          h('div', null, h('dt', { class: 'small soft' }, '전화번호'), h('dd', { style: 'margin:0' }, profile.phone)),
          h('div', null, h('dt', { class: 'small soft' }, '주소'), h('dd', { style: 'margin:0' }, profile.detail_address)),
          h('div', null, h('dt', { class: 'small soft' }, '건강 메모'), h('dd', { style: 'margin:0' }, profile.medical_note ?? '없음')),
        ),
      )
    })
    .catch((failure) => replace(panel.body, h('p', null, messageOf(failure))))
}

export async function resetPassword(householdId: number): Promise<void> {
  const ok = await confirmSheet(
    '비밀번호 재설정',
    '새 비밀번호를 만들어요. 로그인된 기기는 모두 로그아웃돼요.',
    '재설정하기',
    { panel: true },
  )
  if (!ok) return
  try {
    const result = await post<{ login_id: string; new_password: string }>(
      `/api/admin/households/${householdId}/reset-password`,
    )
    const panel = openPanel('새 비밀번호')
    panel.body.append(
      h('p', { class: 'small soft' }, '아이디'),
      h('p', { class: 'big-secret' }, result.login_id),
      h('p', { class: 'small soft' }, '새 비밀번호 (한 번만 보여요)'),
      h('p', { class: 'big-secret', id: 'reset-password-value' }, result.new_password),
      h('p', { class: 'strong' }, '이 화면을 닫으면 다시 볼 수 없어요. 로그인된 기기는 모두 로그아웃돼요'),
      h('button', { class: 'btn btn--primary btn--block', type: 'button', onclick: () => panel.close() }, '닫기'),
    )
  } catch (failure) {
    toast(messageOf(failure))
  }
}

export async function forceLogout(householdId: number): Promise<void> {
  const ok = await confirmSheet('모든 기기 로그아웃', '이 가구가 로그인한 모든 기기를 로그아웃시켜요.', '로그아웃시키기', {
    panel: true,
  })
  if (!ok) return
  try {
    await post(`/api/admin/households/${householdId}/force-logout`)
    toast('모든 기기를 로그아웃시켰어요')
  } catch (failure) {
    toast(messageOf(failure))
  }
}

/* ---------- 지원 취소 (N8) ---------- */

export function openCancelPanel(item: HistoryItem, onDone: () => void): void {
  const panel = openPanel('지원 취소')
  const error = errorBox()
  const choices = [{ code: '', label: '사유 선택 안 함' }, ...CANCEL_REASONS]
  const radios = choices.map((choice, index) => {
    const input = h('input', { type: 'radio', name: 'cancel-reason', value: choice.code, checked: index === 0 })
    return { input, node: h('label', { class: 'check' }, input, choice.label) }
  })
  const send = h('button', { class: 'btn btn--primary btn--block', type: 'button' }, '취소하기')
  send.addEventListener('click', () => {
    void lockWhile(send, async () => {
      error.show(null)
      const chosen = radios.find((radio) => radio.input.checked)?.input.value ?? ''
      try {
        await post(`/api/admin/schedules/${item.schedule_id}/cancel`, chosen ? { reason_code: chosen } : {})
        panel.close()
        toast('취소했어요')
        onDone()
      } catch (failure) {
        error.show(messageOf(failure))
      }
    })
  })
  panel.body.append(
    h(
      'div',
      { class: 'panel-form' },
      h('p', null, `${dateLabel(item.service_date)} ${MEAL_NAME[item.meal_slot]} ${SERVICE_NAME[item.service_type]}를 취소해요. 담당자는 마감과 관계없이 취소할 수 있어요.`),
      item.is_urgent ? h('p', { class: 'notice' }, '긴급 도시락을 취소하면 식사 확인 필요에 올라가요') : null,
      error.node,
      h('div', { class: 'radio-list' }, radios.map((radio) => radio.node)),
      send,
    ),
  )
}

