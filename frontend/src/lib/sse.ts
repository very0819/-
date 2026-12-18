// SSE: EventSource는 헤더를 못 넣으므로 fetch로 열고 스트림을 직접 읽는다(05_FRONTEND.md §2.4).
import { authHeaders, handleUnauthorized } from './api'
import { apiUrl } from './config'
import type { Role, SseEvent } from './types'

export interface SseOptions {
  /** 처음 연결 뒤, 끊겼다가 다시 연결될 때마다 부른다(화면 데이터를 REST로 다시 조회) */
  onReconnect?: () => void
  retryMs?: number
}

export interface SseHandle {
  close(): void
}

/** 한 덩어리(빈 줄로 끝남)를 이벤트로 바꾼다. ':'로 시작하는 줄(heartbeat)은 무시한다. */
export function parseBlock(block: string): SseEvent | null {
  let name = 'message'
  const dataLines: string[] = []
  for (const rawLine of block.split('\n')) {
    const line = rawLine.replace(/\r$/, '')
    if (line === '' || line.startsWith(':')) continue
    if (line.startsWith('event:')) name = line.slice(6).trim()
    else if (line.startsWith('data:')) dataLines.push(line.slice(5).trimStart())
  }
  if (dataLines.length === 0) return null
  try {
    return { name, data: JSON.parse(dataLines.join('\n')) as Record<string, unknown> }
  } catch {
    return null
  }
}

export function openSse(
  path: string,
  role: Role,
  onEvent: (event: SseEvent) => void,
  options: SseOptions = {},
): SseHandle {
  let closed = false
  const controller = new AbortController()
  const retryMs = options.retryMs ?? 3000

  async function readStream(response: Response): Promise<void> {
    const reader = response.body!.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    while (!closed) {
      const { value, done } = await reader.read()
      if (done) return
      buffer += decoder.decode(value, { stream: true })
      buffer = buffer.replace(/\r\n/g, '\n')
      let cut = buffer.indexOf('\n\n')
      while (cut >= 0) {
        const event = parseBlock(buffer.slice(0, cut))
        buffer = buffer.slice(cut + 2)
        if (event) onEvent(event)
        cut = buffer.indexOf('\n\n')
      }
    }
  }

  async function run(): Promise<void> {
    let connectedBefore = false
    while (!closed) {
      try {
        const response = await fetch(apiUrl(path), {
          headers: { ...authHeaders(role), Accept: 'text/event-stream' },
          signal: controller.signal,
        })
        if (response.status === 401) {
          let code = 'UNAUTHORIZED'
          try {
            const payload = (await response.json()) as { detail?: { code?: string } }
            code = payload.detail?.code ?? code
          } catch {
            // 본문이 없으면 UNAUTHORIZED로 본다
          }
          handleUnauthorized(role, code)
          return
        }
        if (response.ok && response.body) {
          if (connectedBefore && options.onReconnect) options.onReconnect()
          connectedBefore = true
          await readStream(response)
        }
      } catch {
        // 네트워크 오류: 아래에서 3초 뒤 다시 연결한다
      }
      if (closed) return
      await new Promise((resolve) => window.setTimeout(resolve, retryMs))
    }
  }

  void run()
  return {
    close() {
      closed = true
      controller.abort()
    },
  }
}
