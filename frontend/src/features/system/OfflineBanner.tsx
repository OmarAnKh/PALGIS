// A banner under the top bar when the backend cannot be reached, or when the PostGIS database
// is down (503). It uses the same 30-second status check as the status dot, and has a retry button.
import { Database, RotateCw, WifiOff } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { useStatus } from '../../api/queries'
import { useI18n } from '../../i18n'
import { serviceState } from './status'

export default function OfflineBanner() {
  const { t } = useI18n()
  const status = useStatus()
  const backendDown = status.isError
  const databaseDown = !!status.data && serviceState(status.data.database) !== 'ok'
  if (!backendDown && !databaseDown) return null

  const Icon = backendDown ? WifiOff : Database
  return (
    <div role="alert" className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-destructive/30
                                 bg-destructive/8 px-4 py-2 text-sm">
      <Icon className="size-4 shrink-0 text-destructive" aria-hidden />
      <span className="font-semibold text-destructive">
        {backendDown ? t('offlineTitle') : t('databaseDownTitle')}
      </span>
      <span className="text-foreground/80">{backendDown ? t('offlineBody') : t('databaseDownBody')}</span>
      <Button variant="outline" size="xs" className="ms-auto" onClick={() => status.refetch()}
              disabled={status.isFetching}>
        <RotateCw className={status.isFetching ? 'animate-spin' : ''} aria-hidden /> {t('retry')}
      </Button>
    </div>
  )
}
