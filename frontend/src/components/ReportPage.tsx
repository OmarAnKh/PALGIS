// The report page, made by the backend as HTML in the current language: either the report of one
// answer (its question, answer, map, table, chart and sources) or the one-page locality report.
import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import { useI18n } from '../i18n'

interface Props {
  hasReport: boolean
  answerId: number | null   // show this answer's report; null = the locality report
  version: number   // changes when a new report may have been built
  building: boolean
}

export default function ReportPage({ hasReport, answerId, version, building }: Props) {
  const { t, lang } = useI18n()
  const [html, setHtml] = useState('')
  const [error, setError] = useState('')
  const frame = useRef<HTMLIFrameElement>(null)

  useEffect(() => {
    if (answerId == null && !hasReport) return
    const page = answerId != null ? api.answerReportHtml(answerId, lang) : api.reportHtml(lang)
    page.then((text) => { setHtml(text); setError('') }).catch((e: Error) => setError(e.message))
  }, [hasReport, answerId, version, lang])

  function download() {
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([html], { type: 'text/html;charset=utf-8' }))
    link.download = answerId != null ? `PalGIS_answer_${answerId + 1}_${lang}.html` : `PalGIS_report_${lang}.html`
    link.click()
    URL.revokeObjectURL(link.href)
  }

  if (building) return <p className="muted"><span className="spinner" /> {t('buildingReport')}</p>
  if (answerId == null && !hasReport) return <p className="info">{t('reportNone')}</p>
  return (
    <div className="report-page">
      <div className="toolbar">
        <button onClick={download} disabled={!html}>{t('reportDownload')}</button>
        <button onClick={() => frame.current?.contentWindow?.print()} disabled={!html}>{t('reportPrint')}</button>
      </div>
      {error && <p className="error-text">⚠️ {error}</p>}
      <iframe ref={frame} className="report-frame" title="report" srcDoc={html} />
    </div>
  )
}
