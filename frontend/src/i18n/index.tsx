// Languages: Arabic (default, right to left) and English (left to right).
// In a component:  const { t, lang, setLang } = useI18n()   then   t('send')  or  t('areaRadius', { r: 500 })
// <I18nProvider> (in main.tsx) keeps the chosen language, remembers it in the browser and sets
// <html lang dir>, so the whole page (and Tailwind's logical classes) switch direction.
import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import type { Lang } from '../types'
import { ar } from './ar'
import { en, type Dictionary } from './en'

export { EXAMPLES, governorateName, subtypeName, TYPE_NAMES } from './names'

const DICTIONARIES: Record<Lang, Dictionary> = { ar, en }
const STORAGE_KEY = 'palgis-lang'

export type TextKey = keyof Dictionary
export type Translate = (key: TextKey, params?: Record<string, string | number>) => string

/** A translate function for one language: replaces {name} placeholders with params. */
export function makeTranslate(lang: Lang): Translate {
  return (key, params) => {
    let text: string = DICTIONARIES[lang][key] ?? key
    for (const [name, value] of Object.entries(params ?? {})) {
      text = text.replaceAll(`{${name}}`, String(value))
    }
    return text
  }
}

/** Is `key` a text key? (for keys built from data, e.g. `server_${name}`) */
export function isTextKey(key: string): key is TextKey {
  return key in en
}

export interface I18n {
  lang: Lang
  dir: 'rtl' | 'ltr'
  t: Translate
  setLang: (lang: Lang) => void
}

export const I18nContext = createContext<I18n>({
  lang: 'ar', dir: 'rtl', t: makeTranslate('ar'), setLang: () => {},
})

export function useI18n(): I18n {
  return useContext(I18nContext)
}

function savedLanguage(): Lang {
  return localStorage.getItem(STORAGE_KEY) === 'en' ? 'en' : 'ar'
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>(savedLanguage)
  const dir = lang === 'ar' ? 'rtl' : 'ltr'

  useEffect(() => {
    document.documentElement.lang = lang
    document.documentElement.dir = dir
    localStorage.setItem(STORAGE_KEY, lang)
  }, [lang, dir])

  const value: I18n = useMemo(() => ({ lang, dir, t: makeTranslate(lang), setLang }), [lang, dir])
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>
}

/** A name in the current language, falling back to the other one. */
export function pick(lang: Lang, arabic?: string | null, english?: string | null): string {
  return (lang === 'en' ? english || arabic : arabic || english) || ''
}
