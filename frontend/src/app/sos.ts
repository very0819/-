// 수혜자 SOS 전송. 홈의 "식사 어려움"과 출석 거절 화면의 "못 받았어요" 버튼이 같이 쓴다.
// 키 규칙(05_FRONTEND.md §2.3): 누르는 순간 키를 만들고, 응답을 못 받았으면 같은 키로 다시 보낸다.
import { post } from '../lib/api'
import { withIdempotency } from '../lib/idem'
import type { MealCheckResult } from '../lib/types'

export function sosScope(userId: number): string {
  return `app:${userId}:sos`
}

export function sendSos(userId: number, householdId: number): Promise<MealCheckResult> {
  return withIdempotency(sosScope(userId), (key) =>
    post<MealCheckResult>('/api/app/meal-check', { household_id: householdId, check_status: 'SOS' }, key),
  )
}

/** 잘 먹었어요!(GOOD)·조금 부족해요(LOW)는 키 없이 보낸다. */
export function sendMealCheck(householdId: number, status: 'GOOD' | 'LOW'): Promise<MealCheckResult> {
  return post<MealCheckResult>('/api/app/meal-check', { household_id: householdId, check_status: status })
}
