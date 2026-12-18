// 식사처 (05_FRONTEND.md §4.4, 06_DESIGN.md §5.3).
// 처음 화면은 홈의 recommended_places. 지도 검색 API는 사용자가 종류를 고르거나 "찾기"를 누를 때만 부른다.
import { ApiError, get } from '../lib/api'
import { distanceText } from '../lib/format'
import { h, replace } from '../lib/dom'
import { go } from '../lib/nav'
import type { Cleanup } from '../lib/nav'
import { getUser } from '../lib/session'
import { errorText } from '../lib/text'
import type { Home, Place, PlacesResult } from '../lib/types'
import { bowl, icon, lockWhile } from '../lib/ui'
import { buildAppShell } from './shell'

const CATEGORY_NAME: Record<string, string> = {
  FREE_MEAL: '무료급식소',
  MEAL_CARD: '아동급식카드',
  SHARING_SHOP: '나눔가게',
}

const FILTERS: Array<{ id: string | null; label: string }> = [
  { id: null, label: '전체' },
  { id: 'FREE_MEAL', label: '무료급식소' },
  { id: 'MEAL_CARD', label: '아동급식카드' },
  { id: 'SHARING_SHOP', label: '나눔가게' },
]

const DEFAULT_RADIUS = 1000
const WIDE_RADIUS = 5000

/** 간단 지도: 기준 좌표를 가운데에 두고 거리에 맞춰 핀을 놓는다(외부 지도 스크립트 없음). */
function simpleMap(home: Home, places: Place[], radius: number): HTMLElement {
  const map = h('div', { class: 'map', role: 'img', 'aria-label': `${home.dong_name} 기준 식사처 위치` })
  const center = h('span', { class: 'map__pin map__pin--center' }, icon('pin'))
  center.style.left = '50%'
  center.style.top = '50%'
  map.appendChild(center)
  const cosLat = Math.cos((home.lat * Math.PI) / 180)
  for (const place of places) {
    const dx = (place.lng - home.lng) * cosLat * 111320
    const dy = (place.lat - home.lat) * 110540
    const left = Math.min(95, Math.max(5, 50 + (dx / radius) * 45))
    const top = Math.min(95, Math.max(8, 50 - (dy / radius) * 45))
    const pin = h('span', { class: 'map__pin', title: place.place_name }, icon('pin'))
    pin.style.left = `${left}%`
    pin.style.top = `${top}%`
    map.appendChild(pin)
  }
  map.appendChild(h('span', { class: 'map__label' }, `${home.dong_name} 주민센터`))
  return map
}

function placeRow(place: Place): HTMLElement {
  const hours = place.operating_hours ? `, ${place.operating_hours}` : ''
  return h(
    'li',
    null,
    h(
      'div',
      { class: 'rows__main' },
      h(
        'h3',
        null,
        place.place_name,
        place.is_virtual ? [' ', h('span', { class: 'badge' }, '시연용')] : null,
      ),
      h('p', { class: 'small soft' }, CATEGORY_NAME[place.category] ?? place.category),
      h('p', null, `${distanceText(place.distance_m)}${hours}`),
      place.today_menu ? h('p', null, `오늘 메뉴: ${place.today_menu}`) : null,
      h('p', { class: 'soft' }, place.address),
    ),
    place.phone && !place.is_virtual
      ? h('a', { class: 'btn btn--outline', href: `tel:${place.phone}`, 'aria-label': `${place.place_name}에 전화` }, '전화')
      : null,
  )
}

export function mountPlaces(root: HTMLElement): Cleanup {
  const user = getUser('app')
  const householdId = user?.household_id ?? 0
  const shell = buildAppShell(root, 'places')
  let home: Home | null = null
  let places: Place[] = []
  let message: string | null = null
  let category: string | null = null
  let radius = DEFAULT_RADIUS
  let searched = false
  let busy = false
  let closed = false

  async function search(nextCategory: string | null, nextRadius: number): Promise<void> {
    if (!home || busy) return
    busy = true
    category = nextCategory
    radius = nextRadius
    try {
      const result = await get<PlacesResult>('/api/app/places', {
        lat: home.lat,
        lng: home.lng,
        radius: nextRadius,
        category: nextCategory ?? undefined,
      })
      if (closed) return
      places = result.places
      message = result.message
      searched = true
    } catch (error) {
      if (closed) return
      places = []
      message = errorText(error instanceof ApiError ? error.code : undefined)
      searched = true
    } finally {
      busy = false
    }
    render()
  }

  function render(): void {
    if (!home) return
    const chips = FILTERS.map((filter) => {
      const active = filter.id === category
      const chip = h(
        'button',
        { class: `chip${active ? ' chip--active' : ''}`, type: 'button', 'aria-pressed': String(active), 'data-category': filter.id ?? 'ALL' },
        filter.label,
      )
      chip.addEventListener('click', () => void search(filter.id, DEFAULT_RADIUS))
      return chip
    })
    const find = h('button', { class: 'btn btn--primary btn--block', type: 'button' }, '찾기')
    find.addEventListener('click', () => void lockWhile(find, () => search(category, DEFAULT_RADIUS)))

    let body: HTMLElement
    if (places.length === 0 && searched) {
      const children: Array<HTMLElement | null> = [
        bowl('empty', '빈 그릇'),
        h('p', null, message ?? '주변 1km에 등록된 식사처가 없어요'),
      ]
      if (radius < WIDE_RADIUS) {
        const wide = h('button', { class: 'btn btn--primary', type: 'button' }, '5km까지 넓혀서 찾기')
        wide.addEventListener('click', () => void search(category, WIDE_RADIUS))
        children.push(wide)
      }
      body = h('div', { class: 'empty-state' }, children)
    } else {
      body = h('ul', { class: 'rows band' }, places.map(placeRow))
    }

    replace(
      shell.content,
      h(
        'section',
        { class: 'band' },
        h('h1', null, '식사처'),
        h('div', { class: 'chips', role: 'group', 'aria-label': '식사처 종류' }, chips),
        h('p', { class: 'small soft' }, `${home.dong_name} 주민센터 기준 거리예요`),
        find,
      ),
      simpleMap(home, places, radius),
      body,
    )
  }

  async function load(): Promise<void> {
    try {
      home = await get<Home>(`/api/app/home/${householdId}`)
      if (closed) return
      places = home.recommended_places
      render()
    } catch (error) {
      if (closed) return
      replace(
        shell.content,
        h(
          'section',
          { class: 'band' },
          h('p', null, errorText(error instanceof ApiError ? error.code : undefined)),
          h('button', { class: 'btn btn--primary btn--block', type: 'button', onclick: () => go('#/places') }, '다시 불러오기'),
        ),
      )
    }
  }

  void load()
  return () => {
    closed = true
    shell.dispose()
  }
}
