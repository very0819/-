// 여러 화면이 같이 쓰는 부품: 그릇, 위험 단계 표, 시트·패널, 아이콘.
import bowlDashed from '../assets/icons/bowl-dashed.svg?raw'
import bowlEmpty from '../assets/icons/bowl-empty.svg?raw'
import bowlFull from '../assets/icons/bowl-full.svg?raw'
import iconBowl from '../assets/icons/icon-bowl.svg?raw'
import iconDocument from '../assets/icons/icon-document.svg?raw'
import iconGear from '../assets/icons/icon-gear.svg?raw'
import iconPhone from '../assets/icons/icon-phone.svg?raw'
import iconPin from '../assets/icons/icon-pin.svg?raw'
import { h, svgFromMarkup } from './dom'
import { RISK_NAME } from './text'
import type { RiskBand, SlotState } from './types'

export const ICONS = {
  bowl: iconBowl,
  pin: iconPin,
  document: iconDocument,
  gear: iconGear,
  phone: iconPhone,
} as const

export function icon(name: keyof typeof ICONS): SVGElement {
  return svgFromMarkup(ICONS[name])
}

export type BowlKind = 'full' | 'dashed' | 'empty'

export function bowlKindOf(state: SlotState): BowlKind {
  if (state === 'COVERED_SERVICE' || state === 'COVERED_SELF') return 'full'
  if (state === 'PENDING' || state === 'PLANNED') return 'dashed'
  return 'empty'
}

const BOWL_MARKUP: Record<BowlKind, string> = { full: bowlFull, dashed: bowlDashed, empty: bowlEmpty }

/** 그릇 그림. 크기는 CSS의 --bowl-size로 정한다. rise가 true면 채움이 0.4초 동안 차오른다. */
export function bowl(kind: BowlKind, ariaLabel: string, options: { rise?: boolean; size?: number } = {}): HTMLElement {
  const wrapper = h('span', {
    class: `bowl bowl--${kind}${options.rise ? ' bowl--rise' : ''}`,
    role: 'img',
    'aria-label': ariaLabel,
  })
  if (options.size) wrapper.style.setProperty('--bowl-size', `${options.size}px`)
  wrapper.appendChild(svgFromMarkup(BOWL_MARKUP[kind]))
  return wrapper
}

/** 위험 단계 표: 늘 글자와 함께 쓴다(색만으로 전하지 않는다). */
export function riskBadge(band: RiskBand): HTMLElement {
  return h('span', { class: `risk-badge risk-badge--${band}` }, RISK_NAME[band])
}

/** "[긴급] 90" 모양. today_risk가 null이면 "[정보 부족]"만. */
export function riskCell(band: RiskBand, risk: number | null): HTMLElement {
  const cell = h('span', { class: 'risk-cell' }, riskBadge(band))
  if (risk !== null && risk !== undefined) cell.appendChild(h('span', { class: 'risk-cell__num' }, String(risk)))
  return cell
}

export interface Overlay {
  root: HTMLElement
  body: HTMLElement
  close(): void
}

function openOverlay(className: 'sheet' | 'side-panel', title: string, onClose?: () => void): Overlay {
  const previouslyFocused = document.activeElement as HTMLElement | null
  const scrim = h('div', { class: 'scrim' })
  const body = h('div', { class: `${className}__body` })
  const closeButton = h('button', { class: 'btn btn--text', type: 'button' }, '닫기')
  const heading = h('h2', { id: 'overlay-title' }, title)
  const panel = h(
    'div',
    { class: className, role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': 'overlay-title' },
    h('div', { class: 'overlay-head' }, heading, closeButton),
    body,
  )
  const root = h('div', { class: 'overlay-root' }, scrim, panel)
  document.body.appendChild(root)

  function close(): void {
    document.removeEventListener('keydown', onKey)
    root.remove()
    previouslyFocused?.focus?.()
    onClose?.()
  }
  function onKey(event: KeyboardEvent): void {
    if (event.key === 'Escape') close()
  }
  scrim.addEventListener('click', close)
  closeButton.addEventListener('click', close)
  document.addEventListener('keydown', onKey)
  closeButton.focus()
  return { root, body, close }
}

/** 수혜자 웹의 아래에서 올라오는 창 */
export function openSheet(title: string, onClose?: () => void): Overlay {
  return openOverlay('sheet', title, onClose)
}

/** 관제 웹의 오른쪽 480px 패널(창을 쓰지 않는다) */
export function openPanel(title: string, onClose?: () => void): Overlay {
  return openOverlay('side-panel', title, onClose)
}

/** 확인 시트: 확인하면 true */
export function confirmSheet(
  title: string,
  message: string,
  confirmLabel: string,
  options: { danger?: boolean; panel?: boolean } = {},
): Promise<boolean> {
  return new Promise((resolve) => {
    let answered = false
    const overlay = (options.panel ? openPanel : openSheet)(title, () => {
      if (!answered) resolve(false)
    })
    const yes = h(
      'button',
      { class: `btn btn--block ${options.danger ? 'btn--danger' : 'btn--primary'}`, type: 'button' },
      confirmLabel,
    )
    const no = h('button', { class: 'btn btn--block btn--outline', type: 'button' }, '그만두기')
    yes.addEventListener('click', () => {
      answered = true
      overlay.close()
      resolve(true)
    })
    no.addEventListener('click', () => overlay.close())
    overlay.body.append(h('p', null, message), yes, no)
  })
}

/** 버튼을 잠그고 작업이 끝나면 푼다. 전송 중에 다시 눌러도 한 번만 보낸다. */
export async function lockWhile(button: HTMLButtonElement, job: () => Promise<void>): Promise<void> {
  if (button.disabled) return
  button.disabled = true
  try {
    await job()
  } finally {
    button.disabled = false
  }
}
