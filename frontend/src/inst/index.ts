import type { Cleanup } from '../lib/nav'
import { mountDisplay } from './display'
import { mountManage } from './manage'

/** /inst/display/{token}, /inst/manage/{token} 로그인 없이 열리는 기관 화면 */
export function mountInst(root: HTMLElement, kind: 'display' | 'manage', token: string): Cleanup {
  return kind === 'display' ? mountDisplay(root, token) : mountManage(root, token)
}
