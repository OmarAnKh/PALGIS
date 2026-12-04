// If a part of the page crashes while drawing, show a short message instead of a white screen.
//   <ErrorBoundary>          whole page: message + "Reload the page"
//   <ErrorBoundary region>   one region (map, chat, results): message + "Try again"; the rest keeps working
// React needs a class component for this. The texts come from the i18n context (contextType).
import { Component, type ReactNode } from 'react'
import { RotateCw, TriangleExclamationPoint } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { I18nContext, type I18n } from '../../i18n'

interface Props {
  children: ReactNode
  region?: boolean
}

export default class ErrorBoundary extends Component<Props, { error: Error | null }> {
  static contextType = I18nContext
  declare context: I18n
  state = { error: null as Error | null }

  static getDerivedStateFromError(error: Error) {
    return { error }
  }

  render() {
    const { error } = this.state
    if (!error) return this.props.children
    const { t } = this.context
    const region = this.props.region
    return (
      <div role="alert"
           className={region
             ? 'm-3 flex flex-col items-start gap-2 rounded-lg border border-destructive/30 bg-card p-4 text-sm'
             : 'mx-auto my-16 flex max-w-xl flex-col items-start gap-3 rounded-xl border border-destructive/30 bg-card p-6'}>
        <p className="flex items-center gap-2 font-semibold">
          <TriangleExclamationPoint className="size-5 text-destructive" aria-hidden />
          {region ? t('regionErrorTitle') : t('crashTitle')}
        </p>
        <pre dir="ltr" className="max-w-full overflow-x-auto text-xs whitespace-pre-wrap text-muted-foreground">
          {error.message}
        </pre>
        {region
          ? <Button variant="outline" size="sm" onClick={() => this.setState({ error: null })}>
              <RotateCw aria-hidden /> {t('retry')}
            </Button>
          : <Button onClick={() => window.location.reload()}>
              <RotateCw aria-hidden /> {t('crashReload')}
            </Button>}
      </div>
    )
  }
}
