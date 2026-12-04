// Amber "Sample data" badge in the top bar, shown while any PCBS figure is a SAMPLE row
// (golden rule 4). Clicking it (or Enter on the keyboard, or a tap on a phone) explains why.
import { TriangleExclamationPoint } from 'lucide-react'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { useI18n } from '../../i18n'

export default function SampleBadge() {
  const { t } = useI18n()
  return (
    <Popover>
      <PopoverTrigger
        className="inline-flex h-8 items-center gap-1.5 rounded-full border border-warning-border bg-warning-bg px-2
                   text-xs font-semibold whitespace-nowrap text-warning hover:brightness-95 lg:px-2.5"
        aria-label={t('sampleTitle')}>
        <TriangleExclamationPoint className="size-4" aria-hidden />
        <span className="hidden lg:inline">{t('sampleBadge')}</span>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-80 border-warning-border">
        <p className="mb-1 font-semibold text-warning">{t('sampleTitle')}</p>
        <p className="text-sm leading-relaxed">{t('sampleBody')}</p>
      </PopoverContent>
    </Popover>
  )
}
