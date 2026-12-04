// Data that is READ from the backend, with TanStack Query: it caches each result, retries on
// failure and gives every component the same { data, isPending, error } state.
// (The conversation itself is in app/useConversation.ts.)
import { useQuery } from '@tanstack/react-query'
import { api } from '.'

const STATUS_EVERY_MS = 30_000

/** Localities, facility types, sample-data flag (fixed while the server runs). */
export function useMeta() {
  return useQuery({ queryKey: ['meta'], queryFn: api.meta, staleTime: Infinity })
}

/** MCP servers, database and models, checked again every 30 seconds. */
export function useStatus() {
  return useQuery({
    queryKey: ['status'],
    queryFn: api.status,
    refetchInterval: STATUS_EVERY_MS,
    retry: 1,
  })
}
