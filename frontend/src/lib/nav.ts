// 해시 경로 이동. 같은 경로로 다시 가도 화면을 새로 그린다.
export type Cleanup = () => void
export type Screen = (root: HTMLElement) => Cleanup | void

export function go(hash: string): void {
  if (window.location.hash === hash) {
    window.dispatchEvent(new HashChangeEvent('hashchange'))
  } else {
    window.location.hash = hash
  }
}
