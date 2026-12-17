// The bar at the top of every page:
//   logo and name · page switcher · study area · PCBS data-limits box · sample-data badge · status dot · language
// Wide screens: one row. Narrow screens (< 768 px): the page switcher moves to a second row.
import type { ComponentType } from 'react'
import { FileText, Languages, Library, MessagesSquare, Network } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'
import { useI18n, type TextKey } from '../i18n'
import DataNoticeBadge from '../features/system/DataNoticeBadge'
import SampleBadge from '../features/system/SampleBadge'
import StatusIndicator from '../features/system/StatusIndicator'
import StudyAreaChip from '../features/study-area/StudyAreaChip'
import type { StudyArea } from '../types'
import Logo from './Logo'
import { pageHref, PAGES, type Page } from './useHashPage'

const PAGE_INFO: Record<Page, { label: TextKey; icon: ComponentType<{ className?: string }> }> = {
  associations: { label: 'pageAssociations', icon: Network },
  assistant: { label: 'pageAssistant', icon: MessagesSquare },
  report: { label: 'pageReport', icon: FileText },
  documents: { label: 'pageDocuments', icon: Library },
}

interface Props {
  page: Page
  studyArea: StudyArea | null
  sampleData: boolean
}

export default function TopBar({ page, studyArea, sampleData }: Props) {
  const { t } = useI18n()
  return (
    <header className="shrink-0 border-b bg-card">
      <div className="flex h-14 items-center gap-3 px-3 md:px-4">
        <div className="flex min-w-0 shrink-0 items-center gap-2.5">
          <Logo className="size-8 shrink-0" />
          <div className="min-w-0 leading-tight">
            <h1 className="font-sans text-base font-bold whitespace-nowrap" dir="ltr">{t('appTitle')}</h1>
            <p className="hidden truncate text-xs text-muted-foreground xl:block">
              {t('appSubtitle')} · {t('coverageScope')}
            </p>
          </div>
        </div>

        <PageSwitcher current={page} className="ms-2 hidden md:flex" />

        <div className="ms-auto flex min-w-0 items-center gap-1.5 sm:gap-2">
          <StudyAreaChip area={studyArea} className="hidden max-w-56 sm:inline-flex xl:max-w-72" />
          <DataNoticeBadge />
          {sampleData && <SampleBadge />}
          <StatusIndicator />
          <LanguageToggle />
        </div>
      </div>
      {/* narrow screens: the pages on their own row, full width */}
      <div className="border-t px-3 py-2 md:hidden">
        <PageSwitcher current={page} className="flex w-full" />
      </div>
    </header>
  )
}

/** Assistant · Report · Documents, as links (#/…) so the browser's Back button works. */
function PageSwitcher({ current, className }: { current: Page; className?: string }) {
  const { t } = useI18n()
  return (
    <nav aria-label={t('pagesLabel')} className={cn('gap-1 overflow-x-auto rounded-lg bg-muted p-1', className)}>
      {PAGES.map((page) => {
        const { label, icon: Icon } = PAGE_INFO[page]
        const active = page === current
        return (
          <a key={page} href={pageHref(page)} aria-current={active ? 'page' : undefined}
             className={cn('flex flex-1 items-center justify-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium',
                           'whitespace-nowrap transition-colors max-sm:px-2 max-sm:text-xs',
                           active ? 'bg-card text-primary shadow-sm' : 'text-muted-foreground hover:text-foreground')}>
            <Icon className="size-4" aria-hidden />
            {t(label)}
          </a>
        )
      })}
    </nav>
  )
}

/** Switches the whole interface between Arabic and English. */
function LanguageToggle() {
  const { t, lang, setLang } = useI18n()
  const other = lang === 'ar' ? 'en' : 'ar'
  return (
    <Button variant="outline" size="sm" onClick={() => setLang(other)} aria-label={t('switchLanguageLabel')}>
      <Languages aria-hidden />
      <span lang={other} className="hidden lg:inline">{t('switchLanguage')}</span>
      <span lang={other} className="lg:hidden">{t('switchLanguageShort')}</span>
    </Button>
  )
}
