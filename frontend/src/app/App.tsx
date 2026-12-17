// The app shell: top bar, the "server unreachable" banner, and the current page.
// The Report and Documents pages are loaded only when opened (React.lazy), so the first
// download is smaller.
import { lazy, Suspense, useState } from 'react'
import { Skeleton } from '@/components/ui/skeleton'
import { useMeta } from '../api/queries'
import ErrorBoundary from '../features/system/ErrorBoundary'
import OfflineBanner from '../features/system/OfflineBanner'
import { useI18n } from '../i18n'
import AssistantPage from './AssistantPage'
import TopBar from './TopBar'
import { useConversation } from './useConversation'
import { useHashPage } from './useHashPage'

const ReportPage = lazy(() => import('../components/ReportPage'))
const DocumentsPage = lazy(() => import('../components/DocumentsPage'))
const AssociationsPage = lazy(() => import('../features/associations/AssociationsPage'))

export default function App() {
  const { t } = useI18n()
  const [page, goTo] = useHashPage()
  const meta = useMeta()
  const conversation = useConversation()
  const state = conversation.state
  // which answer's report the Report page shows (null = the locality report from the sidebar button)
  const [answerId, setAnswerId] = useState<number | null>(null)

  /** "Skip to the main content" link for keyboard users (moves focus without changing the #page) */
  function skipToContent(event: React.MouseEvent) {
    event.preventDefault()
    document.getElementById('main')?.focus()
  }

  return (
    <div className="flex h-dvh flex-col">
      <a href="#main" onClick={skipToContent}
         className="sr-only z-50 rounded-md bg-primary px-3 py-2 text-primary-foreground focus:not-sr-only focus:absolute
                    focus:start-3 focus:top-3">
        {t('skipToContent')}
      </a>
      <TopBar page={page} studyArea={state?.study_area ?? null} sampleData={meta.data?.sample_data ?? false} />
      <OfflineBanner />

      <main id="main" tabIndex={-1} className="min-h-0 flex-1 overflow-y-auto outline-none">
        <ErrorBoundary region key={page}>
          {page === 'assistant' && (
            <AssistantPage conversation={conversation} meta={meta.data} onShowReport={(id) => { setAnswerId(id); goTo('report') }} />
          )}
          <Suspense fallback={<PageSkeleton />}>
            {page === 'associations' && (
              <AssociationsPage key={JSON.stringify(state?.study_area?.geometry)} area={state?.study_area ?? null}
                                initialResult={JSON.stringify(state?.view.association?.study_area.geometry) === JSON.stringify(state?.study_area?.geometry)
                                  ? state?.view.association : undefined}
                                onChooseArea={() => goTo('assistant')} />
            )}
            {page === 'report' && state && (
              <div className="legacy p-4">
                <ReportPage hasReport={state.has_report} answerId={answerId} version={conversation.version}
                            building={conversation.busy === 'report'} />
              </div>
            )}
            {page === 'documents' && (
              <div className="legacy p-4"><DocumentsPage /></div>
            )}
          </Suspense>
        </ErrorBoundary>
      </main>
    </div>
  )
}

function PageSkeleton() {
  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-4 p-6" aria-busy="true">
      <Skeleton className="h-8 w-1/3" />
      <Skeleton className="h-40 w-full" />
      <Skeleton className="h-64 w-full" />
    </div>
  )
}
