// The rules documents the assistant can answer from, and the indexing report.
import { useEffect, useState } from 'react'
import { api } from '../api'
import { pick, useI18n } from '../i18n'
import type { DocumentInfo } from '../types'

export default function DocumentsPage() {
  const { t, lang } = useI18n()
  const [docs, setDocs] = useState<DocumentInfo[] | null>(null)
  const [report, setReport] = useState<Record<string, string>[]>([])
  const [error, setError] = useState('')

  useEffect(() => {
    api.documents()
      .then((res) => { setDocs(res.documents); setReport(res.index_report) })
      .catch((e: Error) => setError(e.message))
  }, [])

  return (
    <div className="documents-page">
      <h2>{t('docsTitle')}</h2>
      <p>{t('docsIntro')}</p>
      {error && <p className="error-text">⚠️ {error}</p>}
      {docs === null && !error && <p className="muted">{t('loading')}</p>}
      {docs?.length === 0 && <p className="info">{t('docsNone')}</p>}
      {!!docs?.length && (
        <div className="card table-scroll">
          <table>
            <thead>
              <tr>
                <th>{t('colTitle')}</th><th>{t('colIssuer')}</th><th>{t('colYear')}</th>
                <th>{t('colDocType')}</th><th>{t('colScope')}</th><th>{t('colPages')}</th>
              </tr>
            </thead>
            <tbody>
              {docs.map((d) => (
                <tr key={d.doc_id}>
                  <td>{d.source_url
                    ? <a href={d.source_url} target="_blank" rel="noreferrer">{pick(lang, d.title_ar, d.title_en)}</a>
                    : pick(lang, d.title_ar, d.title_en)}</td>
                  <td>{d.issuer}</td><td>{d.year}</td><td>{d.doc_type}</td><td>{d.municipality}</td><td>{d.pages}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {report.length > 0 && (
        <>
          <h3>{t('indexReport')}</h3>
          <div className="card table-scroll">
            <table>
              <thead>
                <tr>
                  <th>{t('colFile')}</th><th>{t('colPages')}</th><th>{t('colPassages')}</th>
                  <th>{t('colScanned')}</th><th>{t('colStatus')}</th>
                </tr>
              </thead>
              <tbody>
                {report.map((r) => (
                  <tr key={r.file_name}>
                    <td dir="ltr">{r.file_name}</td><td>{r.pages}</td><td>{r.passages}</td>
                    <td>{r.flagged_pages}</td><td dir="ltr">{r.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  )
}
