// 감사 로그 (05_FRONTEND.md §5.8): 최신 50건
import { get } from '../lib/api'
import { dateTimeShort } from '../lib/format'
import { h, replace } from '../lib/dom'
import type { Cleanup } from '../lib/nav'
import { ACTOR_ROLE, AUDIT_TEXT } from '../lib/text'
import type { AuditItem } from '../lib/types'
import { messageOf, table } from './common'

export function mountAudit(content: HTMLElement): Cleanup {
  let closed = false
  const body = h('p', { class: 'soft' }, '불러오는 중이에요')
  replace(content, body)

  void get<AuditItem[]>('/api/admin/audit-logs')
    .then((items) => {
      if (closed) return
      replace(
        body,
        table(
          ['시각', '누가', '무엇을', '대상', '세부'],
          items.length === 0
            ? [h('tr', null, h('td', { colspan: 5, class: 'soft' }, '기록이 없어요'))]
            : items.map((item) =>
                h(
                  'tr',
                  { 'data-audit-id': item.audit_id },
                  h('td', { class: 'cell-num' }, dateTimeShort(item.created_at)),
                  h('td', null, item.actor_name ?? ACTOR_ROLE[item.actor_role] ?? item.actor_role),
                  h('td', null, AUDIT_TEXT[item.action_type] ?? item.action_type),
                  h('td', null, item.target_label ?? '-'),
                  h('td', { class: 'cell-flags' }, item.summary),
                ),
              ),
        ),
      )
    })
    .catch((error) => {
      if (!closed) replace(body, messageOf(error))
    })
  return () => {
    closed = true
  }
}
