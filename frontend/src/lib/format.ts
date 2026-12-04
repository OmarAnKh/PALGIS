// Numbers, distances, areas and times in the current language (Intl.NumberFormat).
// These functions only FORMAT numbers that came from the backend; they never calculate new
// figures (golden rule 2: distances, areas, rates and % come from the tools only).
import type { Lang } from '../types'

/** The team's choice for Arabic mode: false = Western digits (47,021), true = Arabic-Indic (٤٧٬٠٢١). */
export const USE_ARABIC_DIGITS = false

/** The locale code for Intl: "-u-nu-latn" asks for Western digits in Arabic. */
export function locale(lang: Lang): string {
  if (lang === 'en') return 'en'
  return USE_ARABIC_DIGITS ? 'ar-PS' : 'ar-PS-u-nu-latn'
}

/** 47021 -> "47,021" (at most `decimals` digits after the point). */
export function formatNumber(value: number, lang: Lang, decimals = 2): string {
  return new Intl.NumberFormat(locale(lang), { maximumFractionDigits: decimals }).format(value)
}

/** A clock time such as "14:05" from an ISO date-time string or a Date. */
export function formatTime(value: string | Date, lang: Lang): string {
  const date = typeof value === 'string' ? new Date(value) : value
  if (Number.isNaN(date.getTime())) return ''
  return new Intl.DateTimeFormat(locale(lang), { hour: '2-digit', minute: '2-digit' }).format(date)
}
