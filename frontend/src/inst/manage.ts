// 정원 입력 화면 (기관 직원 휴대폰, 로그인 없음). 05_FRONTEND.md §5.6, 06_DESIGN.md §7.
import { ApiError, get, put } from '../lib/api'
import { h, replace, toast } from '../lib/dom'
import type { Cleanup } from '../lib/nav'
import { MEAL_NAME, errorText, infoBadge } from '../lib/text'
import type { ManagePage } from '../lib/types'

const INVALID_LINK_TEXT = '링크가 만료됐거나 잘못됐어요. 담당자에게 새 링크를 받아 주세요'

export function mountManage(root: HTMLElement, token: string): Cleanup {
  const path = `/api/inst/manage/${encodeURIComponent(token)}`
  const body = h('div', { class: 'band' })
  replace(
    root,
    h(
      'div',
      { class: 'app-root theme-inst' },
      h('div', { class: 'app-frame' }, h('div', { class: 'app-top' }, h('span', { class: 'app-brand' }, '든든한끼')), body),
    ),
  )
  let closed = false

  function showError(failure: unknown): string {
    if (failure instanceof ApiError && (failure.code === 'INVALID_LINK' || failure.status === 401)) {
      return INVALID_LINK_TEXT
    }
    return errorText(failure instanceof ApiError ? failure.code : undefined)
  }

  function paint(page: ManagePage): void {
    const capacity = page.capacity_per_slot
    const badge = infoBadge(page.capacity_info_status)
    const input = h('input', {
      class: 'input',
      id: 'capacity',
      type: 'text',
      inputmode: 'numeric',
      autocomplete: 'off',
      value: capacity === null ? '' : String(capacity),
    })
    const message = h('p', { class: 'notice notice--danger hidden', role: 'alert' })
    const save = h('button', { class: 'btn btn--primary btn--block', type: 'button' }, '저장')
    const clear = h('button', { class: 'btn btn--outline btn--block', type: 'button' }, '정원 제한 없애기')

    async function send(value: number | null, button: HTMLButtonElement): Promise<void> {
      if (button.disabled) return
      button.disabled = true
      message.classList.add('hidden')
      try {
        await put<ManagePage>(`${path}/capacity`, { capacity_per_slot: value })
        toast('저장했어요')
        await load()
      } catch (failure) {
        message.textContent = showError(failure)
        message.classList.remove('hidden')
      } finally {
        button.disabled = false
      }
    }

    save.addEventListener('click', () => {
      const text = input.value.trim()
      if (!/^\d+$/.test(text)) {
        message.textContent = '0 이상의 숫자를 입력해 주세요'
        message.classList.remove('hidden')
        return
      }
      void send(Number(text), save)
    })
    clear.addEventListener('click', () => void send(null, clear))

    replace(
      body,
      h('h1', null, page.institution_name),
      h('p', { class: 'soft' }, `${MEAL_NAME[page.meal_slot]} 정원`),
      h(
        'p',
        { class: 'num inst-manage__current' },
        capacity === null ? '제한 없음' : `${capacity}명`,
        badge ? h('span', { class: 'badge inst-manage__badge' }, badge) : null,
      ),
      h(
        'form',
        {
          class: 'stack',
          onsubmit: (event: Event) => {
            event.preventDefault()
            save.click()
          },
        },
        h('label', { class: 'field' }, h('span', { class: 'field__label' }, '한 끼 정원(명)'), input),
        message,
        save,
        clear,
      ),
    )
  }

  async function load(): Promise<void> {
    try {
      const page = await get<ManagePage>(path)
      if (!closed) paint(page)
    } catch (failure) {
      if (closed) return
      replace(body, h('p', { class: 'notice notice--danger', role: 'alert' }, showError(failure)))
    }
  }

  void load()
  return () => {
    closed = true
  }
}
