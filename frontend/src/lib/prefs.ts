// 서버와 무관한 화면 설정: 글씨 크게, 소리로 듣기.
const LARGE_KEY = 'dd_large_text'

export function isLargeText(): boolean {
  return localStorage.getItem(LARGE_KEY) === '1'
}

export function applyLargeText(): void {
  document.documentElement.classList.toggle('is-large', isLargeText())
}

export function toggleLargeText(): boolean {
  const next = !isLargeText()
  localStorage.setItem(LARGE_KEY, next ? '1' : '0')
  applyLargeText()
  return next
}

/** 화면 내용 소리로 듣기. 브라우저가 지원하지 않으면 false. */
export function speak(text: string): boolean {
  if (typeof window === 'undefined' || !('speechSynthesis' in window)) return false
  const utterance = new SpeechSynthesisUtterance(text)
  utterance.lang = 'ko-KR'
  window.speechSynthesis.cancel()
  window.speechSynthesis.speak(utterance)
  return true
}

export function stopSpeaking(): void {
  if (typeof window !== 'undefined' && 'speechSynthesis' in window) window.speechSynthesis.cancel()
}
