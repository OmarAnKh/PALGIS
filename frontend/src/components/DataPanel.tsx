// Under the map: the result table (with CSV download), the PCBS figures used, and the chart.
// The backend sends keys and numbers; here they get labels in the current language.
import type { ReactElement } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis }
  from 'recharts'
import { pick, subtypeName, TYPE_NAMES, useI18n, type TextKey, type Translate } from '../i18n'
import SitePanel from '../features/site-finder/SitePanel'
import type { Chart, FacilityType, Lang, Locality, SiteCriterion, StatRow, Table, View } from '../types'
import { TYPE_COLORS } from './MapView'

interface Column {
  label: string
  value: (row: never) => string | number | null | undefined
}

interface TableData {
  title: string
  columns: Column[]
  rows: unknown[]
}

interface Props {
  view: View
  localities: Locality[]
  siteBusy?: boolean
  onRerankSite?: (weights: Record<SiteCriterion, number>, preset?: boolean) => void
}

export default function DataPanel({ view, localities, siteBusy = false, onRerankSite = () => {} }: Props) {
  const { t, lang } = useI18n()
  // the site finder's table has its own panel (with the weight sliders)
  const table = view.table && view.table.kind !== 'site' && view.table.rows.length
    ? describeTable(view.table, t, lang) : null
  const stats = view.stats?.length ? describeStats(view.stats, t, lang, localities) : null
  return (
    <div className="data-panel">
      {view.site && <SitePanel key={view.site.id} site={view.site} busy={siteBusy} onRerank={onRerankSite} />}
      {view.association && !view.site && (
        <div className="card"><a className="link-button" href="#/associations">{t('assocOpen')}</a></div>
      )}
      {table && <DataTable data={table} />}
      {stats && <DataTable data={stats} />}
      {view.chart && view.chart.rows.length > 0 && <ChartCard chart={view.chart} localities={localities} />}
    </div>
  )
}

function DataTable({ data }: { data: TableData }) {
  const { t } = useI18n()
  return (
    <div className="card">
      <h3>{data.title}</h3>
      <div className="table-scroll">
        <table>
          <thead><tr>{data.columns.map((c) => <th key={c.label}>{c.label}</th>)}</tr></thead>
          <tbody>
            {data.rows.map((row, i) => (
              <tr key={i}>{data.columns.map((c) => <td key={c.label} dir="auto">{c.value(row as never) ?? ''}</td>)}</tr>
            ))}
          </tbody>
        </table>
      </div>
      <button className="link-button" onClick={() => downloadCsv(data)}>{t('downloadCsv')}</button>
    </div>
  )
}

/** Save the table as a CSV file (with a BOM so Excel shows Arabic correctly). */
function downloadCsv(data: TableData) {
  const quote = (v: unknown) => `"${String(v ?? '').replaceAll('"', '""')}"`
  const lines = [data.columns.map((c) => quote(c.label)).join(',')]
  for (const row of data.rows) lines.push(data.columns.map((c) => quote(c.value(row as never))).join(','))
  const blob = new Blob(['﻿' + lines.join('\n')], { type: 'text/csv;charset=utf-8' })
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = 'palgis_table.csv'
  link.click()
  URL.revokeObjectURL(link.href)
}

function typeName(lang: Lang, type: FacilityType | null): string {
  if (!type) return ''
  const name = TYPE_NAMES[lang][type]
  return lang === 'en' ? name.toLowerCase() : name
}

function describeTable(table: Exclude<Table, { kind: 'site' }>, t: Translate, lang: Lang): TableData {
  const col = <R,>(key: TextKey, value: (row: R) => string | number | null | undefined): Column =>
    ({ label: t(key), value: value as Column['value'] })
  if (table.kind === 'gap') {
    return {
      title: t('gapTitle', { type: typeName(lang, table.facility_type), d: table.distance_m }),
      columns: [
        col<{ indicator: string }>('colIndicator', (r) => t(`gap_${r.indicator}` as TextKey, { d: table.distance_m })),
        col<{ value: number }>('colValue', (r) => r.value),
      ],
      rows: table.rows,
    }
  }
  if (table.kind === 'built_up') {
    type Row = (Table & { kind: 'built_up' })['rows'][number]
    return {
      title: t('builtTitle', { area: pick(lang, table.area.name_ar, table.area.name_en) }),
      columns: [
        col<Row>('colIndicator', (r) => t(`built_${r.indicator}` as TextKey,
          { c: r.road_class ? t(`road_${r.road_class}` as TextKey) : '' })),
        col<Row>('colValue', (r) => r.value),
      ],
      rows: table.rows,
    }
  }
  if (table.kind === 'route') {
    type Row = (Table & { kind: 'route' })['rows'][number]
    const place = (p: { name_ar: string; name_en: string }, letter: string) => pick(lang, p.name_ar, p.name_en) || letter
    return {
      title: `${t('routeTitle', { km: table.distance_km, min: table.minutes })} – `
        + t('routeFromTo', { from: place(table.from, 'A'), to: place(table.to, 'B') }),
      columns: [
        col<Row>('colStep', (r) => table.rows.indexOf(r) + 1),
        col<Row>('colStreet', (r) => pick(lang, r.name, r.name_en) || t('unnamedRoad')),
        col<Row>('colKm', (r) => r.km),
      ],
      rows: table.rows,
    }
  }
  if (table.kind === 'geomolg') {
    // an official GeoMOLG layer in the study area: one row per class (zone, Area A/B/C, ...)
    type Row = (Table & { kind: 'geomolg' })['rows'][number]
    const measures = table.geometry === 'polygon'
      ? [col<Row>('colDunams', (r) => r.dunams), col<Row>('colPercent', (r) => r.percent),
         col<Row>('colFeatures', (r) => r.count)]
      : table.geometry === 'line' ? [col<Row>('colKm', (r) => r.km)] : [col<Row>('colFeatures', (r) => r.count)]
    return {
      title: t('officialTitle', { layer: pick(lang, table.layer_name.name_ar, table.layer_name.name_en),
                                  area: pick(lang, table.area.name_ar, table.area.name_en) }),
      columns: [col<Row>('colClass', (r) => pick(lang, r.category, r.category_en)), ...measures],
      rows: table.rows,
    }
  }
  if (table.kind === 'geomolg_point') {
    // official GeoMOLG values at a point (field names as GeoMOLG gives them)
    type Row = (Table & { kind: 'geomolg_point' })['rows'][number]
    return {
      title: t('officialPointTitle', { lat: table.lat.toFixed(5), lon: table.lon.toFixed(5) }),
      columns: [
        col<Row>('colLayer', (r) => pick(lang, r.name_ar, r.name_en)),
        col<Row>('colField', (r) => r.field),
        col<Row>('colValue', (r) => r.value),
      ],
      rows: table.rows,
    }
  }
  if (table.kind === 'rates') {
    type R = Table & { kind: 'rates' }
    type Row = R['rows'][number]
    return {
      title: t('ratesTitle'),
      columns: [
        col<Row>('colLocality', (r) => pick(lang, r.locality_ar, r.locality_en)),
        col<Row>('colType', (r) => TYPE_NAMES[lang][r.type]),
        col<Row>('colCount', (r) => r.count),
        col<Row>('colPopulation', (r) => r.population?.toLocaleString('en')),
        col<Row>('colPopulationYear', (r) => r.population_year),
        col<Row>('colPer1000', (r) => r.per_1000),
      ],
      rows: table.rows,
    }
  }
  // facilities or nearest
  type Row = (Table & { kind: 'facilities' })['rows'][number]
  const area = pick(lang, table.area.name_ar, table.area.name_en)
  const title = table.kind === 'nearest' ? t('nearest', { type: typeName(lang, table.facility_type) })
    : table.facility_type ? t('facilitiesIn', { type: typeName(lang, table.facility_type), area })
      : t('facilitiesAll', { area })
  return {
    title,
    columns: [
      col<Row>('colName', (r) => pick(lang, r.name, r.name_en) || t('unnamed')),
      col<Row>('colType', (r) => TYPE_NAMES[lang][r.type]),
      col<Row>('colSubtype', (r) => subtypeName(lang, r.subtype)),
      col<Row>('colDistance', (r) => r.distance_m),
    ],
    rows: table.rows,
  }
}

/** Locality name in the current language, found by PCBS code or Arabic name. */
function localityName(lang: Lang, localities: Locality[], code: string, name: string): string {
  const loc = localities.find((l) => l.pcbs_code === code || l.name_ar === name)
  return loc ? pick(lang, loc.name_ar, loc.name_en) : name
}

function describeStats(rows: StatRow[], t: Translate, lang: Lang, localities: Locality[]): TableData {
  const known = (prefix: string, key: string) => {
    const text = t(`${prefix}${key}` as TextKey)
    return text === `${prefix}${key}` ? key : text // unknown key: show it as it is
  }
  const col = (key: TextKey, value: (row: StatRow) => string | number | null | undefined): Column =>
    ({ label: t(key), value: value as Column['value'] })
  return {
    title: t('statsTitle'),
    columns: [
      col('colIndicator', (r) => known('ind_', r.indicator)),
      col('colLocality', (r) => localityName(lang, localities, r.pcbs_code, r.locality)),
      col('colValue', (r) => (typeof r.value === 'number' ? r.value.toLocaleString('en') : r.value)),
      col('colUnit', (r) => r.unit),
      col('colYear', (r) => r.year),
      col('colDataType', (r) => r.data_type.split(/(\s*(?:→|\|)\s*)/).map((p) => known('dt_', p)).join('')),
      col('colSource', (r) => r.source),
    ],
    rows,
  }
}

function ChartCard({ chart, localities }: { chart: Chart; localities: Locality[] }) {
  const { t, lang } = useI18n()
  let title: string
  let body: ReactElement

  if (chart.kind === 'population') {
    title = t('chartPopulation', { area: pick(lang, chart.area.name_ar, chart.area.name_en) })
    body = (
      <LineChart data={chart.rows}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis dataKey="year" />
        <YAxis width={70} tickFormatter={(v: number) => v.toLocaleString('en')} />
        <Tooltip formatter={(v) => [Number(v).toLocaleString('en'), t('axisPopulation')]} />
        <Line type="monotone" dataKey="population" stroke="#2a6fb0" strokeWidth={2} />
      </LineChart>
    )
  } else if (chart.kind === 'population_change') {
    title = t('chartChange', { year: chart.year })
    const data = chart.rows.map((r) => ({ name: localityName(lang, localities, r.pcbs_code, r.locality),
                                          percent: r.percent }))
    body = (
      <BarChart data={data}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis dataKey="name" />
        <YAxis />
        <Tooltip formatter={(v) => [`${v}%`, t('axisPercent')]} />
        <Bar dataKey="percent" fill="#2a6fb0" />
      </BarChart>
    )
  } else {
    // rates: one group of bars per locality, one bar per facility type
    title = t('ratesTitle')
    const types = [...new Set(chart.rows.map((r) => r.type))]
    const groups = new Map<string, Record<string, string | number | null>>()
    for (const r of chart.rows) {
      const name = pick(lang, r.locality_ar, r.locality_en)
      groups.set(name, { ...(groups.get(name) ?? { name }), [r.type]: r.per_1000 })
    }
    body = (
      <BarChart data={[...groups.values()]}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis dataKey="name" />
        <YAxis />
        <Tooltip />
        <Legend />
        {types.map((type) => <Bar key={type} dataKey={type} name={TYPE_NAMES[lang][type]} fill={TYPE_COLORS[type]} />)}
      </BarChart>
    )
  }
  return (
    <div className="card">
      <h3>{title}</h3>
      <div className="chart" dir="ltr">
        <ResponsiveContainer width="100%" height={300}>{body}</ResponsiveContainer>
      </div>
    </div>
  )
}
