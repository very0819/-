// 기관·링크 (05_FRONTEND.md §5.6). 링크 주소는 만든 직후 한 번만 보여 준다(다시 보여 줄 수 없다).
import { get, post } from '../lib/api'
import { daysText, timeHM } from '../lib/format'
import { h, replace, toast } from '../lib/dom'
import type { Cleanup } from '../lib/nav'
import { MEAL_NAME, SERVICE_NAME, infoBadge } from '../lib/text'
import type { Institution } from '../lib/types'
import { lockWhile } from '../lib/ui'
import { messageOf, table } from './common'

interface IssuedLink {
  institution_id: number
  kind: 'DISPLAY' | 'MANAGE'
  token: string
  page_path: string
}

function badged(text: string, status: string): HTMLElement {
  const badge = infoBadge(status)
  return h('span', null, text, badge ? [' ', h('span', { class: 'badge' }, badge)] : null)
}

export function mountInstitutions(content: HTMLElement): Cleanup {
  let items: Institution[] | null = null
  let failed: string | null = null
  let closed = false
  const issued = new Map<number, Partial<Record<'DISPLAY' | 'MANAGE', string>>>()
  const body = h('div', null)

  async function load(): Promise<void> {
    try {
      const list = await get<Institution[]>('/api/admin/institutions')
      if (closed) return
      items = list
      failed = null
    } catch (error) {
      if (closed) return
      failed = messageOf(error)
    }
    paint()
  }

  function makeLink(item: Institution, kind: 'DISPLAY' | 'MANAGE', button: HTMLButtonElement): void {
    void lockWhile(button, async () => {
      try {
        const result = await post<IssuedLink>(`/api/admin/institutions/${item.institution_id}/links`, { kind })
        const urls = issued.get(item.institution_id) ?? {}
        urls[kind] = `${window.location.origin}${result.page_path}`
        issued.set(item.institution_id, urls)
        await load()
      } catch (error) {
        toast(messageOf(error))
      }
    })
  }

  function linkBox(item: Institution): HTMLElement | null {
    const urls = issued.get(item.institution_id)
    if (!urls) return null
    const entries = (['DISPLAY', 'MANAGE'] as const).filter((kind) => urls[kind])
    if (entries.length === 0) return null
    return h(
      'div',
      { class: 'stack' },
      entries.map((kind) => {
        const url = urls[kind]!
        return h(
          'div',
          { class: 'url-box', 'data-link-kind': kind },
          h('p', { class: 'strong' }, kind === 'DISPLAY' ? '출석 번호 화면 주소' : '정원 입력 화면 주소'),
          h('p', null, url),
          h(
            'div',
            { class: 'btn-row' },
            h(
              'button',
              {
                class: 'btn btn--outline',
                type: 'button',
                onclick: () => {
                  void navigator.clipboard?.writeText(url).then(() => toast('복사했어요')).catch(() => toast('복사하지 못했어요'))
                },
              },
              '복사',
            ),
            h('a', { class: 'btn btn--outline', href: url, target: '_blank', rel: 'noopener' }, '열어 보기'),
          ),
          h('p', { class: 'small soft' }, '이 주소는 지금 한 번만 보여요. 다시 만들면 이전 주소는 열리지 않아요'),
        )
      }),
    )
  }

  function linkButtons(item: Institution): HTMLElement | null {
    if (item.service_type !== 'FREE_MEAL') return null
    const links = item.links
    const display = h(
      'button',
      { class: 'btn btn--outline', type: 'button', 'data-link': 'DISPLAY' },
      links?.display_issued ? '출석 번호 주소 다시 만들기' : '출석 번호 주소 만들기',
    )
    const manage = h(
      'button',
      { class: 'btn btn--outline', type: 'button', 'data-link': 'MANAGE' },
      links?.manage_issued ? '정원 입력 주소 다시 만들기' : '정원 입력 주소 만들기',
    )
    display.addEventListener('click', () => makeLink(item, 'DISPLAY', display))
    manage.addEventListener('click', () => makeLink(item, 'MANAGE', manage))
    return h(
      'div',
      { class: 'stack' },
      h(
        'p',
        { class: 'small soft' },
        `출석 번호 ${links?.display_issued ? '발급됨' : '미발급'}, 정원 입력 ${links?.manage_issued ? '발급됨' : '미발급'}`,
      ),
      display,
      manage,
    )
  }

  function paint(): void {
    if (!items) {
      replace(body, h('p', { class: 'soft' }, failed ?? '불러오는 중이에요'))
      return
    }
    const rows: HTMLElement[] = []
    for (const item of items) {
      rows.push(
        h(
          'tr',
          { 'data-institution-id': item.institution_id },
          h(
            'td',
            null,
            h('strong', null, item.name),
            item.is_virtual ? [' ', h('span', { class: 'badge' }, '시연용')] : null,
            h('div', { class: 'small soft' }, item.address),
          ),
          h('td', null, SERVICE_NAME[item.service_type]),
          h('td', null, MEAL_NAME[item.meal_slot]),
          h('td', null, badged(daysText(item.operating_days) || '-', item.info.operating_days)),
          h(
            'td',
            null,
            badged(item.meal_start && item.meal_end ? `${timeHM(item.meal_start)}~${timeHM(item.meal_end)}` : '-', item.info.meal_window),
          ),
          h(
            'td',
            null,
            badged(item.capacity_per_slot === null ? '정원 정보 없음' : `${item.capacity_per_slot}명`, item.info.capacity),
          ),
          h('td', null, linkButtons(item)),
        ),
      )
      const box = linkBox(item)
      if (box) rows.push(h('tr', { class: 'link-row' }, h('td', { colspan: 7 }, box)))
    }
    replace(
      body,
      failed ? h('p', { class: 'notice notice--danger' }, failed) : null,
      table(['기관', '종류', '끼니', '운영 요일', '배식 시간', '정원', '링크'], rows),
    )
  }

  replace(content, body)
  paint()
  void load()
  return () => {
    closed = true
  }
}
