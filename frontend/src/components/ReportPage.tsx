// The report page, made by the backend as HTML in the current language: either the report of one
// answer or the one-page locality report.
// An answer report is written by AI the first time it is opened (backend/ai_report.py: Groq reads the
// question, the answer, the map image and the data); this takes a few seconds up to a minute, so the
// page says what is happening. "Rewrite with AI" asks the model for a new text.
import { useEffect, useRef, useState } from 'react'
import { api, errorMessage } from '../api'
import { useI18n } from '../i18n'

interface Props {
  hasReport: boolean
  answerId: number | null   // show this answer's report; null = the locality report
  version: number   // changes when a new report may have been built
  building: boolean
}

interface Loaded {
  key: string     // which request this page belongs to (see `key` below)
  html: string
  error: string
}

export default function ReportPage({ hasReport, answerId, version, building }: Props) {
  const { t, lang } = useI18n()
  const [rewrite, setRewrite] = useState(0)         // +1 each time "Rewrite with AI" is pressed
  const refreshNext = useRef(false)                 // true = the next load asks the AI for a new text
  const [loaded, setLoaded] = useState<Loaded>({ key: '', html: '', error: '' })
  const frame = useRef<HTMLIFrameElement>(null)
  const hasSomething = answerId != null || hasReport
  // Everything that decides which page to show; while `loaded.key` differs, the new page is loading
  const key = `${answerId}|${hasReport}|${version}|${lang}|${rewrite}`
  const loading = hasSomething && loaded.key !== key

  useEffect(() => {
    if (!hasSomething) return
    const refresh = refreshNext.current
    refreshNext.current = false
    const page = answerId != null ? api.answerReportHtml(answerId, lang, refresh) : api.reportHtml(lang)
    page
      .then((html) => setLoaded({ key, html, error: '' }))
      // keep showing the previous report if a new one could not be made
      .catch((e: unknown) => setLoaded((old) => ({ key, html: old.html, error: errorMessage(e, t) })))
  }, [key, hasSomething, answerId, lang, t])

  function rewriteWithAi() {
    refreshNext.current = true
    setRewrite((n) => n + 1)
  }

  function download() {
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([loaded.html], { type: 'text/html;charset=utf-8' }))
    link.download = answerId != null ? `PalGIS_answer_${answerId + 1}_${lang}.html` : `PalGIS_report_${lang}.html`
    link.click()
    URL.revokeObjectURL(link.href)
  }

  if (building) return <p className="muted"><span className="spinner" /> {t('buildingReport')}</p>
  if (!hasSomething) return <p className="info">{t('reportNone')}</p>
  return (
    <div className="report-page">
      <div className="toolbar">
        <button onClick={download} disabled={!loaded.html || loading}>{t('reportDownload')}</button>
        <button onClick={() => frame.current?.contentWindow?.print()} disabled={!loaded.html || loading}>
          {t('reportPrint')}
        </button>
        {answerId != null && (
          <button onClick={rewriteWithAi} disabled={loading}>{t('reportRewrite')}</button>
        )}
      </div>
      {loading && (
        <p className="info" aria-live="polite">
          <span className="spinner" /> {answerId != null ? t('reportWriting') : t('loading')}
        </p>
      )}
      {loaded.error && !loading && <p className="error-text" role="alert">⚠️ {loaded.error}</p>}
      {loaded.html && (
        <iframe ref={frame} className="report-frame" title="report" srcDoc={loaded.html}
                style={loading ? { opacity: 0.4 } : undefined} />
      )}
    </div>
  )
}
