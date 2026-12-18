// 날짜·시각·금액 표시. ISO 문자열의 한국 시각을 그대로 읽는다(브라우저 시간대로 바꾸지 않는다).
import { WEEKDAY_NAME } from './text'

export function parseIsoDate(iso: string): { y: number; m: number; d: number } {
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number)
  return { y, m, d }
}

/** 0=월 … 6=일 */
export function weekdayIndex(iso: string): number {
  const { y, m, d } = parseIsoDate(iso)
  const day = new Date(Date.UTC(y, m - 1, d)).getUTCDay()
  return (day + 6) % 7
}

/** 1=월 … 7=일 (서버의 repeat_days와 같은 번호) */
export function weekdayNumber(iso: string): number {
  return weekdayIndex(iso) + 1
}

export function addDays(iso: string, count: number): string {
  const { y, m, d } = parseIsoDate(iso)
  const moved = new Date(Date.UTC(y, m - 1, d + count))
  const yy = moved.getUTCFullYear()
  const mm = String(moved.getUTCMonth() + 1).padStart(2, '0')
  const dd = String(moved.getUTCDate()).padStart(2, '0')
  return `${yy}-${mm}-${dd}`
}

export function dayDiff(fromIso: string, toIso: string): number {
  const a = parseIsoDate(fromIso)
  const b = parseIsoDate(toIso)
  return Math.round((Date.UTC(b.y, b.m - 1, b.d) - Date.UTC(a.y, a.m - 1, a.d)) / 86400000)
}

/** "12월 22일 (화)" */
export function dateLabel(iso: string): string {
  const { m, d } = parseIsoDate(iso)
  return `${m}월 ${d}일 (${WEEKDAY_NAME[weekdayIndex(iso)]})`
}

/** "12/22" */
export function shortDate(iso: string): string {
  const { m, d } = parseIsoDate(iso)
  return `${String(m).padStart(2, '0')}/${String(d).padStart(2, '0')}`
}

/** "12/22 화" */
export function shortDateDay(iso: string): string {
  return `${shortDate(iso)} ${WEEKDAY_NAME[weekdayIndex(iso)]}`
}

/** "11:30:00" → "11:30" */
export function timeHM(time: string | null | undefined): string {
  return time ? time.slice(0, 5) : ''
}

function clockText(hour: number, minute: number): string {
  const half = hour < 12 ? '오전' : '오후'
  const h12 = hour % 12 === 0 ? 12 : hour % 12
  return `${half} ${h12}:${String(minute).padStart(2, '0')}`
}

/** "2026-12-21T09:30:00+09:00" → "12월 21일 오전 9:30" */
export function dateTimeLabel(isoDateTime: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(isoDateTime)
  if (!match) return isoDateTime
  const [, , month, day, hour, minute] = match
  return `${Number(month)}월 ${Number(day)}일 ${clockText(Number(hour), Number(minute))}`
}

/** "2026-12-21T09:30:00+09:00" → "12월 21일 09:30" (관제용) */
export function dateTimeShort(isoDateTime: string): string {
  const match = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})/.exec(isoDateTime)
  if (!match) return isoDateTime
  const [, , month, day, hour, minute] = match
  return `${Number(month)}월 ${Number(day)}일 ${hour}:${minute}`
}

export function won(amount: number): string {
  return `${amount.toLocaleString('ko-KR')}원`
}

/** 1=월 … 7=일 목록 → "월·화·수" 대신 "월 화 수" */
export function daysText(days: number[] | null): string {
  if (!days || days.length === 0) return ''
  return [...days]
    .sort((a, b) => a - b)
    .map((n) => WEEKDAY_NAME[n - 1])
    .join(' ')
}

export function distanceText(meters: number): string {
  if (meters >= 1000) return `${(meters / 1000).toFixed(1)}km`
  return `${meters}m`
}
