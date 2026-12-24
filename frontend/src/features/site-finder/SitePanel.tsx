// Site finder results (under the chat answer): the ranked areas for opening a business, and sliders for the
// weight of each criterion. Moving a slider asks the backend to rank again (POST /api/site/rerank: no LLM);
// all scoring stays in geo/site_selection.py, so the table, the map and the printable report always agree.
import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Download, MapPinned, RotateCcw } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { api } from '../../api'
import { isTextKey, pick, useI18n, type TextKey } from '../../i18n'
import { SITE_CRITERIA, type SiteCriterion, type SiteResult, type SiteRow } from '../../types'

const RERANK_DELAY_MS = 400   // wait until the slider stops moving

interface Props {
  site: SiteResult
  busy: boolean
  onRerank: (weights: Record<SiteCriterion, number>, preset?: boolean) => void
}

export default function SitePanel({ site, busy, onRerank }: Props) {
  const { t, lang } = useI18n()
  const catalogue = useQuery({ queryKey: ['association-categories'], queryFn: api.associationCategories })
  const [weights, setWeights] = useState(site.weights)
  const sent = useRef(site.weights)   // the weights the backend has (or is ranking with)

  // re-rank shortly after the user stops moving a slider
  useEffect(() => {
    if (SITE_CRITERIA.every((c) => weights[c] === sent.current[c])) return
    const timer = setTimeout(() => { sent.current = weights; onRerank(weights) }, RERANK_DELAY_MS)
    return () => clearTimeout(timer)
  }, [weights, onRerank])

  const business = (key: string) => {
    const category = catalogue.data?.categories.find((c) => c.key === key)
    return category ? pick(lang, category.name_ar, category.name_en) : key
  }
  const target = business(site.target)
  const area = pick(lang, site.area.name_ar, site.area.name_en)
  const used = SITE_CRITERIA.filter((c) => !site.dropped[c])

  function resetToPreset() {
    sent.current = site.preset
    setWeights(site.preset)
    onRerank(site.preset, true)
  }

  return (
    <div className="card site-panel">
      <h3><MapPinned aria-hidden className="inline size-4" /> {t('siteTitle', { type: target, area })}</h3>
      <p className="site-meta">
        {t('siteMeta', { n: site.eligible_count, s: site.sample_spacing_m ?? 100, d: site.radius_m,
          c: site.competitor_count, date: site.downloaded })}
        {site.retried_radius != null && <> {t('siteRetried', { from: site.retried_radius, to: site.radius_m })}</>}
        {site.population && <> {t('sitePopulation', { n: site.population.value.toLocaleString('en'), year: site.population.year })}
          {site.gaza && <> {t('sitePreWar')}</>}</>}
      </p>

      {site.rule_source?.kind === 'cities' && (
        <p className="site-meta">{t('siteSource', { n: site.rule_source.cities?.length ?? 0,
          cities: (site.rule_source.cities ?? []).map((c) => pick(lang, c.name, c.name_en)).join(lang === 'ar' ? '، ' : ', ') })}</p>
      )}
      {Object.entries(site.dropped).map(([criterion, reason]) => (
        <p key={criterion} className="site-dropped">
          {t('siteDropped', { c: t(`siteCrit_${criterion}` as TextKey), why: t(`siteDrop_${reason}` as TextKey) })}
        </p>
      ))}

      <fieldset className="site-weights" disabled={busy}>
        <legend>{t('siteWeights')}</legend>
        {SITE_CRITERIA.map((c) => (
          <label key={c} className={site.dropped[c] ? 'site-unused' : ''}>
            <span>{t(`siteCrit_${c}` as TextKey)}</span>
            <input type="range" min={0} max={100} step={5} value={weights[c]} disabled={Boolean(site.dropped[c])}
                   aria-valuetext={`${weights[c]}`}
                   onChange={(e) => setWeights((w) => ({ ...w, [c]: Number(e.target.value) }))} />
            <output>{site.dropped[c] ? '—' : `${Math.round(100 * site.effective_weights[c])}%`}</output>
          </label>
        ))}
        <div className="site-weights-actions">
          <Button type="button" variant="outline" size="sm" onClick={resetToPreset}
                  disabled={site.weights_source === 'preset'}>
            <RotateCcw aria-hidden /> {t('sitePreset')}
          </Button>
          {busy && <output className="small muted">{t('siteRanking')}</output>}
        </div>
        <p className="small muted">{t('siteWeightsHelp', { used: used.length })}</p>
      </fieldset>
      {site.weights_source === 'user' && <p className="site-dropped">{t('siteUserWeights')}</p>}

      {site.ranking.length === 0 ? <p>{t('siteNone')}</p> : (
        <div className="table-scroll">
          <table className="site-table">
            <thead>
              <tr>
                <th>#</th><th>{t('siteColPlace')}</th><th>{t('siteColScore')}</th><th>{t('siteColEvidence')}</th>
                <th>{t('siteColRule')}</th><th>{t('siteColCompetitor')}</th><th>{t('siteColRoad')}</th>
                <th>{t('siteColZone')}</th><th>{t('siteColBuildings')}</th>
              </tr>
            </thead>
            <tbody>
              {site.ranking.map((r) => (
                <tr key={r.point_id}>
                  <td>{r.rank}</td>
                  <td dir="auto">{place(r, lang, t)}<div className="small muted" dir="ltr">{coords(r)}</div></td>
                  <td><b>{r.score}</b></td>
                  <td><span className={`site-label site-label-${r.label}`}>{t(`siteLabel_${r.label}` as TextKey)}</span></td>
                  <td>{r.antecedent.map(business).join(' + ')} ⇒ {target}
                    <div className="small muted">{t('siteRuleConfidence', { p: Math.round(100 * r.confidence),
                      x: r.times_chance ?? '—', m: r.antecedent_m })}</div></td>
                  <td>{metres(r.competitor_m, t)}</td>
                  <td>{flagged(r, 'roads', site) ?? metres(r.road_m, t)}</td>
                  <td dir="auto">{flagged(r, 'zoning', site) ?? zone(r, lang, t)}</td>
                  <td>{flagged(r, 'buildings', site) ?? (r.building_percent != null ? `${r.building_percent}%` : '—')}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="small muted">{t('siteLabelHelp')}</p>
        </div>
      )}
      <div className="site-weights-actions">
        <button className="link-button" onClick={() => downloadCsv(site, business, lang, t)}>
          <Download aria-hidden className="inline size-4" /> {t('downloadCsv')}
        </button>
        <a className="link-button" href="#/associations">{t('assocOpen')}</a>
      </div>
      <p className="small muted">{t('siteLimit')}</p>
    </div>
  )
}

type T = ReturnType<typeof useI18n>['t']

function place(r: SiteRow, lang: 'ar' | 'en', t: T): string {
  return pick(lang, r.street ?? '', r.street_en ?? '') || r.street || t('siteNoStreet')
}

function coords(r: SiteRow): string {
  return r.lat != null && r.lon != null ? `${r.lat.toFixed(5)}, ${r.lon.toFixed(5)}` : ''
}

function metres(value: number | null, t: T): string {
  return value == null ? '—' : t('distance', { d: value })
}

/** "—" for a criterion not used at all, "no data" for one this cell has no data for; null = show the value. */
function flagged(r: SiteRow, criterion: SiteCriterion, site: SiteResult): string | null {
  if (site.dropped[criterion]) return '—'
  return r.neutral.includes(criterion) ? '?' : null
}

/** The master-plan zone: its Arabic name (GeoMOLG has no English), or its class in English. */
function zone(r: SiteRow, lang: 'ar' | 'en', t: T): string {
  if (!r.main_zone) return '—'
  const key = `siteZone_${r.zone_class}`
  return lang === 'ar' || !isTextKey(key) ? r.main_zone : t(key)
}

function downloadCsv(site: SiteResult, business: (key: string) => string, lang: 'ar' | 'en', t: T) {
  const quote = (v: unknown) => `"${String(v ?? '').replaceAll('"', '""')}"`
  const head = ['#', t('siteColPlace'), 'lat', 'lon', t('siteColScore'), t('siteColEvidence'), t('siteColRule'),
    'weighted_confidence', 'times_chance', 'rule_within_m', t('siteColCompetitor'), t('siteColRoad'), t('siteColZone'),
    t('siteColBuildings')]
  const rows = site.ranking.map((r) => [r.rank, place(r, lang, t), r.lat, r.lon, r.score,
    t(`siteLabel_${r.label}` as TextKey), `${r.antecedent.map(business).join(' + ')} => ${business(site.target)}`,
    r.confidence, r.times_chance, r.antecedent_m, r.competitor_m, r.road_m, r.main_zone, r.building_percent])
  const text = [head, ...rows].map((row) => row.map(quote).join(',')).join('\n')
  const link = document.createElement('a')
  link.href = URL.createObjectURL(new Blob(['﻿' + text], { type: 'text/csv;charset=utf-8' }))
  link.download = `palgis_site_${site.target}.csv`
  link.click()
  URL.revokeObjectURL(link.href)
}
