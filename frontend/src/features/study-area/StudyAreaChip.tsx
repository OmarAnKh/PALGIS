// The active study area as a chip in the top bar: its name, and an "Approximate" badge when the
// boundary is the 2 km fallback circle. Clicking it shows what the area is and where its boundary
// comes from. (Phase 3 adds the controls to change the area here.)
// Below 1024 px only the pin icon shows (the name is in the popover and the aria-label).
import { MapPin, MapPinned } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { cn } from '@/lib/utils'
import { governorateName, pick, useI18n, type TextKey } from '../../i18n'
import type { StudyArea } from '../../types'

const KIND_TEXT: Record<StudyArea['kind'], TextKey> = {
  locality: 'areaKindLocality', point: 'areaKindPoint', polygon: 'areaKindPolygon',
}

export default function StudyAreaChip({ area, className }: { area: StudyArea | null; className?: string }) {
  const { t, lang } = useI18n()
  const name = area ? pick(lang, area.name, area.name_en) : t('studyAreaNone')

  return (
    <Popover>
      <PopoverTrigger
        className={cn('inline-flex h-8 max-w-full min-w-0 items-center gap-1.5 rounded-full border bg-card px-2 lg:ps-2.5 lg:pe-3',
                      'text-sm hover:bg-accent', !area && 'text-muted-foreground', className)}
        aria-label={`${t('studyAreaLabel')}: ${name}`}>
        <MapPin className={cn('size-4 shrink-0', area && 'text-primary')} aria-hidden />
        <span className="hidden truncate lg:inline">{name}</span>
        {area?.approximate && (
          <Badge variant="outline" className="hidden border-warning-border bg-warning-bg text-warning lg:inline-flex">
            {t('approximate')}
          </Badge>
        )}
      </PopoverTrigger>
      <PopoverContent align="start" className="w-80">
        <p className="mb-2 flex items-center gap-2 text-xs font-medium text-muted-foreground">
          <MapPinned className="size-4" aria-hidden /> {t('studyAreaLabel')}
        </p>
        {area ? <AreaDetails area={area} /> : <p className="text-sm">{t('studyAreaNoneHint')}</p>}
      </PopoverContent>
    </Popover>
  )
}

function AreaDetails({ area }: { area: StudyArea }) {
  const { t, lang } = useI18n()
  return (
    <div className="space-y-1.5 text-sm">
      <p className="text-base font-semibold">{pick(lang, area.name, area.name_en)}</p>
      <p className="text-muted-foreground">
        {t(KIND_TEXT[area.kind])}
        {area.locality?.governorate && ` · ${governorateName(lang, area.locality.governorate)}`}
      </p>
      {area.kind === 'point' && area.radius_m != null && <p>{t('areaRadius', { r: area.radius_m })}</p>}
      {area.approximate
        ? <p className="rounded-md border border-warning-border bg-warning-bg px-2 py-1 text-warning">
            {t('areaBoundarySource', { source: sourceText(area, t) })}
          </p>
        : <p className="text-muted-foreground">{t('areaBoundarySource', { source: sourceText(area, t) })}</p>}
    </div>
  )
}

/** Where the area's boundary comes from, in the current language. */
function sourceText(area: StudyArea, t: (key: TextKey) => string): string {
  if (area.source === 'click') return t('sourceClick')
  if (area.source === 'drawn') return t('sourceDrawn')
  return area.approximate ? t('sourceApproximate') : area.source
}
