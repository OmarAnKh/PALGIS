// Start the React app. The providers give every component:
//   QueryClientProvider – cached server data (api/queries.ts)
//   I18nProvider        – the language (Arabic/English) and t() for texts
//   DirectionProvider   – right-to-left keyboard behaviour for the Radix components (tabs, sliders…)
//   TooltipProvider     – tooltips;  Toaster – short messages in a corner
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { Direction } from 'radix-ui'
import 'leaflet/dist/leaflet.css'
import '@geoman-io/leaflet-geoman-free/dist/leaflet-geoman.css'
import './index.css'
import './legacy.css'
import App from './app/App'
import ErrorBoundary from './features/system/ErrorBoundary'
import { I18nProvider, useI18n } from './i18n'
import { Toaster } from '@/components/ui/sonner'
import { TooltipProvider } from '@/components/ui/tooltip'

const queryClient = new QueryClient({
  defaultOptions: {
    // The conversation only changes through our own requests, so don't re-read it when the
    // browser tab gets focus again; retry a failed read twice before showing an error.
    queries: { refetchOnWindowFocus: false, retry: 2 },
  },
})

/** Providers that need the current language. */
function LanguageAwareProviders({ children }: { children: React.ReactNode }) {
  const { dir } = useI18n()
  return (
    <Direction.DirectionProvider dir={dir}>
      <TooltipProvider delayDuration={300}>
        {children}
        {/* toasts on the end side, over the map, away from the chat */}
        <Toaster dir={dir} position={dir === 'rtl' ? 'bottom-left' : 'bottom-right'} richColors closeButton />
      </TooltipProvider>
    </Direction.DirectionProvider>
  )
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <I18nProvider>
        <ErrorBoundary>
          <LanguageAwareProviders>
            <App />
          </LanguageAwareProviders>
        </ErrorBoundary>
      </I18nProvider>
    </QueryClientProvider>
  </StrictMode>,
)
