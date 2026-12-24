// Shapes of the data the backend sends (see backend/main.py and agent/tools.py).
import type { GeoJsonObject } from 'geojson'

export type Lang = 'ar' | 'en'
export type FacilityType = 'schools' | 'health' | 'pharmacies' | 'parks'
export const FACILITY_TYPES: FacilityType[] = ['schools', 'health', 'pharmacies', 'parks']

export interface Locality {
  pcbs_code: string
  name_ar: string
  name_en: string
  governorate: string
  lat: number
  lon: number
}

export interface Governorate {
  name_ar: string
  name_en: string
  region: 'WB' | 'GZ'   // West Bank or Gaza Strip
}

export interface Meta {
  localities: Locality[]
  governorates: Governorate[]
  facility_types: FacilityType[]
  default_gap_m: Record<FacilityType, number>
  sample_data: boolean
  servers: Record<string, string>
  model: string
  fallback_model: string
}

/** GET /api/status: each MCP server is "ok", "disabled" or "error: …"; the database "ok" or "error: …" */
export interface SystemStatus {
  servers: Record<string, string>
  database: string
  model: string
  fallback_model: string
}

export interface StudyArea {
  kind: 'locality' | 'point' | 'polygon'
  name: string          // Arabic
  name_en: string
  geometry: GeoJsonObject
  point: [number, number]                         // [lat, lon]
  radius_m: number | null
  bbox: [number, number, number, number]          // [min_lat, min_lon, max_lat, max_lon]
  approximate: boolean
  source: string        // "click", "drawn", or where the locality boundary comes from
  locality: { pcbs_code: string; name_ar: string; name_en: string; governorate: string } | null
}

export interface Facility {
  name: string
  name_en?: string
  type?: FacilityType
  subtype?: string
  lat: number
  lon: number
  distance_m?: number | null
  osm_id?: string
}

export type Layer =
  | { kind: 'area' }
  | { kind: 'point'; lat: number; lon: number }
  | { kind: 'served' | 'gap'; geojson: GeoJsonObject | null }
  | { kind: 'buildings' | 'roads' | 'buffer'; geojson: GeoJsonObject | null }
  | { kind: 'population_change'; year: string; features: PopulationChangePoint[] }
  | { kind: 'facilities'; facility_type: FacilityType; features: Facility[] }
  | { kind: 'route'; geojson: GeoJsonObject | null; start: RoutePlace; end: RoutePlace }
  | { kind: 'geomolg'; layer: string; name_ar: string; name_en: string; geometry: OfficialGeometry;
      geojson: GeoJsonObject | null; classes: OfficialClass[] }
  | { kind: 'site'; target: string; circle_m: number; geojson: GeoJsonObject | null; competitors: SiteCompetitor[] }

// ---- Site finder (geo/site_selection.py): ranked areas for opening a business
export type SiteCriterion = 'rules' | 'competition' | 'roads' | 'zoning' | 'buildings'
export const SITE_CRITERIA: SiteCriterion[] = ['rules', 'competition', 'roads', 'zoning', 'buildings']
export type SiteLabel = 'high' | 'medium' | 'low'
/** Why a criterion is not used: no data loaded, Gaza (no GeoMOLG), GeoMOLG down, or data for too few points */
export type SiteDropReason = 'not_loaded' | 'gaza' | 'geomolg_unavailable' | 'too_many_features' | 'too_few_points'

export interface SiteCompetitor { name: string; name_en: string; lat: number; lon: number }

/** One ranked place = a sample point (a row of the table). Distances in metres; values 0..1 (null = not used). */
export interface SiteRow {
  rank: number
  point_id: string
  score: number          // 0-100
  label: SiteLabel
  lat: number | null
  lon: number | null
  street: string | null
  street_en: string | null
  antecedent: string[]   // business categories of the best matching rule
  confidence: number      // weighted confidence of the best rule
  times_chance: number | null   // its lift / the same rule's lift in shuffled data
  antecedent_m: number    // the rule's farthest category is about this far (from its IDW weight)
  rule_businesses: number // city businesses with the whole rule within the radius
  rule_count: number
  competitor_m: number | null
  road_m: number | null
  main_zone: string | null
  zone_class: string | null
  building_percent: number | null
  values: Record<SiteCriterion, number | null>
  neutral: SiteCriterion[]   // no data for this place: valued 0.5
}

export interface SiteResult {
  id: number
  target: string
  area: AreaNames
  radius_m: number
  retried_radius: number | null
  sample_spacing_m: number | null
  downloaded: string
  dropped: Partial<Record<SiteCriterion, SiteDropReason>>
  eligible_count: number
  competitor_count: number
  rule_total: number
  preset: Record<SiteCriterion, number>
  weights: Record<SiteCriterion, number>
  weights_source: 'preset' | 'user'
  effective_weights: Record<SiteCriterion, number>
  population?: { value: number; year: number; data_type: string; source_title: string }
  gaza: boolean          // the area is in the Gaza Strip: population is a pre-war projection
  rule_source?: import('./features/associations/types').RuleSource   // where the rules were learned
  ranking: SiteRow[]
}

/** An official GeoMOLG layer (Ministry of Local Government): its shapes and its classes. */
export type OfficialGeometry = 'polygon' | 'line' | 'point'

/** One class of an official layer, e.g. a master-plan zone or Area C (English only when the layer has it). */
export interface OfficialClass {
  category: string
  category_en: string
}

/** A class of an official layer inside the study area (dunams and % for polygons, km for lines). */
export interface OfficialClassRow extends OfficialClass {
  count: number
  dunams?: number
  percent?: number | null
  km?: number
}

/** One value of an official layer at a point (field names come from GeoMOLG as they are). */
export interface OfficialPointRow {
  layer: string
  name_ar: string
  name_en: string
  field: string
  value: string | number
}

/** One end of a route: where it starts or ends (name is '' for a point set on the map). */
export interface RoutePlace {
  lat: number
  lon: number
  name: string
}

/** Route start (A) and end (B) set on the map, each [lat, lon]. */
export interface RoutePoints {
  start?: [number, number]
  end?: [number, number]
}

export interface PopulationChangePoint {
  pcbs_code: string
  name: string
  name_en: string
  lat: number
  lon: number
  percent: number
  change: number
}

export interface AreaNames {
  name_ar: string
  name_en: string
}

export interface FacilityRow {
  name: string
  name_en: string
  type: FacilityType
  subtype: string
  distance_m: number | null
}

export interface RateRow {
  pcbs_code: string
  locality_ar: string
  locality_en: string
  type: FacilityType
  count: number
  population: number | null
  population_year: string | null
  per_1000: number | null
}

export type Table =
  | { kind: 'facilities' | 'nearest'; facility_type: FacilityType | null; area: AreaNames; rows: FacilityRow[] }
  | { kind: 'gap'; facility_type: FacilityType; distance_m: number; area: AreaNames;
      rows: { indicator: string; value: number }[] }
  | { kind: 'rates'; rows: RateRow[] }
  | { kind: 'built_up'; area: AreaNames; rows: { indicator: string; value: number | null; road_class?: string }[] }
  | { kind: 'route'; distance_km: number; minutes: number; from: AreaNames; to: AreaNames;
      rows: { name: string; name_en: string; km: number }[] }
  | { kind: 'geomolg'; layer: string; geometry: OfficialGeometry; layer_name: AreaNames; area: AreaNames;
      rows: OfficialClassRow[] }
  | { kind: 'geomolg_point'; lat: number; lon: number; rows: OfficialPointRow[] }
  | { kind: 'site'; target: string; rows: SiteRow[] }

export type Chart =
  | { kind: 'population'; area: AreaNames; rows: { year: number; population: number }[] }
  | { kind: 'rates'; rows: RateRow[] }
  | { kind: 'population_change'; year: string; rows: { pcbs_code: string; locality: string; percent: number }[] }

export interface StatRow {
  indicator: string
  pcbs_code: string
  locality: string
  value: string | number
  unit: string
  year: string
  data_type: string
  source: string
  url: string
}

export interface Citation {
  text: string
  doc_id: string
  title_ar: string
  title_en: string
  issuer: string
  year: string
  page: number
  article: string
  source_url: string
}

export interface ToolLogEntry {
  time: string
  server: string
  tool: string
  inputs: string
  result: string
  duration_s: number
  reason?: string     // the model's own reason for this step (in the answer's language), may be ""
  why_ar?: string     // fixed reason for this step (agent/tool_reasons.py), shown when there is no reason
  why_en?: string
  step_ar?: string    // plain name of the step
  step_en?: string
}

export interface Message {
  role: 'user' | 'assistant'
  content: string
  notice?: string
  tool_log?: ToolLogEntry[]
  citations?: Citation[]
  seconds?: number
  has_report?: boolean
  report_id?: number   // this answer's report: GET /api/report/answer/{report_id}
  language?: Lang
  cached?: { created: string; hits: number } | null   // the answer is a saved result (agent/answer_cache.py)
}

export interface View {
  association?: import('./features/associations/types').AssociationResult
  site?: SiteResult
  layers?: Layer[]
  table?: Table
  chart?: Chart
  stats?: StatRow[]
  citations?: Citation[]
}

export interface AppState {
  study_area: StudyArea | null
  view: View
  messages: Message[]
  has_report: boolean
  default_radius_m: number
  route_points?: RoutePoints
}

export interface DocumentInfo {
  doc_id: string
  title_ar: string
  title_en: string
  issuer: string
  year: string
  doc_type: string
  municipality: string
  pages: number
  source_url: string
}
