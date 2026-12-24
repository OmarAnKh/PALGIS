// Every backend endpoint the app uses, as one typed function each (see backend/main.py).
import type { AppState, DocumentInfo, Lang, Meta, RoutePoints, SiteCriterion, SystemStatus } from '../types'
import { call } from './client'
import type { AssociationOptions, AssociationResult, Category } from '../features/associations/types'

export { ApiError, errorMessage, sessionId } from './client'

// The agent may take up to 180 s (agent.ask timeout), so asking waits a little longer than that.
const ANSWER_TIMEOUT_MS = 200_000
// Writing an answer report with AI: two model attempts, plus waiting for Groq's per-minute token limit
const REPORT_TIMEOUT_MS = 180_000

export const api = {
  associationCategories: () => call<{ categories: Category[] }>('GET', '/associations/categories'),
  analyzeAssociations: (body: AssociationOptions, signal?: AbortSignal) =>
    call<AssociationResult>('POST', '/associations/analyze', { body, signal, timeoutMs: 60_000 }),
  meta: () => call<Meta>('GET', '/meta'),
  status: () => call<SystemStatus>('GET', '/status', { timeoutMs: 10_000 }),
  state: () => call<AppState>('GET', '/state'),
  // refresh = «إعادة الحساب»: work the answer out again instead of giving the saved one
  ask: (question: string, language: Lang, refresh = false, signal?: AbortSignal) =>
    call<AppState>('POST', '/ask', { body: { question, language, refresh }, signal, timeoutMs: ANSWER_TIMEOUT_MS }),
  setLocality: (pcbs_code: string) => call<AppState>('POST', '/area/locality', { body: { pcbs_code } }),
  setPoint: (lat: number, lon: number) => call<AppState>('POST', '/area/point', { body: { lat, lon } }),
  setPolygon: (geometry: object) => call<AppState>('POST', '/area/polygon', { body: { geometry } }),
  setRadius: (radius_m: number) => call<AppState>('POST', '/area/radius', { body: { radius_m } }),
  setRoutePoints: (points: RoutePoints) =>
    call<AppState>('POST', '/route/points', { body: { start: points.start ?? null, end: points.end ?? null } }),
  clear: () => call<AppState>('POST', '/clear'),
  // site finder: rank the last result again with new weights (no LLM; preset = back to the preset weights)
  siteRerank: (weights: Record<SiteCriterion, number>, preset = false) =>
    call<AppState>('POST', '/site/rerank', { body: { weights, preset } }),
  buildReport: (language: Lang) =>
    call<AppState>('POST', '/report', { body: { language }, timeoutMs: ANSWER_TIMEOUT_MS }),
  reportHtml: (lang: Lang) => call<string>('GET', `/report?lang=${lang}`),
  // the AI writes the report text the first time (backend/ai_report.py): this can take up to a minute or two
  answerReportHtml: (id: number, lang: Lang, refresh = false) =>
    call<string>('GET', `/report/answer/${id}?lang=${lang}&refresh=${refresh}`, { timeoutMs: REPORT_TIMEOUT_MS }),
  documents: () => call<{ documents: DocumentInfo[]; index_report: Record<string, string>[] }>('GET', '/documents'),
  passage: (docId: string, page: number) =>
    call<{ text?: string; status: string }>('GET', `/passage?doc_id=${encodeURIComponent(docId)}&page=${page}`),
}
