// Every backend endpoint the app uses, as one typed function each (see backend/main.py).
import type { AppState, DocumentInfo, Lang, Meta, RoutePoints, SystemStatus } from '../types'
import { call } from './client'

export { ApiError, errorMessage, sessionId } from './client'

// The agent may take up to 180 s (agent.ask timeout), so asking waits a little longer than that.
const ANSWER_TIMEOUT_MS = 200_000

export const api = {
  meta: () => call<Meta>('GET', '/meta'),
  status: () => call<SystemStatus>('GET', '/status', { timeoutMs: 10_000 }),
  state: () => call<AppState>('GET', '/state'),
  ask: (question: string, language: Lang, signal?: AbortSignal) =>
    call<AppState>('POST', '/ask', { body: { question, language }, signal, timeoutMs: ANSWER_TIMEOUT_MS }),
  setLocality: (pcbs_code: string) => call<AppState>('POST', '/area/locality', { body: { pcbs_code } }),
  setPoint: (lat: number, lon: number) => call<AppState>('POST', '/area/point', { body: { lat, lon } }),
  setPolygon: (geometry: object) => call<AppState>('POST', '/area/polygon', { body: { geometry } }),
  setRadius: (radius_m: number) => call<AppState>('POST', '/area/radius', { body: { radius_m } }),
  setRoutePoints: (points: RoutePoints) =>
    call<AppState>('POST', '/route/points', { body: { start: points.start ?? null, end: points.end ?? null } }),
  clear: () => call<AppState>('POST', '/clear'),
  buildReport: (language: Lang) =>
    call<AppState>('POST', '/report', { body: { language }, timeoutMs: ANSWER_TIMEOUT_MS }),
  reportHtml: (lang: Lang) => call<string>('GET', `/report?lang=${lang}`),
  answerReportHtml: (id: number, lang: Lang) => call<string>('GET', `/report/answer/${id}?lang=${lang}`),
  documents: () => call<{ documents: DocumentInfo[]; index_report: Record<string, string>[] }>('GET', '/documents'),
  passage: (docId: string, page: number) =>
    call<{ text?: string; status: string }>('GET', `/passage?doc_id=${encodeURIComponent(docId)}&page=${page}`),
}
