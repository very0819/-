// 출석 번호 화면 (로그인 없음, 개인정보 없음). 05_FRONTEND.md §5.6, 06_DESIGN.md §7.
// 30초마다 다시 읽되, 화면 요소는 그대로 두고 글자만 바꿔 깜빡이거나 움직이지 않게 한다.
import { ApiError, get } from '../lib/api'
import { dateLabel, timeHM } from '../lib/format'
import { h, replace } from '../lib/dom'
import type { Cleanup } from '../lib/nav'
import { MEAL_NAME, errorText } from '../lib/text'
import type { DisplayPage } from '../lib/types'

const REFRESH_MS = 30000
const INVALID_LINK_TEXT = '링크가 만료됐거나 잘못됐어요. 담당자에게 새 링크를 받아 주세요'

function setText(node: HTMLElement, text: string): void {
  if (node.textContent !== text) node.textContent = text
}

export function mountDisplay(root: HTMLElement, token: string): Cleanup {
  const name = h('h1', { class: 'inst-display__name' })
  const date = h('p', { class: 'inst-display__date' })
  const code = h('p', { class: 'inst-display__code', 'aria-live': 'polite' })
  const meta = h('p', { class: 'inst-display__meta' })
  const guide = h('p', { class: 'inst-display__meta' }, '휴대폰 든든한끼에서 이 번호를 넣어 주세요')
  const notice = h('p', { class: 'inst-display__notice hidden' }, '예약·출석은 시연용 가상 데이터')
  const error = h('p', { class: 'inst-display__error hidden', role: 'alert' })

  replace(
    root,
    h(
      'div',
      { class: 'theme-inst inst-display' },
      h('header', { class: 'inst-display__head' }, name, date),
      h('main', { class: 'inst-display__main' }, code, error),
      h('footer', { class: 'inst-display__foot' }, meta, guide, notice),
    ),
  )

  let closed = false

  function paint(page: DisplayPage): void {
    error.classList.add('hidden')
    setText(name, page.institution_name)
    setText(date, dateLabel(page.business_date))
    if (page.is_operating_day && page.code) {
      code.classList.remove('inst-display__code--closed')
      setText(code, page.code)
      guide.classList.remove('hidden')
    } else {
      code.classList.add('inst-display__code--closed')
      setText(code, page.message || '오늘은 운영하지 않는 날이에요')
      guide.classList.add('hidden')
    }
    setText(meta, `오늘 ${MEAL_NAME[page.meal_slot]} ${timeHM(page.meal_start)} ~ ${timeHM(page.meal_end)}`)
    notice.classList.toggle('hidden', !page.demo_notice)
  }

  function showError(failure: unknown): void {
    const invalid = failure instanceof ApiError && (failure.code === 'INVALID_LINK' || failure.status === 401)
    setText(error, invalid ? INVALID_LINK_TEXT : errorText(failure instanceof ApiError ? failure.code : undefined))
    error.classList.remove('hidden')
    if (invalid) {
      setText(code, '')
      guide.classList.add('hidden')
    }
  }

  async function load(): Promise<void> {
    try {
      const page = await get<DisplayPage>(`/api/inst/display/${encodeURIComponent(token)}`)
      if (!closed) paint(page)
    } catch (failure) {
      if (!closed) showError(failure)
    }
  }

  void load()
  const timer = window.setInterval(() => void load(), REFRESH_MS)
  return () => {
    closed = true
    window.clearInterval(timer)
  }
}
