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

export interface Meta {
  localities: Locality[]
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
  | { kind: 'facilities'; facility_type: FacilityType; features: Facility[] }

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
}

export interface Message {
  role: 'user' | 'assistant'
  content: string
  notice?: string
  tool_log?: ToolLogEntry[]
  citations?: Citation[]
  seconds?: number
  has_report?: boolean
  language?: Lang
}

export interface View {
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
