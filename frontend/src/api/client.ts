// The one function that talks to the backend (FastAPI on /api).
// Every request carries X-Session-Id, a random id this browser keeps, so each browser has its own
// conversation (study area, results, messages). A failed request throws an ApiError with a `kind`,
// so the app can show a clear message in the current language (see errorMessage).
import type { Translate } from '../i18n'

const SESSION_KEY = 'palgis-session-id'
const DEFAULT_TIMEOUT_MS = 30_000

/** This browser's random id (made once and kept in localStorage). */
export function sessionId(): string {
  let id = localStorage.getItem(SESSION_KEY)
  if (!id) {
    // crypto.randomUUID only exists on https or localhost, so build the id from random numbers
    const bytes = crypto.getRandomValues(new Uint8Array(16))
    id = Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')
    localStorage.setItem(SESSION_KEY, id)
  }
  return id
}

export type ApiErrorKind =
  | 'offline'      // no answer at all (server down, no network)
  | 'timeout'      // no answer within the time limit
  | 'stopped'      // the user pressed Stop
  | 'rate_limit'   // 429
  | 'unavailable'  // 503: database or an MCP server is down
  | 'not_found'    // 404
  | 'bad_request'  // other 4xx
  | 'server'       // 5xx

export class ApiError extends Error {
  kind: ApiErrorKind
  status: number    // HTTP status (0 when there was no answer)
  detail: string    // the backend's message, if it sent one

  constructor(kind: ApiErrorKind, status = 0, detail = '') {
    super(detail || kind)
    this.name = 'ApiError'
    this.kind = kind
    this.status = status
    this.detail = detail
  }
}

function kindOfStatus(status: number): ApiErrorKind {
  if (status === 429) return 'rate_limit'
  if (status === 503) return 'unavailable'
  if (status === 404) return 'not_found'
  return status < 500 ? 'bad_request' : 'server'
}

export interface CallOptions {
  body?: unknown
  signal?: AbortSignal      // to stop the request (Stop button, or React Query cancelling)
  timeoutMs?: number
}

export async function call<T>(method: 'GET' | 'POST', path: string, options: CallOptions = {}): Promise<T> {
  const timeout = AbortSignal.timeout(options.timeoutMs ?? DEFAULT_TIMEOUT_MS)
  const signal = options.signal ? AbortSignal.any([options.signal, timeout]) : timeout
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: { 'Content-Type': 'application/json', 'X-Session-Id': sessionId() },
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      signal,
    })
  } catch (error) {
    // fetch fails without an answer: we stopped it, it timed out, or the server is unreachable
    if (timeout.aborted) throw new ApiError('timeout')
    if (options.signal?.aborted) throw new ApiError('stopped')
    throw new ApiError('offline', 0, error instanceof Error ? error.message : String(error))
  }

  if (!response.ok) {
    let detail = response.statusText
    try {
      const data = await response.json()
      if (typeof data.detail === 'string') detail = data.detail
    } catch {
      /* not JSON: keep the status text */
    }
    throw new ApiError(kindOfStatus(response.status), response.status, detail)
  }
  const isJson = response.headers.get('content-type')?.includes('application/json')
  return (isJson ? response.json() : response.text()) as Promise<T>
}

/** A message for any error, in the current language. */
export function errorMessage(error: unknown, t: Translate): string {
  if (!(error instanceof ApiError)) return t('errorServer', { detail: String(error) })
  switch (error.kind) {
    case 'offline': return t('errorOffline')
    case 'timeout': return t('errorTimeout')
    case 'stopped': return t('errorStopped')
    case 'rate_limit': return t('errorRateLimit')
    case 'unavailable': return t('errorUnavailable', { detail: error.detail })
    default: return t('errorServer', { detail: error.detail || String(error.status) })
  }
}
