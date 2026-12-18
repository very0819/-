// 로그인 화면 (수혜자·관제 공용). 05_FRONTEND.md §2.2, §4.1, 06_DESIGN.md §5.5, §6.5.
import { ApiError, api } from './lib/api'
import { getClock, refreshClock, subscribeClock } from './lib/clock'
import { isConnected } from './lib/config'
import { DEMO_ADMIN, DEMO_BENEFICIARIES, DEMO_PASSWORD } from './lib/demo'
import { h, replace } from './lib/dom'
import { go } from './lib/nav'
import type { Cleanup } from './lib/nav'
import { clearFlash, peekFlash, saveLogin } from './lib/session'
import { LOGIN_LOCKED, LOGIN_WRONG, errorText } from './lib/text'
import type { LoginResult, Role } from './lib/types'
import { toggleLargeText } from './lib/prefs'

function showQuick(): boolean {
  if (!isConnected()) return true
  return getClock()?.demo_auto_login === true
}

export function mountLogin(root: HTMLElement, role: Role): Cleanup {
  const isApp = role === 'app'
  const message = h('div', { class: 'notice notice--danger hidden', role: 'alert' })
  const loginId = h('input', {
    class: 'input',
    id: 'login_id',
    name: 'login_id',
    autocomplete: 'username',
    autocapitalize: 'off',
    required: true,
  })
  const password = h('input', {
    class: 'input',
    id: 'password',
    name: 'password',
    type: 'password',
    autocomplete: 'current-password',
    required: true,
  })
  const reveal = h('input', { type: 'checkbox', id: 'reveal' })
  const submit = h('button', { class: 'btn btn--primary btn--block', type: 'submit' }, '로그인')
  const quick = h('div', { class: 'quick-slot' })

  function setMessage(text: string | null, link?: { href: string; label: string }): void {
    if (!text) {
      message.classList.add('hidden')
      replace(message)
      return
    }
    message.classList.remove('hidden')
    replace(message, text, link ? [' ', h('a', { href: link.href }, link.label)] : null)
  }

  async function doLogin(id: string, pw: string): Promise<void> {
    clearFlash(role)
    setMessage(null)
    submit.disabled = true
    try {
      const result = await api<LoginResult>('POST', '/api/auth/login', {
        body: { login_id: id, password: pw },
        role: null,
      })
      if (isApp && result.role !== 'BENEFICIARY') {
        setMessage('담당자는 관제 웹에서 로그인하세요.', { href: '#/admin/login', label: '관제 로그인 화면으로 가기' })
        return
      }
      if (!isApp && result.role !== 'ADMIN') {
        setMessage('수혜자는 수혜자 웹에서 로그인하세요.', { href: '#/login', label: '수혜자 로그인 화면으로 가기' })
        return
      }
      saveLogin(role, result)
      go(isApp ? '#/' : '#/admin')
    } catch (error) {
      if (error instanceof ApiError) {
        if (error.status === 429) setMessage(LOGIN_LOCKED)
        else if (error.status === 401) setMessage(LOGIN_WRONG)
        else setMessage(errorText(error.code))
      } else {
        setMessage(errorText(undefined))
      }
    } finally {
      submit.disabled = false
    }
  }

  function renderQuick(): void {
    if (!showQuick()) {
      replace(quick)
      return
    }
    const buttons = (isApp ? DEMO_BENEFICIARIES : [DEMO_ADMIN]).map((account) =>
      h(
        'button',
        {
          class: 'btn btn--outline btn--block',
          type: 'button',
          'data-login-id': account.login_id,
          onclick: () => void doLogin(account.login_id, DEMO_PASSWORD),
        },
        account.label,
      ),
    )
    replace(
      quick,
      h(
        'div',
        { class: 'quick' },
        isApp ? h('h2', null, '시연 계정으로 바로 들어가기') : null,
        h('div', { class: isApp ? 'quick__grid' : 'stack' }, buttons),
        h('p', { class: 'small soft', style: 'margin-top:12px' }, '발표·실습용 시연 계정입니다'),
      ),
    )
  }

  reveal.addEventListener('change', () => {
    password.type = reveal.checked ? 'text' : 'password'
  })

  const form = h(
    'form',
    {
      class: 'stack',
      onsubmit: (event: Event) => {
        event.preventDefault()
        void doLogin(loginId.value.trim(), password.value)
      },
    },
    message,
    h('label', { class: 'field' }, h('span', { class: 'field__label' }, '아이디'), loginId),
    h('label', { class: 'field' }, h('span', { class: 'field__label' }, '비밀번호'), password),
    h('label', { class: 'check' }, reveal, '비밀번호 보기'),
    submit,
  )

  const flash = peekFlash(role)
  if (flash) setMessage(flash)

  if (isApp) {
    replace(
      root,
      h(
        'div',
        { class: 'app-root' },
        h(
          'div',
          { class: 'app-frame' },
          h(
            'div',
            { class: 'app-top' },
            h('span', { class: 'app-brand' }, ''),
            h('button', { class: 'btn btn--text', type: 'button', onclick: () => toggleLargeText() }, '글씨 크게'),
          ),
          h(
            'main',
            { class: 'login' },
            h('h1', { class: 'login__title' }, '든든한끼'),
            h('p', { class: 'soft' }, '오늘도 든든하게, 함께하는 한 끼'),
            form,
            quick,
            h('p', { class: 'small soft' }, '비밀번호를 잊으셨으면 담당 복지사에게 연락하세요'),
          ),
        ),
      ),
    )
  } else {
    replace(
      root,
      h(
        'div',
        { class: 'admin-root theme-admin admin-login' },
        h(
          'main',
          { class: 'admin-login__box stack' },
          h('h1', null, '든든한끼 관제'),
          form,
          quick,
        ),
      ),
    )
  }

  renderQuick()
  const unsubscribe = subscribeClock(() => renderQuick())
  void refreshClock()
  return () => unsubscribe()
}
