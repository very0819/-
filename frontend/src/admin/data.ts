// 관제 목록 공유 저장소. 화면 진입, SSE 이벤트, 처리 성공 뒤에 다시 조회한다(05_FRONTEND.md §5.1).
import { get } from '../lib/api'
import type { HouseholdRow, MealCheckItem, PendingRequest } from '../lib/types'

export interface AdminState {
  households: HouseholdRow[] | null
  pendingCount: number
  mealCheckCount: number
  failed: boolean
}

let state: AdminState = { households: null, pendingCount: 0, mealCheckCount: 0, failed: false }
const listeners = new Set<(next: AdminState) => void>()

export function getAdminState(): AdminState {
  return state
}

export function subscribeAdmin(listener: (next: AdminState) => void): () => void {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

function publish(): void {
  listeners.forEach((listener) => listener(state))
}

export function findHousehold(householdId: number): HouseholdRow | undefined {
  return state.households?.find((row) => row.household_id === householdId)
}

export function resetAdminState(): void {
  state = { households: null, pendingCount: 0, mealCheckCount: 0, failed: false }
}

let running: Promise<void> | null = null
let again = false

/** 목록과 건수를 다시 조회한다. 조회 중에 또 부르면 끝난 뒤 한 번 더 조회한다. */
export function reloadAdmin(): Promise<void> {
  if (running) {
    again = true
    return running
  }
  running = (async () => {
    do {
      again = false
      try {
        const [households, pending, checks] = await Promise.all([
          get<HouseholdRow[]>('/api/admin/households'),
          get<PendingRequest[]>('/api/admin/support-requests', { status: 'PENDING' }),
          get<MealCheckItem[]>('/api/admin/meal-checks'),
        ])
        state = {
          households,
          pendingCount: pending.length,
          mealCheckCount: checks.length,
          failed: false,
        }
      } catch {
        state = { ...state, failed: true }
      }
      publish()
    } while (again)
  })().finally(() => {
    running = null
  })
  return running
}
