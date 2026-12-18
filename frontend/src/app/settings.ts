// 내 설정 (05_FRONTEND.md §4.6): 내 정보(마스킹된 이름), 로그아웃, 홈 화면에 추가하기, 글씨 크게, 소리로 듣기.
// 식단·건강 관련 입력 항목은 이번 판에서 뺐다(05_FRONTEND.md §3).
import { h, replace, toast } from '../lib/dom'
import { go } from '../lib/nav'
import type { Cleanup } from '../lib/nav'
import { isLargeText, speak, stopSpeaking, toggleLargeText } from '../lib/prefs'
import { clearSession, getUser } from '../lib/session'
import { buildAppShell } from './shell'

export function mountSettings(root: HTMLElement): Cleanup {
  const user = getUser('app')
  const shell = buildAppShell(root, 'settings')

  const large = h(
    'button',
    { class: 'btn btn--outline btn--block', type: 'button', 'aria-pressed': String(isLargeText()), 'data-action': 'large' },
    isLargeText() ? '글씨 작게 보기' : '글씨 크게 보기',
  )
  large.addEventListener('click', () => {
    const on = toggleLargeText()
    large.setAttribute('aria-pressed', String(on))
    large.textContent = on ? '글씨 작게 보기' : '글씨 크게 보기'
  })

  const listen = h('button', { class: 'btn btn--outline btn--block', type: 'button' }, '화면 내용 소리로 듣기')
  listen.addEventListener('click', () => {
    stopSpeaking()
    const text = shell.content.innerText || shell.content.textContent || ''
    if (!speak(text)) toast('이 기기에서는 소리로 듣기를 쓸 수 없어요')
  })

  const logout = h('button', { class: 'btn btn--outline btn--block', type: 'button', 'data-action': 'logout' }, '로그아웃')
  logout.addEventListener('click', () => {
    clearSession('app')
    go('#/login')
  })

  replace(
    shell.content,
    h(
      'section',
      { class: 'band' },
      h('h1', null, '내 설정'),
      h('h2', null, '내 정보'),
      h('p', null, user?.display_name ?? ''),
      logout,
    ),
    h('section', { class: 'band band--paper' }, h('h2', null, '글씨와 소리'), large, listen),
    h(
      'section',
      { class: 'band' },
      h('h2', null, '홈 화면에 추가하기'),
      h('p', null, '휴대폰 브라우저의 메뉴에서 "홈 화면에 추가"를 누르면 앱처럼 바로 열 수 있어요.'),
    ),
  )
  return () => {
    stopSpeaking()
    shell.dispose()
  }
}
