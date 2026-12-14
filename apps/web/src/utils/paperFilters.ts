import type { LibraryFilters, Paper, Tag, Folder } from '../types/library'
import { descendants } from './folders'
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

export function matchingPapers(source: Paper[], f: LibraryFilters, folders: Folder[], tags: Tag[]) {
  const labels = new Map(tags.map((t) => [t.id, t.name]))
  const terms = f.search.trim().toLowerCase().split(/\s+/)
  const author = f.author?.toLowerCase()
  const folderIds = f.folder ? descendants(folders, f.folder) : undefined
  const required = selectedTags(f)
  const result = source.filter((p) => {
    if (f.view === 'favorite' && !p.favorite) return false
    if (f.view === 'inbox' && p.folder_ids.length) return false
    if (f.status && f.status !== p.status) return false
    if (author && !p.authors.some((name) => name.toLowerCase().includes(author))) return false
    if (f.year_from && (p.year === null || p.year < f.year_from)) return false
    if (f.year_to && (p.year === null || p.year > f.year_to)) return false
    if (f.project && !p.project_ids.includes(f.project)) return false
    if (folderIds && !p.folder_ids.some((id) => folderIds.has(id))) return false
    if (!required.every((id) => p.tag_ids.includes(id))) return false
    if (!terms[0]) return true
    const text = [
      p.title,
      ...p.authors,
      p.year,
      p.journal,
      p.doi,
      p.arxiv_id,
      p.abstract,
      p.notes,
      p.filename,
      ...p.tag_ids.map((id) => labels.get(id)),
    ]
      .join(' ')
      .toLowerCase()
    return terms.every((term) => text.includes(term))
  })
  if (f.order === 'year') result.sort((a, b) => (b.year || 0) - (a.year || 0))
  if (f.order === 'title') result.sort((a, b) => a.title.localeCompare(b.title, 'zh-CN'))
  return result
}
