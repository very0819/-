// 시연 시각(05_FRONTEND.md §2.5). "오늘", "마감", "배식 시간" 판단은 브라우저 시계가 아니라 이 값을 쓴다.
import { get } from './api'
import { addDays } from './format'
import type { ClockInfo } from './types'

let current: ClockInfo | null = null
const listeners = new Set<(clock: ClockInfo | null) => void>()

export function getClock(): ClockInfo | null {
  return current
}

export function subscribeClock(listener: (clock: ClockInfo | null) => void): () => void {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

export function setClockForTest(clock: ClockInfo | null): void {
  current = clock
  listeners.forEach((listener) => listener(current))
}

export async function refreshClock(): Promise<ClockInfo | null> {
  try {
    current = await get<ClockInfo>('/api/system/clock')
  } catch {
    // 시계를 못 읽으면 이전 값을 그대로 쓴다
  }
  listeners.forEach((listener) => listener(current))
  return current
}

let timer: number | null = null

export function startClockPolling(): void {
  if (timer !== null) return
  void refreshClock()
  timer = window.setInterval(() => void refreshClock(), 30000)
}

export function stopClockPolling(): void {
  if (timer !== null) window.clearInterval(timer)
  timer = null
}

/** 업무일 "오늘". 시계를 아직 못 읽었을 때만 브라우저 날짜를 임시로 쓴다. */
export function today(): string {
  if (current) return current.business_today
  const now = new Date()
  const mm = String(now.getMonth() + 1).padStart(2, '0')
  const dd = String(now.getDate()).padStart(2, '0')
  return `${now.getFullYear()}-${mm}-${dd}`
}

export function todayPlus(days: number): string {
  return addDays(today(), days)
}
