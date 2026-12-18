// 아주 작은 DOM 도우미. 데이터는 항상 텍스트 노드로만 넣는다(innerHTML에 데이터를 넣지 않는다).

export type Child = Node | string | number | null | undefined | false | Child[]

type Props = Record<string, unknown> | null | undefined

export function h<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  props?: Props,
  ...children: Child[]
): HTMLElementTagNameMap[K] {
  const element = document.createElement(tag)
  if (props) {
    for (const [key, value] of Object.entries(props)) {
      if (value === undefined || value === null || value === false) continue
      if (key === 'class') {
        element.className = String(value)
      } else if (key.startsWith('on') && typeof value === 'function') {
        element.addEventListener(key.slice(2).toLowerCase(), value as EventListener)
      } else if (key === 'value' || key === 'checked' || key === 'disabled' || key === 'selected') {
        ;(element as unknown as Record<string, unknown>)[key] = value
      } else if (value === true) {
        element.setAttribute(key, '')
      } else {
        element.setAttribute(key, String(value))
      }
    }
  }
  append(element, children)
  return element
}

export function append(parent: Node, children: Child[]): void {
  for (const child of children) {
    if (Array.isArray(child)) {
      append(parent, child)
    } else if (child === null || child === undefined || child === false) {
      continue
    } else if (typeof child === 'string' || typeof child === 'number') {
      parent.appendChild(document.createTextNode(String(child)))
    } else {
      parent.appendChild(child)
    }
  }
}

export function replace(parent: Element, ...children: Child[]): void {
  parent.replaceChildren()
  append(parent, children)
}

/** 우리가 직접 쓴 고정 SVG 문자열만 넣는다. 서버 데이터를 넣지 않는다. */
export function svgFromMarkup(markup: string): SVGElement {
  const template = document.createElement('template')
  template.innerHTML = markup.trim()
  return template.content.firstElementChild as SVGElement
}

export function toast(message: string, ms = 3200): void {
  const node = h('div', { class: 'toast', role: 'status' }, message)
  document.body.appendChild(node)
  window.setTimeout(() => node.remove(), ms)
}
