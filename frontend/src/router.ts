// 화면 연결. 수혜자는 해시(#/...), 관제는 #/admin/..., 기관 화면은 주소 경로(/inst/display/{token}, /inst/manage/{token}).
import { mountAdmin } from './admin'
import { mountAttend } from './app/attend'
import { mountHome } from './app/home'
import { mountPlaces } from './app/places'
import { mountSettings } from './app/settings'
import { mountSupport } from './app/support'
import { mountInst } from './inst'
import { api, onUnauthorized } from './lib/api'
import { startClockPolling, stopClockPolling } from './lib/clock'
import { go } from './lib/nav'
import type { Cleanup } from './lib/nav'
import { applyLargeText } from './lib/prefs'
import { getToken, replaceToken } from './lib/session'
import type { LoginResult } from './lib/types'
import { mountLogin } from './login'

const DAY_MS = 24 * 60 * 60 * 1000

function redirect(hash: string): void {
  window.history.replaceState(null, '', hash)
}

/** 수혜자 토큰 연장: 웹을 열 때와 24시간마다. 담당자 토큰은 연장하지 않는다(8시간). */
async function refreshAppToken(): Promise<void> {
  if (!getToken('app')) return
  try {
    const result = await api<LoginResult>('POST', '/api/app/auth/refresh', { body: {} })
    // 그 사이 로그아웃·401로 토큰이 지워졌으면 되살리지 않는다
    if (result?.access_token && getToken('app')) replaceToken('app', result.access_token)
  } catch {
    // 연장하지 못해도 지금 토큰으로 계속 쓴다. 401이면 api()가 로그인 화면으로 보낸다
  }
}

export function startApp(root: HTMLElement): () => void {
  applyLargeText()
  startClockPolling()
  let cleanup: Cleanup | void
  let depth = 0

  function render(): void {
    if (typeof cleanup === 'function') cleanup()
    cleanup = undefined
    depth += 1
    try {
      draw()
    } finally {
      depth -= 1
    }
  }

  function draw(): void {
    const inst = /^\/inst\/(display|manage)\/([^/?#]+)/.exec(window.location.pathname)
    if (inst) {
      cleanup = mountInst(root, inst[1] as 'display' | 'manage', decodeURIComponent(inst[2]))
      return
    }
    const path = window.location.hash.replace(/^#/, '') || '/'
    if (path.startsWith('/admin')) {
      if (path === '/admin/login') {
        cleanup = mountLogin(root, 'admin')
      } else if (!getToken('admin')) {
        if (depth < 3) {
          redirect('#/admin/login')
          draw()
        }
      } else {
        cleanup = mountAdmin(root, path)
      }
      return
    }
    if (path === '/login') {
      if (getToken('app')) {
        redirect('#/')
        draw()
        return
      }
      cleanup = mountLogin(root, 'app')
      return
    }
    if (!getToken('app')) {
      if (depth < 3) {
        redirect('#/login')
        draw()
      }
      return
    }
    switch (path) {
      case '/attend':
        cleanup = mountAttend(root)
        return
      case '/places':
        cleanup = mountPlaces(root)
        return
      case '/support':
      case '/support/policies':
        cleanup = mountSupport(root, 'policies')
        return
      case '/support/apply':
        cleanup = mountSupport(root, 'apply')
        return
      case '/support/mine':
        cleanup = mountSupport(root, 'mine')
        return
      case '/settings':
        cleanup = mountSettings(root)
        return
      default:
        cleanup = mountHome(root)
    }
  }

  onUnauthorized((role) => go(role === 'admin' ? '#/admin/login' : '#/login'))
  window.addEventListener('hashchange', render)
  void refreshAppToken()
  const refreshTimer = window.setInterval(() => void refreshAppToken(), DAY_MS)
  render()

  return () => {
    window.removeEventListener('hashchange', render)
    window.clearInterval(refreshTimer)
    stopClockPolling()
    onUnauthorized(null)
    if (typeof cleanup === 'function') cleanup()
  }
}
