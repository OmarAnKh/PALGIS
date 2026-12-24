import type { Geometry } from 'geojson'
import type { StudyArea } from '../../types'

export interface Category { key: string; name_en: string; name_ar: string }
export interface AssociationOptions {
  categories: string[]
  cell_size_m: number
  grid_shift: number
  min_support: number
  min_confidence: number
  min_lift: number
  min_count: number
  target: string | null
}
export interface Rule {
  antecedent: string[]; consequent: string; count: number
  antecedent_count: number; consequent_count: number
  area_count?: number   // cells of the study area where the whole rule is mapped (city rules)
  support: number; confidence: number; lift: number; leverage: number
}
export interface Cell {
  id: string; geometry: Geometry; items: string[]; object_count: number; nearest_target_m: number | null
}
export interface RuleSource {
  kind: 'cities' | 'local'
  min_population?: number
  population_year?: string
  cities?: { pcbs_code: string; name: string; name_en: string; population: number }[]
  cell_count: number
  empty_cell_count?: number
}
export interface AssociationResult {
  status: 'ok' | 'data_required' | 'insufficient_data'
  rule_source?: RuleSource
  load_command?: string
  study_area: StudyArea
  snapshot?: { id: number; downloaded_at: string; imported_at: string; source: string }
  cell_size_m?: number; grid_shift?: number; cell_count?: number; empty_cell_count?: number
  minimum_cells?: number; clipped_to_coverage?: boolean
  parameters?: { min_support: number; min_confidence: number; min_lift: number; min_count: number; max_items: number }
  category_counts?: Record<string, number>
  rules?: Rule[]; cells?: Cell[]; target?: string | null
  candidates?: { cell_id: string; rule_indices: number[]; nearest_target_m: number | null }[]
}
