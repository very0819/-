// 신청 관리 (05_FRONTEND.md §5.4). 거절 사유는 선택지 4개뿐이고 직접 입력은 없다(결정 16).
import { ApiError, get, post } from '../lib/api'
import { dateLabel, dateTimeShort, shortDate } from '../lib/format'
import { h, replace, toast } from '../lib/dom'
import type { Cleanup } from '../lib/nav'
import { ACTOR_ROLE, REJECT_REASONS, SERVICE_NAME, failedDateLines } from '../lib/text'
import type { ApproveResult, PendingRequest } from '../lib/types'
import { lockWhile, openPanel } from '../lib/ui'
import { messageOf, table } from './common'
import { reloadAdmin, subscribeAdmin } from './data'

const APPROVE_ERRORS: Record<string, string> = {
  REQUEST_EXPIRED: '날짜가 모두 지나 승인할 수 없어요',
  INELIGIBLE: '대상이 아니에요',
  INVALID_STATE_TRANSITION: '이미 처리된 신청이에요',
}

export function datesText(dates: string[]): string {
  if (dates.length === 0) return '-'
  if (dates.length <= 3) return dates.map(shortDate).join(', ')
  return `${shortDate(dates[0])} ~ ${shortDate(dates[dates.length - 1])} (${dates.length}일)`
}

export function mountRequests(content: HTMLElement): Cleanup {
  let items: PendingRequest[] | null = null
  let failed: string | null = null
  let closed = false
  let timer: number | null = null
  const body = h('div', null)

  async function load(): Promise<void> {
    try {
      const list = await get<PendingRequest[]>('/api/admin/support-requests', { status: 'PENDING' })
      if (closed) return
      items = list
      failed = null
    } catch (error) {
      if (closed) return
      failed = messageOf(error)
    }
    paint()
  }

  async function done(): Promise<void> {
    await reloadAdmin()
    await load()
  }

  function approve(item: PendingRequest, button: HTMLButtonElement): void {
    void lockWhile(button, async () => {
      try {
        const result = await post<ApproveResult>('/api/admin/supports/approve', {
          support_request_id: item.support_request_id,
        })
        toast(result.already ? '이미 승인됐어요' : '승인했어요')
        await done()
      } catch (error) {
        if (error instanceof ApiError && error.code === 'SCHEDULE_CONFLICT' && error.detail.failed_dates) {
          const panel = openPanel('승인하지 못했어요')
          panel.body.append(
            h('p', { class: 'strong' }, '아무것도 승인되지 않았어요. 날짜별 이유를 확인하세요'),
            h('ul', { class: 'result-list' }, failedDateLines(error.detail.failed_dates, dateLabel).map((line) => h('li', null, line))),
          )
          return
        }
        toast(messageOf(error, APPROVE_ERRORS))
      }
    })
  }

  function openReject(item: PendingRequest): void {
    const panel = openPanel('신청 거절')
    const notice = h('div', { class: 'notice notice--danger hidden', role: 'alert' })
    const radios = REJECT_REASONS.map((reason) => {
      const input = h('input', { type: 'radio', name: 'reject-reason', value: reason.code })
      return { input, node: h('label', { class: 'check' }, input, reason.label) }
    })
    const send = h('button', { class: 'btn btn--primary btn--block', type: 'button' }, '거절하기')
    send.addEventListener('click', () => {
      const chosen = radios.find((radio) => radio.input.checked)
      if (!chosen) {
        notice.classList.remove('hidden')
        notice.textContent = '거절 사유를 골라 주세요'
        return
      }
      void lockWhile(send, async () => {
        try {
          await post('/api/admin/supports/reject', {
            support_request_id: item.support_request_id,
            reason_code: chosen.input.value,
          })
          panel.close()
          toast('거절했어요')
          await done()
        } catch (error) {
          notice.classList.remove('hidden')
          notice.textContent = messageOf(error, { INVALID_STATE_TRANSITION: '이미 처리된 신청이에요' })
        }
      })
    })
    panel.body.append(
      h(
        'div',
        { class: 'panel-form' },
        h('p', null, `${item.masked_name} 님의 ${SERVICE_NAME[item.service_type]} 신청을 거절해요`),
        notice,
        h('div', { class: 'radio-list' }, radios.map((radio) => radio.node)),
        send,
      ),
    )
  }

  function paint(): void {
    if (!items) {
      replace(body, h('p', { class: 'soft' }, failed ?? '불러오는 중이에요'))
      return
    }
    replace(
      body,
      failed ? h('p', { class: 'notice notice--danger' }, failed) : null,
      table(
        ['가구', '종류', '신청 날짜', '처리 기준일', '접수 시각', '요청자', '확인할 점', ''],
        items.length === 0
          ? [h('tr', null, h('td', { colspan: 8, class: 'soft' }, '승인을 기다리는 신청이 없어요'))]
          : items.map((item) => {
              const yes = h('button', { class: 'btn btn--primary', type: 'button', 'data-approve': item.support_request_id }, '승인')
              const no = h('button', { class: 'btn btn--outline', type: 'button', 'data-reject': item.support_request_id }, '거절')
              yes.addEventListener('click', () => approve(item, yes))
              no.addEventListener('click', () => openReject(item))
              const unknown = item.warnings.some((warning) => warning.code === 'ELIGIBILITY_UNKNOWN')
              return h(
                'tr',
                { 'data-request-id': item.support_request_id },
                h('td', null, h('a', { href: `#/admin/household/${item.household_id}` }, item.masked_name)),
                h('td', null, SERVICE_NAME[item.service_type]),
                h('td', null, datesText(item.dates)),
                h('td', { class: 'cell-num' }, shortDate(item.first_due_date)),
                h('td', null, dateTimeShort(item.created_at)),
                h('td', null, ACTOR_ROLE[item.requester_role] ?? item.requester_role),
                h('td', null, unknown ? '요건 확인 필요' : '-'),
                h('td', { class: 'actions' }, yes, no),
              )
            }),
      ),
    )
  }

  replace(content, body)
  paint()
  void load()
  const off = subscribeAdmin(() => {
    if (timer !== null) window.clearTimeout(timer)
    timer = window.setTimeout(() => void load(), 300)
  })
  return () => {
    closed = true
    if (timer !== null) window.clearTimeout(timer)
    off()
  }
}
