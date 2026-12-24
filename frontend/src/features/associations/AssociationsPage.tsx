import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { GeoJSON, MapContainer, TileLayer, Tooltip } from 'react-leaflet'
import type { FeatureCollection } from 'geojson'
import { Network, Play, Download } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { api, errorMessage } from '../../api'
import { pick, useI18n } from '../../i18n'
import type { StudyArea } from '../../types'
import type { AssociationOptions, AssociationResult } from './types'

const DEFAULT_CATEGORIES = ['hairdressers', 'cafes', 'supermarkets', 'convenience', 'restaurants', 'pharmacies', 'schools', 'bakeries']

export default function AssociationsPage({ area, initialResult, onChooseArea }: {
  area: StudyArea | null; initialResult?: AssociationResult; onChooseArea: () => void
}) {
  const { t, lang } = useI18n()
  const catalogue = useQuery({ queryKey: ['association-categories'], queryFn: api.associationCategories })
  const [options, setOptions] = useState<AssociationOptions>({
    categories: initialResult?.category_counts ? Object.keys(initialResult.category_counts) : DEFAULT_CATEGORIES,
    cell_size_m: initialResult?.cell_size_m ?? 500, grid_shift: initialResult?.grid_shift ?? 0,
    min_support: initialResult?.parameters?.min_support ?? 0.02,   // geo/association.DEFAULT_SUPPORT
    min_confidence: initialResult?.parameters?.min_confidence ?? 0.6,
    min_lift: initialResult?.parameters?.min_lift ?? 1.1,
    min_count: initialResult?.parameters?.min_count ?? 5, target: initialResult?.target ?? null })
  const [result, setResult] = useState<AssociationResult | null>(initialResult ?? null)
  const [selected, setSelected] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<unknown>(null)
  const controller = useRef<AbortController | null>(null)
  useEffect(() => () => controller.current?.abort(), [])
  const name = (key: string) => {
    const category = catalogue.data?.categories.find((c) => c.key === key)
    return category ? pick(lang, category.name_ar, category.name_en) : key
  }
  function change<K extends keyof AssociationOptions>(key: K, value: AssociationOptions[K]) {
    setOptions((o) => ({ ...o, [key]: value })); setResult(null); setError(null)
  }
  async function run() {
    controller.current?.abort()
    const abort = new AbortController()
    controller.current = abort
    setBusy(true); setError(null); setResult(null)
    try {
      const data = await api.analyzeAssociations(options, abort.signal)
      if (!abort.signal.aborted) { setResult(data); setSelected(0) }
    } catch (e) { if (!abort.signal.aborted) setError(e) }
    finally { if (!abort.signal.aborted) setBusy(false) }
  }
  const rules = result?.rules ?? []
  const rule = rules[selected]
  const candidates = new Set((result?.candidates ?? [])
    .filter((c) => c.rule_indices.includes(selected)).map((c) => c.cell_id))
  const cells: FeatureCollection = { type: 'FeatureCollection', features: (result?.cells ?? []).map((cell) => {
    const hasA = rule && rule.antecedent.every((a) => cell.items.includes(a))
    const hasB = rule && cell.items.includes(rule.consequent)
    return { type: 'Feature', geometry: cell.geometry, properties: { id: cell.id, count: cell.object_count,
      status: hasA && hasB ? 'both' : hasA ? 'antecedent' : 'other', candidate: candidates.has(cell.id),
      nearest: cell.nearest_target_m } }
  }) }
  function download() {
    const rows = [['antecedent', 'consequent', 'support', 'confidence', 'lift', 'joint_count', 'antecedent_count', 'consequent_count', 'area_count'],
      ...rules.map((r) => [r.antecedent.join(' + '), r.consequent, r.support, r.confidence, r.lift,
        r.count, r.antecedent_count, r.consequent_count, r.area_count ?? ''])]
    const url = URL.createObjectURL(new Blob([rows.map((r) => r.join(',')).join('\n')], { type: 'text/csv;charset=utf-8' }))
    const link = document.createElement('a'); link.href = url; link.download = 'palgis-association-rules.csv'; link.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="association-page">
      <header className="association-heading">
        <div><h1><Network aria-hidden />{t('pageAssociations')}</h1><p>{t('assocIntro')}</p></div>
        <Button variant="outline" onClick={onChooseArea}>{t('assocChooseArea')}</Button>
      </header>
      {!area ? <div className="association-notice">{t('assocNeedArea')}</div> : <>
        <p className="association-area">{pick(lang, area.name, area.name_en)}
          {area.approximate && <span> — {t('assocApproximate')}</span>}</p>
        <div className="association-workspace">
          <form className="association-controls" onSubmit={(e) => { e.preventDefault(); void run() }}>
            <fieldset disabled={busy}>
              <legend>{t('assocCategories')}</legend>
              {catalogue.isPending && <output>{t('assocLoading')}</output>}
              {catalogue.isError && <div role="alert"><p>{errorMessage(catalogue.error, t)}</p>
                <Button type="button" variant="outline" onClick={() => void catalogue.refetch()}>{t('retry')}</Button></div>}
              <div className="association-categories">
                {catalogue.data?.categories.map((c) => <label key={c.key}>
                  <input type="checkbox" checked={options.categories.includes(c.key)} onChange={(e) => {
                    const next = e.target.checked ? [...options.categories, c.key] : options.categories.filter((k) => k !== c.key)
                    setOptions((o) => ({ ...o, categories: next, target: next.includes(o.target ?? '') ? o.target : null }))
                    setResult(null)
                  }} />{pick(lang, c.name_ar, c.name_en)}</label>)}
              </div>
              <label>{t('assocCellSize')}<select value={options.cell_size_m} onChange={(e) => change('cell_size_m', Number(e.target.value))}>
                {[250, 500, 1000].map((s) => <option key={s} value={s}>{s} {t('assocMetres')}</option>)}
              </select></label>
              <label>{t('assocShift')}<select value={options.grid_shift} onChange={(e) => change('grid_shift', Number(e.target.value))}>
                <option value={0}>{t('assocShiftNone')}</option><option value={0.5}>{t('assocShiftHalf')}</option>
              </select></label>
              <label>{t('assocTarget')}<select value={options.target ?? ''} onChange={(e) => change('target', e.target.value || null)}>
                <option value="">{t('assocDiscoverOnly')}</option>
                {options.categories.map((key) => <option key={key} value={key}>{name(key)}</option>)}
              </select></label>
              <details><summary>{t('assocThresholds')}</summary>
                <label>{t('assocSupport')} (%)<input type="number" min={0.1} max={100} step={0.1} required value={options.min_support * 100}
                  onChange={(e) => change('min_support', Number(e.target.value) / 100)} /></label>
                <label>{t('assocConfidence')} (%)<input type="number" min={0} max={100} step={1} required value={options.min_confidence * 100}
                  onChange={(e) => change('min_confidence', Number(e.target.value) / 100)} /></label>
                <label>{t('assocLift')}<input type="number" min={0} max={100} step={0.1} required value={options.min_lift}
                  onChange={(e) => change('min_lift', Number(e.target.value))} /></label>
                <label>{t('assocMinimumCount')}<input type="number" min={2} max={5000} required value={options.min_count}
                  onChange={(e) => change('min_count', Number(e.target.value))} /></label>
              </details>
              <Button type="submit" disabled={busy || !catalogue.data || options.categories.length < 2}>
                <Play aria-hidden />{busy ? t('assocRunning') : t('assocRun')}
              </Button>
            </fieldset>
            <p className="association-note">{t('assocMethod')}</p>
          </form>
          <section className="association-results" aria-busy={busy} aria-label={t('assocResults')}>
            {error != null && <div role="alert" className="association-notice">{errorMessage(error, t)}</div>}
            {busy && <output>{t('assocRunning')}</output>}
            {!result && !busy && !error && <div className="association-empty"><Network aria-hidden /><h2>{t('assocReady')}</h2><p>{t('assocReadyHint')}</p></div>}
            {result?.status === 'data_required' && <div className="association-notice"><h2>{t('assocDataRequired')}</h2>
              <p>{t('assocImportHint')}</p><pre dir="ltr">{result.load_command}</pre></div>}
            {result?.cells && <>
              <output className="association-summary">
                {t('assocSummary', { cells: result.cell_count ?? 0, empty: result.empty_cell_count ?? 0, rules: rules.length })}
                <span>{t('assocDownloaded')}: {result.snapshot?.downloaded_at.slice(0, 10)}</span>
              </output>
              {result.rule_source?.kind === 'cities' && <p className="association-note">{t('assocSource', {
                cells: result.rule_source.cell_count, n: result.rule_source.cities?.length ?? 0,
                year: result.rule_source.population_year ?? '', min: (result.rule_source.min_population ?? 0).toLocaleString('en'),
                cities: (result.rule_source.cities ?? []).map((c) => pick(lang, c.name, c.name_en)).join(lang === 'ar' ? '، ' : ', ') })}</p>}
              <p className="association-note">{Object.entries(result.category_counts ?? {}).map(([key, count]) => `${name(key)}: ${count}`).join(' · ')}</p>
              {result.clipped_to_coverage && <p className="association-notice">{t('assocClipped')}</p>}
              {result.status === 'insufficient_data' && <p className="association-notice">{t('assocInsufficient', { n: result.minimum_cells ?? 20 })}</p>}
              {result.status === 'ok' && !rules.length && <p className="association-notice">{t('assocNoRules')}</p>}
              <div className="association-map">
                <MapContainer key={result.snapshot?.id + ':' + result.cell_size_m + ':' + result.grid_shift}
                  bounds={[[area.bbox[0], area.bbox[1]], [area.bbox[2], area.bbox[3]]]} scrollWheelZoom>
                  <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" attribution="© OpenStreetMap contributors" />
                  <GeoJSON key={`area-${lang}`} data={area.geometry} style={{ color: 'var(--primary)', weight: 2, fillOpacity: 0 }}>
                    <Tooltip>{pick(lang, area.name, area.name_en)}</Tooltip>
                  </GeoJSON>
                  <GeoJSON key={`${selected}-${lang}-${result.cell_count}`} data={cells}
                    style={(f) => ({ color: f?.properties?.candidate ? 'var(--association-candidate)' :
                      f?.properties?.status === 'both' ? 'var(--association-both)' :
                      f?.properties?.status === 'antecedent' ? 'var(--association-antecedent)' : 'var(--association-other)',
                      weight: 1, fillOpacity: f?.properties?.status === 'other' ? 0.08 : 0.4 })}
                    onEachFeature={(f, layer) => {
                      const p = f.properties
                      const tooltip = document.createElement('div')
                      tooltip.textContent = `${p.id} — ${t('assocObjectCount', { n: p.count })}` +
                        (p.candidate ? ` — ${t('assocCandidate')}` : '') +
                        (p.candidate && p.nearest != null ? ` — ${t('assocNearest', { d: p.nearest })}` : '')
                      layer.bindTooltip(tooltip)
                    }} />
                </MapContainer>
              </div>
              <div className="association-legend">
                <span><i className="association-both" />{t('assocBoth')}</span>
                <span><i className="association-antecedent" />{t('assocAntecedentOnly')}</span>
                {result.target && <span><i className="association-candidate" />{t('assocCandidate')}</span>}
                <span><i className="association-other" />{t('assocOther')}</span>
              </div>
              {!!rules.length && <>
                <div className="association-table-heading"><h2>{t('assocRules')}</h2>
                  <Button variant="outline" size="sm" onClick={download}><Download aria-hidden />{t('assocExport')}</Button></div>
                <p className="association-note">{t('assocMetricHelp')}</p>
                <div className="association-table-wrap"><table>
                  <thead><tr><th>{t('assocRule')}</th><th>{t('assocSupport')}</th><th>{t('assocConfidence')}</th><th>{t('assocLift')}</th><th>{t('assocCount')}</th>{rules[0]?.area_count != null && <th>{t('assocAreaCount')}</th>}</tr></thead>
                  <tbody>{rules.map((r, i) => <tr key={i} className={i === selected ? 'selected' : ''}>
                    <td><button type="button" aria-pressed={i === selected} onClick={() => setSelected(i)}>
                      {r.antecedent.map(name).join(' + ')} <span aria-hidden> ⇒ </span> {name(r.consequent)}
                    </button></td>
                    <td>{(r.support * 100).toFixed(1)}%</td><td>{(r.confidence * 100).toFixed(1)}%</td><td>{r.lift.toFixed(2)}</td>
                    <td>{r.count} / {r.antecedent_count}</td>
                    {r.area_count != null && <td>{r.area_count}</td>}
                  </tr>)}</tbody>
                </table></div>
              </>}
              {result.target && <p>{t('assocCandidateCount', { n: candidates.size, type: name(result.target) })}</p>}
            </>}
            <p className="association-note association-limit">{t('assocLimit')}</p>
          </section>
        </div>
      </>}
    </div>
  )
}
