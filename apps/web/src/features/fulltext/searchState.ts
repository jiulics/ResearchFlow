import type { LocationQuery } from 'vue-router'
import { tabStorage } from '../../api/workspaceMode'
import type { LibraryFilters } from '../../types/library'
import { languages } from '../reader/passageNote'
import type { Page } from '../projects/models'

export type Source = 'original' | 'translation'
export type Search = { source: Source; language: string; q: string; page: number }
export type Hit = {
  paper_id: number
  version_id: number
  page: number
  title: string
  ocr: boolean
  before: string
  match: string
  after: string
  language?: string
  translation_hash?: string
}
type Coverage = { papers: number; pages: number; cached: number; empty: number; stale?: number }
export type Results = Page<Hit> & { coverage: Coverage }

const key = 'rf.draft.fulltext'
type Recent = { scope: string; search: Search }

function recent(): Recent[] {
  try {
    const entries = JSON.parse(tabStorage.getItem(key) ?? '[]')
    if (Array.isArray(entries)) return entries.filter((item) => item?.search)
  } catch {
    // Reader back navigation can always restore an explicit URL.
  }
  return []
}

export function remember(filters: LibraryFilters, search: Search) {
  const scope = JSON.stringify(filters)
  const previous = recent().filter((item) => item.scope !== scope)
  try {
    tabStorage.setItem(key, JSON.stringify([{ scope, search }, ...previous.slice(0, 7)]))
  } catch {
    // Search still works when the current tab cannot persist recent options.
  }
}

export function restore(params: LocationQuery, filters: LibraryFilters): Search {
  let input: LocationQuery | Search = params
  if (!['source', 'language', 'q', 'page'].some((name) => name in params)) {
    const scope = JSON.stringify(filters)
    input = recent().find((item) => item.scope === scope)?.search ?? params
  }
  const { q, source, language } = input
  const page = Number(input.page)
  return {
    q: typeof q === 'string' ? q.slice(0, 200).trim() : '',
    source: source === 'translation' ? source : 'original',
    language:
      typeof language === 'string' && languages.includes(language) ? language : languages[0],
    page: Number.isSafeInteger(page) && page > 0 && page <= 2147483647 ? page : 1,
  }
}

export function destination(item: Hit, query: string) {
  const location = { version: item.version_id, page: item.page }
  const target = item.language
    ? {
        findTranslation: item.match,
        language: item.language,
        translationHash: item.translation_hash,
      }
    : { find: query }
  return { path: '/reader/' + item.paper_id, query: { ...location, ...target } }
}
