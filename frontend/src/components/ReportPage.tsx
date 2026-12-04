// The one-page locality report, made by the backend as HTML in the current language.
import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import { useI18n } from '../i18n'

interface Props {
  hasReport: boolean
  version: number   // changes when a new report may have been built
  building: boolean
}

export default function ReportPage({ hasReport, version, building }: Props) {
  const { t, lang } = useI18n()
  const [html, setHtml] = useState('')
  const [error, setError] = useState('')
  const frame = useRef<HTMLIFrameElement>(null)

  useEffect(() => {
    if (!hasReport) return
    api.reportHtml(lang).then((page) => { setHtml(page); setError('') }).catch((e: Error) => setError(e.message))
  }, [hasReport, version, lang])

  function download() {
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([html], { type: 'text/html;charset=utf-8' }))
    link.download = `PalGIS_report_${lang}.html`
    link.click()
    URL.revokeObjectURL(link.href)
  }

  if (building) return <p className="muted"><span className="spinner" /> {t('buildingReport')}</p>
  if (!hasReport) return <p className="info">{t('reportNone')}</p>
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
