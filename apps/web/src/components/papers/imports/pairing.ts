import { indexEntries, normalized, repeatedNames } from './candidateIndex'
import type { Attachment, Reference } from './preview'
import { libraryTarget, titleKey, type Target } from './targets'

export type Hit = { target: Target; reason: string; review: boolean }
export type Pair = {
  pdf: Attachment
  copies: Attachment[]
  hits: Hit[]
  selected: string
  message: string
}

function evidence(files: Attachment[], target: Target, repeated: Set<string>): Hit | undefined {
  const pdf = files[0]
  const record = target.record
  if (pdf.owner_id) {
    return record.id === pdf.owner_id
      ? { target, reason: 'SHA-256 相同，已在库中', review: false }
      : undefined
  }
  const reasons: string[] = []
  let review = false
  for (const [name, key, values] of [
    ['DOI', record.doi, pdf.dois],
    ['arXiv', record.arxiv_id, pdf.arxiv_ids],
  ] as const) {
    if (!key || !values.length) continue
    if (values.map(normalized).includes(normalized(key))) reasons.push(name)
    else review = true
    if (values.length > 1) review = true
  }
  const names = files.map(({ file }) => normalized(file.name))
  if (record.filenames.some((name) => names.includes(normalized(name)))) {
    reasons.push(target.entry ? '书目附件名' : '历史文件名')
  }
  const title = titleKey(record.title)
  if (title && !['untitled', 'document', '未命名'].includes(title)) {
    if (title === titleKey(pdf.title)) reasons.push('题名')
    else if (names.some((name) => titleKey(name.slice(0, -4)) === title))
      reasons.push('文件名与题名')
  }
  if (!reasons.length) return
  if (
    reasons.length === 1 &&
    (reasons[0] === '历史文件名' ||
      (reasons[0] === '书目附件名' && names.some((name) => repeated.has(name))))
  )
    review = true
  return { target, reason: reasons.join('、'), review }
}

function identity(record: Reference, fallback: string) {
  if (record.id) return 'paper-' + record.id
  if (record.doi || record.arxiv_id) return JSON.stringify([record.doi, record.arxiv_id])
  return fallback
}

function match(files: Attachment[], entries: Target[], repeated: Set<string>): Pair {
  const pdf = files[0]
  const existing = files.flatMap((doc) => doc.candidates.map(libraryTarget))
  const options = new Map<string, Hit>()
  for (const target of [...entries, ...existing]) {
    const hit = evidence(files, target, repeated)
    if (!hit) continue
    const key = identity(target.record, target.key)
    const prior = options.get(key)
    if (!prior) options.set(key, hit)
    else {
      if (!prior.reason.includes(hit.reason)) prior.reason += '、' + hit.reason
      prior.review ||= hit.review && hit.reason !== '历史文件名'
    }
  }
  const hits = [...options.values()]
  const first = hits[0]
  let message = ''
  if (hits.length > 1) message = '有多个候选，请指定一条'
  else if (first?.target.record.trashed) message = '匹配项在回收站，请跳过或先恢复文献'
  else if (first?.review) message = '标识符或文件名需要核对'
  else if (first) message = first.reason
  else message = '未找到匹配题录'
  const selected = !first
    ? 'new'
    : hits.length === 1 && !first.review && !first.target.record.trashed
      ? first.target.key
      : ''
  return { pdf, copies: files, hits, selected, message }
}

export function pairPdfs(pdfs: Attachment[], entries: Target[]) {
  const groups = new Map<string, Attachment[]>()
  for (const pdf of pdfs) {
    const copies = groups.get(pdf.sha256) ?? []
    copies.push(pdf)
    groups.set(pdf.sha256, copies)
  }
  const find = indexEntries(entries)
  const repeated = repeatedNames(pdfs)
  return [...groups.values()].map((files) => match(files, find(files), repeated))
}
