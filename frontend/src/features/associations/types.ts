import type { StudyArea } from '../../types'

export interface Category { key: string; name_en: string; name_ar: string }
export interface AssociationOptions {
  categories: string[]
  radius_m: number          // neighbours within 250 / 500 / 1000 m, nearer ones weigh more (IDW)
  min_support: number
  min_confidence: number
  min_lift: number
  min_count: number
  target: string | null
}
export interface Rule {
  antecedent: string[]; consequent: string; count: number
  antecedent_count: number; consequent_count: number
  area_count?: number      // businesses of the study area with the whole rule within the radius
  times_chance?: number    // lift / the same rule's lift in shuffled data (city rules)
  support: number; confidence: number; lift: number; leverage: number
}
/** One mapped business of the study area: its IDW basket ({category: weight 0..1}). */
export interface BasketPoint { id: string; lat: number; lon: number; own: string[]; weights: Record<string, number> }
/** A sample point where a rule for the target matches and none is mapped within 100 m. */
export interface CandidatePoint { lat: number; lon: number; rule_index: number; strength: number }
export interface RuleSource {
  kind: 'cities' | 'local'
  min_population?: number
  population_year?: string
  cities?: { pcbs_code: string; name: string; name_en: string; population: number }[]
  basket_count: number
  shuffles?: number
  rules_before_chance_test?: number
}
export interface AssociationResult {
  status: 'ok' | 'data_required' | 'insufficient_data'
  rule_source?: RuleSource
  load_command?: string
  study_area: StudyArea
  snapshot?: { id: number; downloaded_at: string; imported_at: string; source: string }
  radius_m?: number; basket_count?: number; minimum_baskets?: number; clipped_to_coverage?: boolean
  parameters?: { min_support: number; min_confidence: number; min_lift: number; min_count: number; max_items: number }
  category_counts?: Record<string, number>
  rules?: Rule[]; points?: BasketPoint[]; target?: string | null
  candidates?: CandidatePoint[]; candidate_count?: number; sample_spacing_m?: number | null
}
