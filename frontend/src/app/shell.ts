// 수혜자 웹의 뼈대: 위쪽 줄(로고·글씨 크게), 시연 시각 띠, 아래 탭 4개. 06_DESIGN.md §5.1
import { getClock, subscribeClock } from '../lib/clock'
import { dateTimeLabel } from '../lib/format'
import { h, replace } from '../lib/dom'
import { toggleLargeText } from '../lib/prefs'
import { icon } from '../lib/ui'
import type { ICONS } from '../lib/ui'

export type Tab = 'home' | 'places' | 'support' | 'settings'

const TABS: Array<{ id: Tab; label: string; href: string; icon: keyof typeof ICONS }> = [
  { id: 'home', label: '홈', href: '#/', icon: 'bowl' },
  { id: 'places', label: '식사처', href: '#/places', icon: 'pin' },
  { id: 'support', label: '지원', href: '#/support', icon: 'document' },
  { id: 'settings', label: '내 설정', href: '#/settings', icon: 'gear' },
]

export interface AppShell {
  content: HTMLElement
  dispose(): void
}

export function buildAppShell(root: HTMLElement, active: Tab | null): AppShell {
  const band = h('div', { class: 'demo-band hidden', 'data-demo-band': '' })
  const content = h('main', { class: 'app-main' })
  const large = h(
    'button',
    { class: 'btn btn--text', type: 'button', 'aria-pressed': String(document.documentElement.classList.contains('is-large')) },
    '글씨 크게',
  )
  large.addEventListener('click', () => {
    large.setAttribute('aria-pressed', String(toggleLargeText()))
  })

  function paintBand(): void {
    const clock = getClock()
    if (!clock || !clock.demo_mode) {
      band.classList.add('hidden')
      return
    }
    band.classList.remove('hidden')
    replace(
      band,
      h('span', null, `시연 시각 ${dateTimeLabel(clock.business_now)}`),
      h('span', null, '예약·출석은 시연용 가상 데이터'),
    )
  }

  const tabs = TABS.map((tab) =>
    h(
      'a',
      { class: `tab${tab.id === active ? ' tab--active' : ''}`, href: tab.href, 'aria-current': tab.id === active ? 'page' : null },
      icon(tab.icon),
      h('span', null, tab.label),
      h('span', { class: 'tab__bar' }),
    ),
  )

  replace(
    root,
    h(
      'div',
      { class: 'app-root' },
      h(
        'div',
        { class: 'app-frame' },
        h('header', null, h('div', { class: 'app-top' }, h('span', { class: 'app-brand' }, '든든한끼'), large), band),
        content,
        h('nav', { class: 'tabbar', 'aria-label': '메뉴' }, tabs),
      ),
    ),
  )
  paintBand()
  const unsubscribe = subscribeClock(paintBand)
  return { content, dispose: unsubscribe }
}
