import type { LocationQuery } from 'vue-router'
import { languages } from '../passageNote'

export type TranslationTarget = { language: string; phrase: string; digest: string }

export function translationTarget(
  query: LocationQuery,
  version: number,
  page: number,
): TranslationTarget | undefined {
  if (query.version !== String(version) || query.page !== String(page)) return
  if (query.paragraph || query.find || query.annotation || query.origin) return
  const { language, findTranslation: phrase, translationHash: digest } = query
  if (typeof language !== 'string' || !languages.includes(language)) return
  if (typeof digest !== 'string' || !/^[a-f0-9]{64}$/.test(digest)) return
  if (typeof phrase !== 'string' || !phrase.trim() || Array.from(phrase).length > 1000) return
  return { language, phrase, digest }
}
