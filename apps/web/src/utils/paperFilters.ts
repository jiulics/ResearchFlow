import type { LibraryFilters, Paper } from '../types/library'
import { statusLabel } from './display'

export function selectedTags(f: LibraryFilters) {
  const ids = [...(f.tags ?? [])]
  if (f.tag) ids.push(f.tag)
  return [...new Set(ids)].sort((a, b) => a - b)
}

export function readStatus(value: string) {
  return Object.hasOwn(statusLabel, value) ? (value as Paper['status']) : undefined
}

// One representation for sidebar shortcuts, existing collections and the filter editor.
export function canonicalFilters(f: LibraryFilters): LibraryFilters {
  const tags = selectedTags(f)
  const shortcut = readStatus(f.view)
  return {
    search: f.search,
    order: f.order,
    view: shortcut ? 'all' : f.view,
    status: f.status ?? shortcut,
    author: f.author?.trim() || undefined,
    year_from: f.year_from || undefined,
    year_to: f.year_to || undefined,
    project: f.project,
    folder: f.folder,
    tag: tags.length === 1 ? tags[0] : undefined,
    tags: tags.length > 1 ? tags : undefined,
  }
}
