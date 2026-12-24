// The map (Leaflet): study area, served areas (green), coverage gaps (red), buildings and roads, facility markers,
// the fastest route (blue), click to choose a point, drawing tools for an area, a route button and a legend.
import { useEffect, useRef, useState } from 'react'
import { Circle, CircleMarker, GeoJSON, MapContainer, Popup, TileLayer, Tooltip, useMap, useMapEvents } from 'react-leaflet'
import { circleMarker, type Polygon } from 'leaflet'
import type { Feature } from 'geojson'
import '@geoman-io/leaflet-geoman-free'
import { pick, subtypeName, TYPE_NAMES, useI18n } from '../i18n'
import type { FacilityType, Lang, Layer, RoutePoints, StudyArea } from '../types'

// Start view: all of Palestine (the West Bank and the Gaza Strip)
const PALESTINE: [number, number] = [31.85, 34.95]
export const TYPE_COLORS: Record<FacilityType, string> = {
  schools: '#1f6fd1', health: '#d62728', pharmacies: '#2ca02c', parks: '#2d6a2d',
}
// Classes of an official GeoMOLG layer (zones, Areas A/B/C, ...): one colour per class, in table order
const CLASS_COLORS = ['#1b9e77', '#d95f02', '#7570b3', '#e7298a', '#66a61e', '#e6ab02', '#a6761d', '#1f78b4',
  '#b15928', '#6a3d9a', '#999999']
export const classColor = (i: number) => CLASS_COLORS[i % CLASS_COLORS.length]

type OfficialLayer = Extract<Layer, { kind: 'geomolg' }>
type SiteLayer = Extract<Layer, { kind: 'site' }>
// Site finder: ranked places coloured by evidence label (colours in index.css)
const SITE_COLORS: Record<string, string> = {
  high: 'var(--site-high)', medium: 'var(--site-medium)', low: 'var(--site-low)',
}

/** Tooltip text of one shape of an official layer: its class (and its name, for sites). */
function officialLabel(lang: Lang, f: Feature): string {
  const p = f.properties ?? {}
  const label = pick(lang, p.category, p.category_en)
  return p.name ? `${p.name} – ${label}` : label
}

// Geoman (the drawing tools) has no Arabic, so we give it the few texts we use
const GEOMAN_ARABIC = {
  tooltips: {
    firstVertex: 'انقر لوضع النقطة الأولى', continueLine: 'انقر لمتابعة الرسم',
    finishPoly: 'انقر على النقطة الأولى لإنهاء الرسم', finishRect: 'انقر لإنهاء المستطيل',
  },
  actions: { finish: 'إنهاء', cancel: 'إلغاء', removeLastVertex: 'حذف آخر نقطة' },
  buttonTitles: { drawPolyButton: 'رسم مضلع', drawRectButton: 'رسم مستطيل' },
}

interface Props {
  studyArea: StudyArea | null
  layers: Layer[]
  shownTypes: FacilityType[]
  version: number
  busy: boolean
  onPoint: (lat: number, lon: number) => void
  onPolygon: (geometry: object) => void
  routePoints: RoutePoints
  onRoutePoints: (points: RoutePoints) => void
  onAskRoute: () => void
  asking: boolean
}

const ROUTE_COLOR = '#0b57d0'
const START_COLOR = '#2e9e44'
const END_COLOR = '#d62728'

export default function MapView({ studyArea, layers, shownTypes, version, busy, onPoint, onPolygon,
                                  routePoints, onRoutePoints, onAskRoute, asking }: Props) {
  const { t, lang } = useI18n()
  // Route mode: while it is on, clicks set the route's start (A) and end (B) instead of the study area
  const [routeMode, setRouteMode] = useState(false)
  const route = layers.find((l) => l.kind === 'route')

  function routeClick(lat: number, lon: number) {
    if (!routePoints.start || routePoints.end) onRoutePoints({ start: [lat, lon] }) // first click (or start again)
    else onRoutePoints({ start: routePoints.start, end: [lat, lon] })
  }
  const served = layers.find((l) => l.kind === 'served')
  const gap = layers.find((l) => l.kind === 'gap')
  const buildings = layers.find((l) => l.kind === 'buildings')
  const roads = layers.find((l) => l.kind === 'roads')
  const buffer = layers.find((l) => l.kind === 'buffer')
  const growth = layers.find((l) => l.kind === 'population_change')
  const official = layers.find((l): l is OfficialLayer => l.kind === 'geomolg')
  const site = layers.find((l): l is SiteLayer => l.kind === 'site')
  const point = studyArea?.kind === 'point' ? studyArea.point
    : (layers.find((l) => l.kind === 'point') as { lat: number; lon: number } | undefined)
  const pointLatLon: [number, number] | null = !point ? null
    : Array.isArray(point) ? point : [point.lat, point.lon]

  return (
    <div className="map-card">
      <div className="card-head">
        <h2>{t('map')}</h2>
        <span className="muted small">{t('mapHint')}</span>
      </div>
      <div className="map-wrap">
        <MapContainer center={PALESTINE} zoom={8} className="map" scrollWheelZoom>
          <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                     attribution="© OpenStreetMap contributors" />
          {studyArea && (
            <GeoJSON key={`area-${version}`} data={studyArea.geometry}
                     style={{ color: '#1f5fbf', weight: 3, fillOpacity: 0.03 }}>
              <Tooltip sticky>
                {pick(lang, studyArea.name, studyArea.name_en)}{studyArea.approximate ? t('approximateBoundary') : ''}
              </Tooltip>
            </GeoJSON>
          )}
          {official?.geojson && (
            // official GeoMOLG layer: shapes coloured by class (class_index = row of the table)
            <GeoJSON key={`geomolg-${version}-${lang}`} data={official.geojson}
                     style={(f) => ({ color: classColor(f?.properties?.class_index ?? 0), weight: 1, fillOpacity: 0.45 })}
                     pointToLayer={(f, latlng) => circleMarker(latlng, {
                       radius: 6, color: '#fff', weight: 1, fillOpacity: 0.95,
                       fillColor: classColor(f.properties?.class_index ?? 0) })}
                     onEachFeature={(f, shape) => shape.bindTooltip(officialLabel(lang, f), { sticky: true })} />
          )}
          {buffer?.kind === 'buffer' && buffer.geojson && (
            <GeoJSON key={`buffer-${version}`} data={buffer.geojson}
                     style={{ color: '#7a3db8', weight: 2, dashArray: '6 4', fillOpacity: 0.08 }} />
          )}
          {buildings?.kind === 'buildings' && buildings.geojson && (
            <GeoJSON key={`buildings-${version}`} data={buildings.geojson}
                     style={{ color: '#6b5b4b', weight: 0.5, fillColor: '#a08c78', fillOpacity: 0.6 }} />
          )}
          {roads?.kind === 'roads' && roads.geojson && (
            <GeoJSON key={`roads-${version}`} data={roads.geojson} style={{ color: '#e07b00', weight: 2 }} />
          )}
          {route?.kind === 'route' && route.geojson && (
            <GeoJSON key={`route-${version}`} data={route.geojson}
                     style={{ color: ROUTE_COLOR, weight: 6, opacity: 0.85 }} />
          )}
          {route?.kind === 'route' && (
            <>
              <RouteEnd lat={route.start.lat} lon={route.start.lon} color={START_COLOR} label="A" name={route.start.name} />
              <RouteEnd lat={route.end.lat} lon={route.end.lon} color={END_COLOR} label="B" name={route.end.name} />
            </>
          )}
          {routePoints.start && (
            <RouteEnd lat={routePoints.start[0]} lon={routePoints.start[1]} color={START_COLOR} label="A" name="" />
          )}
          {routePoints.end && (
            <RouteEnd lat={routePoints.end[0]} lon={routePoints.end[1]} color={END_COLOR} label="B" name="" />
          )}
          {served?.kind === 'served' && served.geojson && (
            <GeoJSON key={`served-${version}`} data={served.geojson}
                     style={{ color: '#2e9e44', weight: 0, fillOpacity: 0.18 }} />
          )}
          {gap?.kind === 'gap' && gap.geojson && (
            <GeoJSON key={`gap-${version}`} data={gap.geojson}
                     style={{ color: '#d62728', weight: 1, fillOpacity: 0.45 }} />
          )}
          {layers.map((layer, i) => layer.kind === 'facilities' && shownTypes.includes(layer.facility_type) &&
            layer.features.map((f, j) => (
              <CircleMarker key={`${version}-${i}-${j}`} center={[f.lat, f.lon]} radius={7}
                            bubblingMouseEvents={false}
                            pathOptions={{ color: '#fff', weight: 1.5, fillColor: TYPE_COLORS[layer.facility_type],
                                           fillOpacity: 0.95 }}>
                <Popup>
                  <div dir={lang === 'ar' ? 'rtl' : 'ltr'}>
                    <b>{pick(lang, f.name, f.name_en) || t('unnamed')}</b><br />
                    {TYPE_NAMES[lang][layer.facility_type]} {f.subtype ? `· ${subtypeName(lang, f.subtype)}` : ''}
                    {f.distance_m != null && <><br />{t('distance', { d: Math.round(f.distance_m) })}</>}
                  </div>
                </Popup>
              </CircleMarker>
            )))}
          {site?.geojson && 'features' in site.geojson && (site.geojson as { features: Feature[] }).features.map((f) => {
            // site finder: the ranked places (points), numbered (1 = best), with the circle measured around them
            const p = f.properties ?? {}
            const color = SITE_COLORS[p.label] ?? SITE_COLORS.low
            return (
              <Circle key={`site-${version}-${p.rank}`} center={[p.lat, p.lon]} radius={site.circle_m ?? 100}
                      bubblingMouseEvents={false} pathOptions={{ color, weight: 2, fillOpacity: 0.35 }}>
                <Tooltip permanent direction="center" className="site-rank">{p.rank}</Tooltip>
              </Circle>)
          })}
          {site?.competitors.map((c, i) => (
            <CircleMarker key={`${version}-competitor-${i}`} center={[c.lat, c.lon]} radius={4}
                          bubblingMouseEvents={false}
                          pathOptions={{ color: '#fff', weight: 1, fillColor: '#3b3b3b', fillOpacity: 0.9 }}>
              <Tooltip>{pick(lang, c.name, c.name_en) || t('unnamed')} · {t('legendCompetitor')}</Tooltip>
            </CircleMarker>
          ))}
          {growth?.kind === 'population_change' && growth.features.map((f) => (
            // circle size grows with the % change (PCBS figures, not measured on the map)
            <CircleMarker key={`${version}-growth-${f.pcbs_code}`} center={[f.lat, f.lon]}
                          radius={8 + Math.min(30, Math.abs(f.percent))} bubblingMouseEvents={false}
                          pathOptions={{ color: '#fff', weight: 1.5, fillColor: '#7a3db8', fillOpacity: 0.7 }}>
              <Tooltip permanent direction="top">
                {pick(lang, f.name, f.name_en)}: {f.percent > 0 ? '+' : ''}{f.percent}%
              </Tooltip>
              <Popup>
                <div dir={lang === 'ar' ? 'rtl' : 'ltr'}>
                  <b>{pick(lang, f.name, f.name_en)}</b><br />
                  {t('growthPopup', { year: growth.year, p: f.percent, n: f.change.toLocaleString('en') })}
                </div>
              </Popup>
            </CircleMarker>
          ))}
          {pointLatLon && (
            <CircleMarker center={pointLatLon} radius={6} bubblingMouseEvents={false}
                          pathOptions={{ color: '#000', weight: 2, fillColor: '#ffd400', fillOpacity: 1 }}>
              <Tooltip>{t('legendPoint')}</Tooltip>
            </CircleMarker>
          )}
          <ZoomToArea bbox={studyArea?.bbox} />
          <ClickToChoosePoint onPoint={routeMode ? routeClick : onPoint} />
          <DrawingTools onPolygon={onPolygon} lang={lang} />
        </MapContainer>
        <RoutePanel on={routeMode} points={routePoints} asking={asking}
                    onToggle={() => setRouteMode((on) => !on)}
                    onAsk={onAskRoute} onClear={() => onRoutePoints({})} />
        <Legend official={official} site={site} />
        {busy && <div className="map-busy">{t('updatingArea')}</div>}
      </div>
    </div>
  )
}

/** A start (A) or end (B) of a route: a coloured dot with its letter. */
function RouteEnd({ lat, lon, color, label, name }:
  { lat: number; lon: number; color: string; label: string; name: string }) {
  return (
    <CircleMarker center={[lat, lon]} radius={9} bubblingMouseEvents={false}
                  pathOptions={{ color: '#000', weight: 2, fillColor: color, fillOpacity: 1 }}>
      <Tooltip permanent direction="top">{name ? `${label}: ${name}` : label}</Tooltip>
    </CircleMarker>
  )
}

/** The route button. When it is on, clicks on the map set A then B; then the user asks for the route. */
function RoutePanel({ on, points, asking, onToggle, onAsk, onClear }: {
  on: boolean; points: RoutePoints; asking: boolean
  onToggle: () => void; onAsk: () => void; onClear: () => void
}) {
  const { t } = useI18n()
  const ready = Boolean(points.start && points.end)
  const hint = !points.start ? t('routeHintStart') : !points.end ? t('routeHintEnd') : t('routeHintReady')
  return (
    <div className="route-panel">
      <button type="button" className={on ? 'primary' : ''} onClick={onToggle} aria-pressed={on}>
        {on ? t('routeButtonOff') : t('routeButton')}
      </button>
      {on && <div className="small">{hint}</div>}
      {(on || ready) && (
        <div className="route-actions">
          <button type="button" className="primary" disabled={!ready || asking} onClick={onAsk}>{t('routeAsk')}</button>
          <button type="button" disabled={!points.start && !points.end} onClick={onClear}>{t('routeClear')}</button>
        </div>
      )}
    </div>
  )
}

/** Zoom the map to the study area whenever it changes. */
function ZoomToArea({ bbox }: { bbox?: [number, number, number, number] }) {
  const map = useMap()
  const key = bbox?.join(',')
  useEffect(() => {
    if (bbox) map.fitBounds([[bbox[0], bbox[1]], [bbox[2], bbox[3]]], { padding: [24, 24] })
  }, [key]) // only when the area's box changes
  return null
}

/** A click on the map chooses a point (except while an area is being drawn). */
function ClickToChoosePoint({ onPoint }: { onPoint: (lat: number, lon: number) => void }) {
  const map = useMapEvents({
    click(e) {
      if (map.pm.globalDrawModeEnabled()) return // this click belongs to the drawing tool
      onPoint(e.latlng.lat, e.latlng.lng)
    },
  })
  return null
}

/** Buttons to draw a polygon or a rectangle; the drawn shape becomes the study area. */
function DrawingTools({ onPolygon, lang }: { onPolygon: (geometry: object) => void; lang: string }) {
  const map = useMap()
  const callback = useRef(onPolygon)
  useEffect(() => {
    callback.current = onPolygon
  }, [onPolygon])

  useEffect(() => {
    map.pm.addControls({
      position: 'topleft', drawPolygon: true, drawRectangle: true, drawMarker: false, drawCircleMarker: false,
      drawPolyline: false, drawCircle: false, drawText: false, editMode: false, dragMode: false,
      cutPolygon: false, removalMode: false, rotateMode: false,
    })
    map.on('pm:create', (e) => {
      const geometry = (e.layer as Polygon).toGeoJSON().geometry
      e.layer.remove() // the study area is drawn from the backend's answer instead
      callback.current(geometry)
    })
    return () => {
      map.off('pm:create')
      map.pm.removeControls()
    }
  }, [map])

  useEffect(() => {
    if (lang === 'ar') map.pm.setLang('ar' as 'en', GEOMAN_ARABIC, 'en')
    else map.pm.setLang('en')
  }, [map, lang])
  return null
}

/** The map key: closed by default (it covers part of the map); a button opens and closes it.
 *  When an official GeoMOLG layer is shown, its classes (up to 8) are listed with their colours. */
function Legend({ official, site }: { official?: OfficialLayer; site?: SiteLayer }) {
  const { t, lang } = useI18n()
  const [open, setOpen] = useState(false)
  if (!open) {
    return (
      <button type="button" className="legend legend-toggle" onClick={() => setOpen(true)} aria-expanded={false}>
        {t('legendShow')}
      </button>
    )
  }
  return (
    <div className="legend">
      <button type="button" className="legend-close" onClick={() => setOpen(false)}
              aria-label={t('legendHide')} aria-expanded>✕</button>
      <b>{t('legend')}</b>
      <div><span className="swatch outline" /> {t('legendArea')}</div>
      <div><span className="swatch served" /> {t('legendServed')}</div>
      <div><span className="swatch gap" /> {t('legendGap')}</div>
      <div><span className="swatch buildings" /> {t('legendBuildings')}</div>
      <div><span className="swatch roads" /> {t('legendRoads')}</div>
      <div><span className="swatch buffer" /> {t('legendBuffer')}</div>
      <div><span className="swatch route" /> {t('legendRoute')}</div>
      <div>
        <span className="dot dot-start" /> {t('legendRouteStart')} · <span className="dot dot-end" /> {t('legendRouteEnd')}
      </div>
      <div className="legend-types">
        {(Object.keys(TYPE_COLORS) as FacilityType[]).map((type) => (
          <span key={type}><span className={`dot dot-${type}`} /> {TYPE_NAMES[lang][type]}</span>
        ))}
      </div>
      <div className="small muted">{t('legendNote')}</div>
      {site && (
        <div>
          <b>{t('legendSite')}</b>
          {(['high', 'medium', 'low'] as const).map((label) => (
            <div key={label}>
              <span className="swatch" style={{ background: SITE_COLORS[label] }} /> {t(`siteLabel_${label}`)}
            </div>
          ))}
          <div><span className="dot" style={{ background: '#3b3b3b' }} /> {t('legendCompetitor')}</div>
        </div>
      )}
      {official && (
        <div>
          <b>{pick(lang, official.name_ar, official.name_en)}</b>
          {official.classes.slice(0, 8).map((c, i) => (
            <div key={c.category}>
              <span className="swatch" style={{ background: classColor(i) }} /> {pick(lang, c.category, c.category_en)}
            </div>
          ))}
          <div className="small muted">{t('legendOfficialNote')}</div>
        </div>
      )}
    </div>
  )
}
