// Turn the /api/status answer into simple levels for the status dot and the banner.
import { ApiError } from '../../api'
import type { SystemStatus } from '../../types'

/** One server or the database: "ok", "disabled" (switched off in mcp_servers.json) or "error: …". */
export type ServiceState = 'ok' | 'disabled' | 'error'

export function serviceState(value: string | undefined): ServiceState {
  if (value === 'ok') return 'ok'
  if (value === 'disabled') return 'disabled'
  return 'error'
}

/**
 * The whole system in one word:
 *  checking – first check not finished · ok – everything runs · degraded – a data source is off
 *  down – the backend or the database cannot be reached (nothing useful works)
 */
export type StatusLevel = 'checking' | 'ok' | 'degraded' | 'down'

export function statusLevel(data: SystemStatus | undefined, error: unknown): StatusLevel {
  if (error instanceof ApiError && ['offline', 'timeout', 'unavailable', 'server'].includes(error.kind)) {
    return 'down'
  }
  if (!data) return 'checking'
  if (serviceState(data.database) !== 'ok') return 'down'
  const servers = Object.values(data.servers)
  return servers.every((s) => serviceState(s) === 'ok') ? 'ok' : 'degraded'
}

/** Tailwind classes for the dot of each level and state. */
export const LEVEL_DOT: Record<StatusLevel, string> = {
  checking: 'bg-muted-foreground/40',
  ok: 'bg-status-ok',
  degraded: 'bg-status-warn',
  down: 'bg-status-down',
}

export const STATE_DOT: Record<ServiceState, string> = {
  ok: 'bg-status-ok',
  disabled: 'bg-muted-foreground/50',
  error: 'bg-status-down',
}
