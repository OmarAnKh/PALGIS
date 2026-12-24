// The Assistant page: chat, map and results.
// PHASE 2: it still shows the OLD components (sidebar, chat, map, tables) inside the new shell,
// so the app keeps working. Phases 3 and 4 replace them with the new chat, map and results drawer.
import { useState } from 'react'
import { ServerCrash, RotateCw } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { errorMessage } from '../api'
import Chat from '../components/Chat'
import DataPanel from '../components/DataPanel'
import MapView from '../components/MapView'
import Sidebar from '../components/Sidebar'
import EmptyState from '../features/system/EmptyState'
import ErrorBoundary from '../features/system/ErrorBoundary'
import { useI18n } from '../i18n'
import { FACILITY_TYPES, type FacilityType, type Meta } from '../types'
import type { Conversation } from './useConversation'

interface Props {
  conversation: Conversation
  meta: Meta | undefined
  onShowReport: (answerId: number | null) => void
}

export default function AssistantPage({ conversation, meta, onShowReport }: Props) {
  const { t } = useI18n()
  const [shownTypes, setShownTypes] = useState<FacilityType[]>(FACILITY_TYPES)
  const { state, busy, version } = conversation

  if (conversation.loading) return <AssistantSkeleton />
  if (!state) {
    return (
      <EmptyState icon={ServerCrash} tone="error" title={t('offlineTitle')}
                  action={<Button onClick={conversation.reload}><RotateCw aria-hidden /> {t('retry')}</Button>}>
        {errorMessage(conversation.loadError, t)}
      </EmptyState>
    )
  }

  return (
    <div className="legacy">
      <div className="body">
        <Sidebar
          meta={meta ?? null}
          state={state}
          busy={busy}
          shownTypes={shownTypes}
          onShownTypes={setShownTypes}
          onLocality={conversation.setLocality}
          onRadius={conversation.setRadius}
          onReport={async () => { if (await conversation.buildReport()) onShowReport(null) }}
          onClear={conversation.clear}
        />
        <div className="main">
          <div className="assistant-page">
            <ErrorBoundary region>
              <Chat
                messages={state.messages}
                studyArea={state.study_area}
                busy={busy === 'ask'}
                onAsk={conversation.ask}
                onShowReport={onShowReport}
              />
            </ErrorBoundary>
            <section className="map-column">
              <ErrorBoundary region>
                <MapView
                  studyArea={state.study_area}
                  layers={state.view.layers ?? []}
                  shownTypes={shownTypes}
                  version={version}
                  busy={busy === 'area'}
                  onPoint={conversation.setPoint}
                  onPolygon={conversation.setPolygon}
                  routePoints={state.route_points ?? {}}
                  onRoutePoints={conversation.setRoutePoints}
                  onAskRoute={() => conversation.ask(t('routeQuestion'))}
                  asking={busy === 'ask'}
                />
              </ErrorBoundary>
              <ErrorBoundary region>
                <DataPanel view={state.view} localities={meta?.localities ?? []} siteBusy={busy === 'site'}
                           onRerankSite={conversation.rerankSite} />
              </ErrorBoundary>
            </section>
          </div>
        </div>
      </div>
    </div>
  )
}

/** Grey placeholder shapes while the conversation loads (chat on the start side, map on the end side). */
function AssistantSkeleton() {
  return (
    <div className="flex h-full gap-4 p-4" aria-busy="true">
      <div className="flex w-full flex-col gap-3 md:w-[400px] md:shrink-0">
        <Skeleton className="h-10 w-2/3" />
        <Skeleton className="h-24 w-full" />
        <Skeleton className="h-24 w-5/6" />
        <Skeleton className="mt-auto h-14 w-full" />
      </div>
      <Skeleton className="hidden h-full flex-1 md:block" />
    </div>
  )
}
