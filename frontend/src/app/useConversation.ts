// The conversation with the backend: the AppState it sends back (study area, map/table/chart data,
// messages) and the actions that change it (ask, choose an area, clear, build the report).
// Every action sends one request, shows `busy` while it runs, and shows an error toast if it fails.
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { toast } from 'sonner'
import { api, errorMessage } from '../api'
import { useI18n } from '../i18n'
import type { AppState, RoutePoints, SiteCriterion } from '../types'

export type Busy = null | 'ask' | 'area' | 'route' | 'report' | 'site'

export function useConversation() {
  const { t, lang } = useI18n()
  const queryClient = useQueryClient()
  // The conversation this browser already has (if any), loaded once when the app opens
  const stateQuery = useQuery({ queryKey: ['state'], queryFn: api.state })
  const [busy, setBusy] = useState<Busy>(null)
  const [version, setVersion] = useState(0) // +1 whenever new results arrive (the map redraws its layers)

  /** Send one request; show `busy` while it runs and an error toast if it fails. */
  async function run(kind: Busy, request: () => Promise<AppState>): Promise<boolean> {
    setBusy(kind)
    try {
      const next = await request()
      queryClient.setQueryData(['state'], next)
      setVersion((v) => v + 1)
      return true
    } catch (error) {
      toast.error(errorMessage(error, t))
      return false
    } finally {
      setBusy(null)
    }
  }

  const state = stateQuery.data ?? null

  return {
    state,
    loading: stateQuery.isPending,
    loadError: stateQuery.error,
    reload: () => stateQuery.refetch(),
    busy,
    version,
    /** refresh = true works the answer out again instead of using a saved one. */
    ask: (question: string, refresh = false) => run('ask', () => api.ask(question, lang, refresh)),
    setLocality: (pcbsCode: string) => run('area', () => api.setLocality(pcbsCode)),
    setPoint: (lat: number, lon: number) => run('area', () => api.setPoint(lat, lon)),
    setPolygon: (geometry: object) => run('area', () => api.setPolygon(geometry)),
    setRadius: (radiusM: number) => run('area', () => api.setRadius(radiusM)),
    /** Remember the route's start (A) and end (B) set on the map (the study area does not change). */
    setRoutePoints: (points: RoutePoints) => run('route', () => api.setRoutePoints(points)),
    clear: () => run('area', api.clear),
    /** Site finder: rank the areas again with new weights (preset = the business type's own weights). */
    rerankSite: (weights: Record<SiteCriterion, number>, preset = false) =>
      run('site', () => api.siteRerank(weights, preset)),
    /** Build the one-page report; it needs a locality as the study area. */
    buildReport: async (): Promise<boolean> => {
      if (state?.study_area?.kind !== 'locality') {
        toast.error(t('chooseLocalityFirst'))
        return false
      }
      return run('report', () => api.buildReport(lang))
    },
  }
}

export type Conversation = ReturnType<typeof useConversation>
