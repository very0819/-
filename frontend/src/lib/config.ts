// 05_FRONTEND.md §1. 백엔드 주소는 환경변수 하나(VITE_API_BASE_URL)만 쓴다. 코드에 주소를 박지 않는다.

export function apiBase(): string {
  const value = import.meta.env.VITE_API_BASE_URL as string | undefined
  return value ?? ''
}

/** 값이 있으면(`/` 포함) 연결 모드, 없으면 비연결 시연 모드(샘플 데이터). */
export function isConnected(): boolean {
  return apiBase() !== ''
}

export function apiUrl(path: string): string {
  const base = apiBase()
  if (base === '' || base === '/') return path
  return base.replace(/\/+$/, '') + path
}
