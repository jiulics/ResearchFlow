import type { Attachment } from './preview'
import { titleKey, type Target } from './targets'

export function normalized(text: string) {
  return text.normalize('NFKC').toLowerCase()
}

// One index per selection avoids a full bibliography scan for every PDF.
export function indexEntries(entries: Target[]) {
  const groups = new Map<string, Target[]>()
  function add(field: string, value: string, target: Target) {
    if (!value) return
    const key = field + value
    const matches = groups.get(key) ?? []
    matches.push(target)
    groups.set(key, matches)
  }
  for (const target of entries) {
    const record = target.record
    if (record.id) add('id', String(record.id), target)
    add('title', titleKey(record.title), target)
    add('doi', normalized(record.doi), target)
    add('arxiv', normalized(record.arxiv_id), target)
    for (const name of record.filenames) add('name', normalized(name), target)
  }
  return (files: Attachment[]) => {
    const found = new Set<Target>()
    function find(field: string, value: string) {
      for (const item of groups.get(field + value) ?? []) found.add(item)
    }
    for (const pdf of files) {
      if (pdf.owner_id) find('id', String(pdf.owner_id))
      find('name', normalized(pdf.file.name))
      find('title', titleKey(pdf.title))
      find('title', titleKey(pdf.file.name.slice(0, -4)))
      for (const doi of pdf.dois) find('doi', normalized(doi))
      for (const arxiv of pdf.arxiv_ids) find('arxiv', normalized(arxiv))
    }
    return [...found]
  }
}

export function repeatedNames(pdfs: Attachment[]) {
  const byName = new Map<string, string>()
  const repeated = new Set<string>()
  for (const pdf of pdfs) {
    const name = normalized(pdf.file.name)
    const digest = byName.get(name)
    if (digest && digest !== pdf.sha256) repeated.add(name)
    byName.set(name, pdf.sha256)
  }
  return repeated
}
