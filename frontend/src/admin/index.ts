// 관제 웹 진입점. path는 해시에서 '#'를 뺀 값이다(예: '/admin/household/3').
import type { Cleanup } from '../lib/nav'
import { mountAudit } from './audit'
import { mountDashboard } from './dashboard'
import { mountHousehold } from './household'
import { mountInstitutions } from './institutions'
import { mountMealChecks } from './mealchecks'
import { mountRequests } from './requests'
import { mountAdminShell } from './shell'
import type { MenuId } from './shell'
import { mountStatus } from './status'

export function mountAdmin(root: HTMLElement, path: string): Cleanup {
  const clean = path.replace(/\/+$/, '')
  const household = /^\/admin\/household(?:\/(\d+))?$/.exec(clean)
  let menu: MenuId = 'dashboard'
  if (household) menu = 'household'
  else if (clean === '/admin/requests') menu = 'requests'
  else if (clean === '/admin/meal-checks') menu = 'meal-checks'
  else if (clean === '/admin/institutions') menu = 'institutions'
  else if (clean === '/admin/status') menu = 'status'
  else if (clean === '/admin/audit') menu = 'audit'

  const shell = mountAdminShell(root, menu)
  let leave: Cleanup
  switch (menu) {
    case 'household':
      leave = mountHousehold(shell.content, household && household[1] ? Number(household[1]) : null)
      break
    case 'requests':
      leave = mountRequests(shell.content)
      break
    case 'meal-checks':
      leave = mountMealChecks(shell.content)
      break
    case 'institutions':
      leave = mountInstitutions(shell.content)
      break
    case 'status':
      leave = mountStatus(shell.content)
      break
    case 'audit':
      leave = mountAudit(shell.content)
      break
    default:
      leave = mountDashboard(shell.content)
  }
  return () => {
    leave()
    shell.dispose()
  }
}
