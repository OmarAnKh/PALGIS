// Small "PCBS data limits" box in the top bar, always shown. Clicking it explains which PCBS
// figures exist: locality population only up to 2021, census 2017 only for the whole governorate.
import { Info } from 'lucide-react'
import { Popover, PopoverContent, PopoverTrigger } from '@/components/ui/popover'
import { useI18n } from '../../i18n'

export default function DataNoticeBadge() {
  const { t } = useI18n()
  return (
    <Popover>
      <PopoverTrigger
        className="inline-flex h-8 items-center gap-1.5 rounded-full border bg-muted px-2 text-xs font-medium
                   whitespace-nowrap text-muted-foreground hover:text-foreground lg:px-2.5"
        aria-label={t('dataNoticeTitle')}>
        <Info className="size-4" aria-hidden />
        <span className="hidden lg:inline">{t('dataNoticeBadge')}</span>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-80">
        <p className="mb-1 font-semibold">{t('dataNoticeTitle')}</p>
        <ul className="list-disc space-y-1 ps-4 text-sm leading-relaxed">
          <li>{t('dataNoticePopulation')}</li>
          <li>{t('dataNoticeCensus')}</li>
          <li>{t('dataNoticeEnrolment')}</li>
        </ul>
      </PopoverContent>
    </Popover>
  )
}
