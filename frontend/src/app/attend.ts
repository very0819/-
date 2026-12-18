// 무료급식소 출석하기 (05_FRONTEND.md §4.3). 번호 4자리 → POST /api/app/attendance.
import { ApiError, get, post } from '../lib/api'
import { h, replace, toast } from '../lib/dom'
import { go } from '../lib/nav'
import type { Cleanup } from '../lib/nav'
import { getUser } from '../lib/session'
import { MEAL_NAME, errorText, rejectedAttendanceText } from '../lib/text'
import type { AttendanceResult, ExistingCover, Home, Institution } from '../lib/types'
import { lockWhile } from '../lib/ui'
import { buildAppShell } from './shell'
import { sendSos } from './sos'

const ATTEND_ERRORS: Record<string, string> = {
  INVALID_CODE: '번호가 맞지 않아요. 급식소 화면의 번호를 다시 확인해 주세요',
  ATTENDANCE_WINDOW_CLOSED: '지금은 배식 시간이 아니에요',
  NOT_OPERATING_DAY: '오늘은 운영하지 않는 날이에요',
  TOO_MANY_ATTEMPTS: '오늘은 번호를 더 입력할 수 없어요. 급식소 직원에게 말씀해 주세요',
  INVALID_CODE_FORMAT: '숫자 4자리를 입력해 주세요',
}

export function mountAttend(root: HTMLElement): Cleanup {
  const user = getUser('app')
  const householdId = user?.household_id ?? 0
  const shell = buildAppShell(root, 'home')
  let institutions: Institution[] = []
  let selected: number | null = null
  let closed = false

  function renderResultDone(result: AttendanceResult): void {
    replace(
      shell.content,
      h(
        'section',
        { class: 'band' },
        h('h1', null, '출석 완료'),
        h('p', null, `${result.institution_name}, ${MEAL_NAME[result.meal_slot]}`),
        result.is_walkin && !result.already ? h('p', { class: 'soft' }, '예약 없이 출석했어요') : null,
        h('a', { class: 'btn btn--primary btn--block', href: '#/' }, '홈으로 가기'),
      ),
    )
  }

  function renderRejected(existing: ExistingCover): void {
    const text = rejectedAttendanceText(existing)
    const button = h('button', { class: 'btn btn--danger btn--block', type: 'button' }, text.button)
    const done = h('p', { class: 'hidden strong', role: 'status' }, '담당 복지사님께 알렸어요')
    button.addEventListener('click', () =>
      void lockWhile(button, async () => {
        try {
          await sendSos(user!.user_id, householdId)
          done.classList.remove('hidden')
        } catch (error) {
          toast(errorText(error instanceof ApiError ? error.code : undefined))
        }
      }),
    )
    replace(
      shell.content,
      h(
        'section',
        { class: 'band' },
        h('h1', null, '출석하지 못했어요'),
        text.lines.map((line) => h('p', null, line)),
        button,
        done,
        h('a', { class: 'btn btn--outline btn--block', href: '#/' }, '홈으로 가기'),
      ),
    )
  }

  function renderForm(message: string | null): void {
    const code = h('input', {
      class: 'input attend-code',
      id: 'attend-code',
      inputmode: 'numeric',
      maxlength: '4',
      autocomplete: 'off',
      'aria-label': '출석 번호 4자리',
    })
    const error = h('p', { class: `notice notice--danger${message ? '' : ' hidden'}`, role: 'alert' }, message ?? '')
    const submit = h('button', { class: 'btn btn--primary btn--block', type: 'submit' }, '출석하기')
    const list = institutions.map((institution) => {
      const choice = h(
        'button',
        {
          class: `choice${institution.institution_id === selected ? ' choice--selected' : ''}`,
          type: 'button',
          'aria-pressed': String(institution.institution_id === selected),
          'data-institution-id': String(institution.institution_id),
        },
        h('span', null, institution.name),
      )
      choice.addEventListener('click', () => {
        selected = institution.institution_id
        shell.content
          .querySelectorAll('.choice')
          .forEach((node) => node.classList.toggle('choice--selected', node === choice))
      })
      return choice
    })
    const form = h(
      'form',
      {
        class: 'stack',
        onsubmit: (event: Event) => {
          event.preventDefault()
          error.classList.add('hidden')
          const value = code.value.trim()
          if (!/^\d{4}$/.test(value) || selected === null) {
            error.textContent = ATTEND_ERRORS.INVALID_CODE_FORMAT
            error.classList.remove('hidden')
            return
          }
          void lockWhile(submit, async () => {
            try {
              const result = await post<AttendanceResult>('/api/app/attendance', {
                institution_id: selected,
                code: value,
              })
              renderResultDone(result)
            } catch (caught) {
              if (caught instanceof ApiError) {
                if (caught.code === 'SLOT_ALREADY_COVERED' && caught.detail.existing) {
                  renderRejected(caught.detail.existing)
                  return
                }
                error.textContent = errorText(caught.code, ATTEND_ERRORS)
              } else {
                error.textContent = errorText(undefined)
              }
              error.classList.remove('hidden')
            }
          })
        },
      },
      h('h2', null, '급식소를 골라 주세요'),
      h('div', { class: 'stack' }, list),
      h('label', { class: 'field' }, h('span', { class: 'field__label' }, '급식소 화면의 번호 4자리'), code),
      error,
      submit,
    )
    replace(
      shell.content,
      h('section', { class: 'band' }, h('h1', null, '무료급식소 출석하기'), form),
      h('section', { class: 'band' }, h('a', { class: 'btn btn--text', href: '#/' }, '홈으로 돌아가기')),
    )
  }

  async function load(): Promise<void> {
    try {
      const [list, home] = await Promise.all([
        get<Institution[]>('/api/app/institutions', { service_type: 'FREE_MEAL' }),
        get<Home>(`/api/app/home/${householdId}`).catch(() => null),
      ])
      if (closed) return
      const todayNames = new Set(
        (home?.today.slots ?? [])
          .filter((slot) => slot.service_type === 'FREE_MEAL' && slot.institution_name)
          .map((slot) => slot.institution_name as string),
      )
      institutions = [...list].sort((a, b) => Number(todayNames.has(b.name)) - Number(todayNames.has(a.name)))
      selected = institutions[0]?.institution_id ?? null
      renderForm(null)
    } catch (error) {
      if (closed) return
      replace(
        shell.content,
        h(
          'section',
          { class: 'band' },
          h('p', null, errorText(error instanceof ApiError ? error.code : undefined)),
          h('button', { class: 'btn btn--primary btn--block', type: 'button', onclick: () => go('#/attend') }, '다시 불러오기'),
        ),
      )
    }
  }

  void load()
  return () => {
    closed = true
    shell.dispose()
  }
}
