// 가구 등록 오른쪽 패널 (05_FRONTEND.md §5.2 "가구 등록", 결정 15). 아이디 칸은 없다(서버가 만든다).
// 성공 응답의 아이디·첫 비밀번호는 화면에만 보여 주고 저장하지 않는다.
import { post } from '../lib/api'
import { h, replace } from '../lib/dom'
import { DONG_LIST, HOUSEHOLD_TYPE } from '../lib/text'
import type { RegisterResult } from '../lib/types'
import { lockWhile, openPanel } from '../lib/ui'
import { messageOf } from './common'

const ERRORS: Record<string, string> = {
  INVALID_DONG: '중구 행정동을 골라 주세요',
  DONG_COORDINATES_MISSING: '이 동의 기준 위치가 없어요. 관리자에게 알려 주세요',
  VALIDATION_ERROR: '입력값을 확인해 주세요',
}

function field(label: string, control: HTMLElement, options: { required?: boolean; hint?: string; wide?: boolean } = {}): HTMLElement {
  return h(
    'label',
    { class: `field${options.wide ? ' field--wide' : ''}` },
    h('span', { class: 'field__label' }, label, options.required ? h('span', { class: 'req' }, '필수') : null),
    control,
    options.hint ? h('span', { class: 'field__hint' }, options.hint) : null,
  )
}

function triState(id: string): HTMLSelectElement {
  return h(
    'select',
    { class: 'select', id },
    h('option', { value: '' }, '모름'),
    h('option', { value: 'true' }, '예'),
    h('option', { value: 'false' }, '아니오'),
  )
}

function oneToFive(id: string): HTMLSelectElement {
  return h(
    'select',
    { class: 'select', id },
    h('option', { value: '' }, '모름'),
    [1, 2, 3, 4, 5].map((n) => h('option', { value: String(n) }, String(n))),
  )
}

function optionalNumber(text: string): number | null {
  const trimmed = text.trim()
  if (trimmed === '') return null
  const value = Number(trimmed)
  return Number.isFinite(value) ? value : null
}

function triValue(select: HTMLSelectElement): boolean | null {
  if (select.value === 'true') return true
  if (select.value === 'false') return false
  return null
}

export function openRegisterPanel(onDone: () => void): void {
  const panel = openPanel('가구 등록', onDone)
  const notice = h('div', { class: 'notice notice--danger hidden', role: 'alert' })

  const fullName = h('input', { class: 'input', id: 'full_name', autocomplete: 'off' })
  const phone = h('input', { class: 'input', id: 'phone', type: 'tel', autocomplete: 'off' })
  const address = h('input', { class: 'input', id: 'detail_address', autocomplete: 'off' })
  const dong = h(
    'select',
    { class: 'select', id: 'dong_name' },
    h('option', { value: '' }, '동을 고르세요'),
    DONG_LIST.map((name) => h('option', { value: name }, name)),
  )
  const type = h(
    'select',
    { class: 'select', id: 'household_type' },
    Object.entries(HOUSEHOLD_TYPE).map(([value, label]) => h('option', { value }, label)),
  )
  const age = h('input', { class: 'input', id: 'age', type: 'number', min: '0', step: '1' })
  const size = h('input', { class: 'input', id: 'household_size', type: 'number', min: '1', step: '1', value: '1' })
  const disability = h(
    'select',
    { class: 'select', id: 'disability_severity' },
    h('option', { value: 'NONE' }, '선택 안 함'),
    h('option', { value: 'MILD' }, '경증'),
    h('option', { value: 'SEVERE' }, '중증'),
  )
  const contact = h('input', { type: 'checkbox', id: 'has_contact_person' })
  const mobility = triState('has_mobility_issue')
  const childRisk = triState('has_child_meal_risk')
  const income = h('input', { class: 'input', id: 'recognized_income', type: 'number', min: '0', step: '1' })
  const band = oneToFive('income_band')
  const health = oneToFive('self_rated_health')
  const balance = h('input', { class: 'input', id: 'voucher_balance', type: 'number', min: '0', step: '1' })
  const limit = h('input', { class: 'input', id: 'monthly_voucher_limit', type: 'number', min: '0', step: '1' })
  const memo = h('textarea', { class: 'input', id: 'medical_note', rows: '3' })
  const submit = h('button', { class: 'btn btn--primary btn--block', type: 'submit' }, '등록하기')

  function showError(text: string): void {
    notice.classList.remove('hidden')
    notice.textContent = text
  }

  function build(): Record<string, unknown> | null {
    if (!fullName.value.trim() || !phone.value.trim() || !address.value.trim() || !dong.value) return null
    const ageValue = optionalNumber(age.value)
    const sizeValue = optionalNumber(size.value)
    if (ageValue === null || ageValue < 0 || sizeValue === null || sizeValue < 1) return null
    const body: Record<string, unknown> = {
      full_name: fullName.value.trim(),
      phone: phone.value.trim(),
      detail_address: address.value.trim(),
      dong_name: dong.value,
      household_type: type.value,
      age: ageValue,
      household_size: sizeValue,
      disability_severity: disability.value || 'NONE',
      has_contact_person: contact.checked,
      has_mobility_issue: triValue(mobility),
      has_child_meal_risk: triValue(childRisk),
      recognized_income: optionalNumber(income.value),
      income_band: optionalNumber(band.value),
      self_rated_health: optionalNumber(health.value),
      voucher_balance: optionalNumber(balance.value),
      medical_note: memo.value.trim() === '' ? null : memo.value.trim(),
    }
    const limitValue = optionalNumber(limit.value)
    if (limitValue !== null) body.monthly_voucher_limit = limitValue
    return body
  }

  function showResult(result: RegisterResult): void {
    replace(
      panel.body,
      h('p', null, `${result.masked_name} 님(${result.dong_name})을 등록했어요`),
      h('div', null, h('p', { class: 'small soft' }, '아이디'), h('p', { class: 'big-secret', id: 'new-login-id' }, result.login_id)),
      h('div', null, h('p', { class: 'small soft' }, '첫 비밀번호'), h('p', { class: 'big-secret', id: 'new-password' }, result.initial_password)),
      h('p', { class: 'strong' }, '이 화면을 닫으면 다시 볼 수 없어요. 대상자에게 직접 전달하세요'),
      h(
        'button',
        {
          class: 'btn btn--outline btn--block',
          type: 'button',
          onclick: () => {
            const text = `아이디 ${result.login_id}\n비밀번호 ${result.initial_password}`
            void navigator.clipboard?.writeText(text).catch(() => undefined)
          },
        },
        '복사하기',
      ),
      h('button', { class: 'btn btn--primary btn--block', type: 'button', onclick: () => panel.close() }, '닫기'),
    )
  }

  const form = h(
    'form',
    {
      class: 'panel-form',
      novalidate: true,
      onsubmit: (event: Event) => {
        event.preventDefault()
        const body = build()
        if (!body) {
          showError('입력값을 확인해 주세요')
          return
        }
        void lockWhile(submit, async () => {
          try {
            const result = await post<RegisterResult>('/api/admin/households', body)
            showResult(result)
          } catch (error) {
            showError(messageOf(error, ERRORS))
          }
        })
      },
    },
    notice,
    h(
      'div',
      { class: 'form-two' },
      field('이름', fullName, { required: true }),
      field('전화번호', phone, { required: true }),
      field('주소', address, { required: true, wide: true }),
      field('행정동', dong, { required: true }),
      field('가구 유형', type, { required: true }),
      field('나이', age, { required: true }),
      field('가구원 수', size, { required: true }),
      field('장애 정도', disability),
      field('거동 불편', mobility),
      field('아동 결식 우려', childRisk),
      field('월 소득인정액', income, { hint: '모르면 비워 두세요' }),
      field('소득 구간', band, { hint: '세전 월평균 가구소득 구간' }),
      field('본인이 느끼는 건강', health),
      field('급식카드 잔액', balance, { hint: '모르면 비워 두세요. 0은 0원 확인됨' }),
      field('월 한도', limit, { hint: '비우면 서버 기본값' }),
      h('label', { class: 'check' }, contact, '비상 연락인이 있어요'),
      field('건강 메모', memo, { wide: true, hint: '서버에 암호화해 저장해요' }),
    ),
    submit,
  )
  panel.body.append(form)
}
