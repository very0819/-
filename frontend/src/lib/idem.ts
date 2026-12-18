// Idempotency-Key 규칙(05_FRONTEND.md §2.3, 명세 §9.2).
//  1. 버튼을 누르는 순간 키를 만든다.  2. 응답을 못 받았으면 같은 키로 다시 보낸다.
//  3. 확정되지 않은 키가 남아 있으면 그 키로 보낸다.  4. 응답(성공이든 4xx든)을 받으면 키를 버린다.
//  5. 미확정 키는 계정·가구별로 localStorage에 둔다(새로고침 뒤에도 같은 키로 재전송).
import { ApiError } from './api'

const PREFIX = 'dd_idem:'

export function newUuid(): string {
  const c = globalThis.crypto
  if (c && typeof c.randomUUID === 'function') return c.randomUUID()
  const bytes = new Uint8Array(16)
  c.getRandomValues(bytes)
  bytes[6] = (bytes[6] & 0x0f) | 0x40
  bytes[8] = (bytes[8] & 0x3f) | 0x80
  const hex = Array.from(bytes, (byte) => byte.toString(16).padStart(2, '0')).join('')
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`
}

export function pendingKey(scope: string): string {
  const stored = localStorage.getItem(PREFIX + scope)
  if (stored) return stored
  const key = newUuid()
  localStorage.setItem(PREFIX + scope, key)
  return key
}

export function releaseKey(scope: string): void {
  localStorage.removeItem(PREFIX + scope)
}

const inFlight = new Map<string, Promise<unknown>>()

/** 같은 범위(scope)의 요청이 보내지는 중이면 그 요청을 그대로 돌려준다(이중 전송 방지). */
export function withIdempotency<T>(scope: string, send: (key: string) => Promise<T>): Promise<T> {
  const running = inFlight.get(scope)
  if (running) return running as Promise<T>
  const key = pendingKey(scope)
  const job = (async () => {
    try {
      const result = await send(key)
      releaseKey(scope)
      return result
    } catch (error) {
      if (error instanceof ApiError && error.status > 0) releaseKey(scope)
      throw error
    } finally {
      inFlight.delete(scope)
    }
  })()
  inFlight.set(scope, job)
  return job
}
