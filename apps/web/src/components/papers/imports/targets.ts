import type { Batch, Reference } from './preview'

export type Target = {
  key: string
  record: Reference
  entry?: { book: number; index: number; name: string }
}

export type Reuse = { target: Target; options: Reference[]; defaultId: number }
export type Selections = Record<string, number>

export function titleKey(text: string) {
  return text
    .normalize('NFKC')
    .toLowerCase()
    .replace(/[^\p{L}\p{N}]/gu, '')
}

export function label(record: Reference) {
  return [record.title, record.year, record.doi, record.arxiv_id, record.id && '库内 #' + record.id]
    .filter(Boolean)
    .join(' · ')
}

export function describe(target: Target) {
  const { record, entry } = target
  const source = entry ? ' · ' + entry.name + ' 第 ' + (entry.index + 1) + ' 条' : ''
  return label(record) + source
}

export function libraryTarget(record: Reference): Target {
  return { key: 'paper-' + record.id, record }
}

export function incoming(batch: Batch) {
  return batch.books.flatMap((source) =>
    (source.entries ?? []).map((record, index): Target => ({
      key: 'entry-' + source.index + '-' + index,
      record,
      entry: { book: source.index, index, name: source.file.name },
    })),
  )
}

function compatible(first: Reference, second: Reference) {
  return (['doi', 'arxiv_id'] as const).every(
    (field) =>
      !first[field] || !second[field] || first[field].toLowerCase() === second[field].toLowerCase(),
  )
}

export function reusable(batch: Batch, entries: Target[]): Reuse[] {
  const owners = new Set(batch.pdfs.map((file) => file.owner_id))
  const counts = new Map<string, number>()
  for (const { record } of entries) {
    const key = titleKey(record.title)
    counts.set(key, (counts.get(key) ?? 0) + 1)
  }
  const groups = new Map<string, Map<number, Reference>>()
  for (const pdf of batch.pdfs) {
    for (const record of pdf.candidates) {
      if (!record.id || record.trashed) continue
      const key = titleKey(record.title)
      const options = groups.get(key) ?? new Map<number, Reference>()
      options.set(record.id, record)
      groups.set(key, options)
    }
  }
  const results: Reuse[] = []
  for (const target of entries) {
    const record = target.record
    if (record.id) continue
    const key = titleKey(record.title)
    const group = key && groups.get(key)
    if (!group) continue
    const options = [...group.values()].filter((option) => compatible(record, option))
    if (!options.length) continue
    const id = options.length === 1 && options[0].id
    const sameYear = !record.year || !options[0].year || record.year === options[0].year
    const defaultId = id && owners.has(id) && counts.get(key) === 1 && sameYear ? id : 0
    results.push({ target, options, defaultId })
  }
  return results
}

export function resolveEntries(entries: Target[], choices: Reuse[], selection: Selections) {
  const bindings = new Map<string, number>()
  for (const { target, defaultId } of choices) {
    const key = selection[target.key] ?? defaultId
    if (key) bindings.set(target.key, key)
  }
  return entries.map((target) => {
    const id = bindings.get(target.key)
    return id ? { ...target, record: { ...target.record, id } } : target
  })
}
