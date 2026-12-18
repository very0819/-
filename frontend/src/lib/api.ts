// API 호출 한 곳. 모든 요청에 Authorization을 붙이고, 401은 여기서 공통으로 처리한다(05_FRONTEND.md §2).
import { apiUrl } from './config'
import { clearSession, getToken, setFlash } from './session'
import { LOGIN_NOTICE } from './text'
import type { ErrorDetail, Role } from './types'

export class ApiError extends Error {
  status: number
  code: string
  detail: ErrorDetail

  constructor(status: number, detail: ErrorDetail) {
    super(detail.code)
    this.status = status
    this.code = detail.code
    this.detail = detail
  }
}

type Query = Record<string, string | number | boolean | null | undefined>

export interface RequestOptions {
  body?: unknown
  query?: Query
  idemKey?: string
  role?: Role | null
  signal?: AbortSignal
}

let unauthorizedHandler: ((role: Role) => void) | null = null

export function onUnauthorized(handler: ((role: Role) => void) | null): void {
  unauthorizedHandler = handler
}

export function roleOfPath(path: string): Role | null {
  if (path.startsWith('/api/admin') || path.startsWith('/api/sse/admin')) return 'admin'
  if (path.startsWith('/api/app') || path.startsWith('/api/sse/app')) return 'app'
  return null
}

function buildUrl(path: string, query?: Query): string {
  let url = apiUrl(path)
  if (query) {
    const params = new URLSearchParams()
    for (const [key, value] of Object.entries(query)) {
      if (value !== undefined && value !== null && value !== '') params.set(key, String(value))
    }
    const text = params.toString()
    if (text) url += (url.includes('?') ? '&' : '?') + text
  }
  return url
}

export function authHeaders(role: Role | null): Record<string, string> {
  if (!role) return {}
  const token = getToken(role)
  return token ? { Authorization: `Bearer ${token}` } : {}
}

/** 401: 토큰을 지우고 로그인 화면 안내를 정한 뒤 로그인 화면으로 보낸다. */
export function handleUnauthorized(role: Role, code: string): void {
  clearSession(role)
  setFlash(role, LOGIN_NOTICE[code] ?? LOGIN_NOTICE.UNAUTHORIZED)
  if (unauthorizedHandler) unauthorizedHandler(role)
}

function toDetail(status: number, payload: unknown): ErrorDetail {
  if (payload && typeof payload === 'object' && 'detail' in payload) {
    const detail = (payload as { detail: unknown }).detail
    if (detail && typeof detail === 'object' && 'code' in detail) return detail as ErrorDetail
  }
  if (status === 404) return { code: 'NOT_FOUND' }
  if (status === 401) return { code: 'UNAUTHORIZED' }
  if (status === 403) return { code: 'FORBIDDEN' }
  if (status === 503) return { code: 'DB_UNAVAILABLE' }
  return { code: 'SERVER_ERROR' }
}

export async function api<T>(method: string, path: string, options: RequestOptions = {}): Promise<T> {
  const role = options.role === undefined ? roleOfPath(path) : options.role
  const headers: Record<string, string> = { ...authHeaders(role) }
  if (options.body !== undefined) headers['Content-Type'] = 'application/json'
  if (options.idemKey) headers['Idempotency-Key'] = options.idemKey

  let response: Response
  try {
    response = await fetch(buildUrl(path, options.query), {
      method,
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
      signal: options.signal,
    })
  } catch {
    throw new ApiError(0, { code: 'NETWORK' })
  }

  let payload: unknown = null
  const text = await response.text()
  if (text) {
    try {
      payload = JSON.parse(text)
    } catch {
      payload = null
    }
  }

  if (!response.ok) {
    const detail = toDetail(response.status, payload)
    if (response.status === 401 && role) handleUnauthorized(role, detail.code)
    throw new ApiError(response.status, detail)
  }
  return payload as T
}

export const get = <T>(path: string, query?: Query, signal?: AbortSignal) =>
  api<T>('GET', path, { query, signal })

export const post = <T>(path: string, body?: unknown, idemKey?: string) =>
  api<T>('POST', path, { body: body === undefined ? {} : body, idemKey })

export const put = <T>(path: string, body: unknown) => api<T>('PUT', path, { body })
