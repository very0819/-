// 토큰은 역할별로 따로 저장한다(05_FRONTEND.md §2.2). 실명·전화·주소는 저장하지 않는다.
import type { LoginResult, Role } from './types'

const TOKEN_KEY: Record<Role, string> = { app: 'dd_token_app', admin: 'dd_token_admin' }
const USER_KEY: Record<Role, string> = { app: 'dd_user_app', admin: 'dd_user_admin' }

export interface SessionUser {
  user_id: number
  household_id: number | null
  display_name: string
}

export function getToken(role: Role): string | null {
  return localStorage.getItem(TOKEN_KEY[role])
}

export function saveLogin(role: Role, result: LoginResult): void {
  delete flash[role]
  localStorage.setItem(TOKEN_KEY[role], result.access_token)
  const user: SessionUser = {
    user_id: result.user_id,
    household_id: result.household_id,
    display_name: result.display_name,
  }
  localStorage.setItem(USER_KEY[role], JSON.stringify(user))
}

export function replaceToken(role: Role, token: string): void {
  localStorage.setItem(TOKEN_KEY[role], token)
}

export function getUser(role: Role): SessionUser | null {
  const raw = localStorage.getItem(USER_KEY[role])
  if (!raw) return null
  try {
    return JSON.parse(raw) as SessionUser
  } catch {
    return null
  }
}

export function clearSession(role: Role): void {
  localStorage.removeItem(TOKEN_KEY[role])
  localStorage.removeItem(USER_KEY[role])
}

/* 로그인 화면에 한 번 보여 줄 안내(401로 쫓겨났을 때) */
const flash: Partial<Record<Role, string>> = {}

export function setFlash(role: Role, message: string): void {
  flash[role] = message
}

/** 화면을 다시 그려도 안내가 사라지지 않게 읽기만 한다. 로그인을 시도하면 지운다. */
export function peekFlash(role: Role): string | null {
  return flash[role] ?? null
}

export function clearFlash(role: Role): void {
  delete flash[role]
}

/* 마스킹된 이름에서 괄호 부분을 뺀다: "김*철 (수혜자)" → "김*철" */
export function maskedNameOf(displayName: string): string {
  return displayName.replace(/\s*[(（].*$/, '').trim()
}
