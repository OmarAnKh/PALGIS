// The coloured dot in the top bar (green / amber / red). Clicking it lists every data source
// (the four MCP servers), the PostGIS database and the Groq models, checked every 30 seconds.
import type { ComponentType } from 'react'
import { BookOpenText, ChartColumn, Cpu, Database, Layers, MapPinned, RefreshCw, Server } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { cn } from '@/lib/utils'
import { useStatus } from '../../api/queries'
import { isTextKey, useI18n, type TextKey } from '../../i18n'
import { formatTime } from '../../lib/format'
import { LEVEL_DOT, STATE_DOT, serviceState, statusLevel, type StatusLevel } from './status'

const LEVEL_TEXT: Record<StatusLevel, TextKey> = {
  checking: 'statusChecking', ok: 'statusOk', degraded: 'statusDegraded', down: 'statusDown',
}

// one icon per MCP server (the same icons are used in the tool timeline later)
const SERVER_ICONS: Record<string, ComponentType<{ className?: string }>> = {
  osm: MapPinned, pcbs: ChartColumn, docs: BookOpenText, arcgis: Layers,
}

export default function StatusIndicator() {
  const { t, lang } = useI18n()
  const status = useStatus()
  const level = statusLevel(status.data, status.error)
  const levelText = t(LEVEL_TEXT[level])

  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button variant="ghost" size="sm" aria-label={`${t('statusLabel')}: ${levelText}`}>
          <span className={cn('size-2.5 rounded-full', LEVEL_DOT[level], level === 'down' && 'animate-pulse')} />
          <span className="hidden xl:inline">{t('statusLabel')}</span>
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-80 p-0">
        <div className="flex items-start justify-between gap-2 border-b p-3">
          <div>
            <p className="font-semibold">{levelText}</p>
            {status.dataUpdatedAt > 0 && (
              <p className="text-xs text-muted-foreground">
                {t('statusCheckedAt', { time: formatTime(new Date(status.dataUpdatedAt), lang) })}
              </p>
            )}
          </div>
          <Button variant="outline" size="xs" onClick={() => status.refetch()} disabled={status.isFetching}>
            <RefreshCw className={cn(status.isFetching && 'animate-spin')} aria-hidden /> {t('statusCheckNow')}
          </Button>
        </div>

        {status.data && (
          <div className="space-y-3 p-3 text-sm">
            <section>
              <h3 className="mb-1 font-sans text-xs font-medium text-muted-foreground">{t('statusServers')}</h3>
              <ul className="space-y-1">
                {Object.entries(status.data.servers).map(([name, value]) => {
                  const key = `server_${name}`
                  return (
                    <ServiceRow key={name} icon={SERVER_ICONS[name] ?? Server}
                                label={isTextKey(key) ? t(key) : name} value={value} />
                  )
                })}
                <ServiceRow icon={Database} label={t('serverDatabase')} value={status.data.database} />
              </ul>
            </section>
            <section>
              <h3 className="mb-1 font-sans text-xs font-medium text-muted-foreground">{t('statusModels')}</h3>
              <p className="flex items-center gap-2">
                <Cpu className="size-4 text-muted-foreground" aria-hidden />
                <span>{t('statusModel', { model: status.data.model })}</span>
              </p>
              <p className="ms-6 text-xs text-muted-foreground">
                {t('statusFallback', { model: status.data.fallback_model })}
              </p>
            </section>
          </div>
        )}
      </PopoverContent>
    </Popover>
  )
}

/** One server or the database: icon, name, state, and the error text if there is one. */
function ServiceRow({ icon: Icon, label, value }: {
  icon: ComponentType<{ className?: string }>
  label: string
  value: string
}) {
  const { t } = useI18n()
  const state = serviceState(value)
  return (
    <li>
      <div className="flex items-center gap-2">
        <Icon className="size-4 shrink-0 text-muted-foreground" aria-hidden />
        <span className="flex-1">{label}</span>
        <span className={cn('size-2 rounded-full', STATE_DOT[state])} aria-hidden />
        <span className="text-xs text-muted-foreground">{t(`statusValue_${state}`)}</span>
      </div>
      {state === 'error' && (
        <p dir="ltr" className="ms-6 line-clamp-2 text-start text-xs text-destructive">{value}</p>
      )}
    </li>
  )
}
