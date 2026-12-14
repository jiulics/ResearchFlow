import type { LocationQuery } from 'vue-router'
import { blank, type Draft } from '../knowledge/types'
import { columnNames, type Layout, type Paragraph } from './parallel'

export const languages = ['中文', '英文', '日文', '德文', '法文']

export type Citation = {
  index: number
  digest: string
  language: string
}
export type NoteContext = {
  paperId: number
  title: string
  project: number | null
  language: string
}

export function citation(
  query: LocationQuery,
  version: number,
  page: number,
): Citation | undefined {
  const { paragraph, digest, language } = query
  if (Number(query.page) !== page || Number(query.version) !== version) return
  if (typeof paragraph !== 'string' || !/^[1-9]\d*$/.test(paragraph)) return
  if (typeof digest !== 'string' || !/^[a-f0-9]{64}$/.test(digest)) return
  if (typeof language !== 'string' || !languages.includes(language)) return
  return { index: Number(paragraph) - 1, digest, language }
}

export async function fingerprint(text: string) {
  const data = new TextEncoder().encode(text.normalize('NFC').replace(/\s+/g, ' ').trim())
  const hash = await crypto.subtle.digest('SHA-256', data)
  return Array.from(new Uint8Array(hash), (n) => n.toString(16).padStart(2, '0')).join('')
}

export async function findPassage(items: Paragraph[], ref: Citation) {
  const expected = items[ref.index]
  if (expected && (await fingerprint(expected.original)) === ref.digest) return ref.index
  // OCR edits can move the text. Only follow a moved passage if it has one match.
  let found = -1
  for (const [index, part] of items.entries()) {
    if (index === ref.index || (await fingerprint(part.original)) !== ref.digest) continue
    if (found !== -1) return -1
    found = index
  }
  return found
}

function quote(text: string) {
  return '> ' + text.trim().replace(/\r?\n/g, '\n> ')
}

export async function passageNote(
  context: NoteContext,
  layout: Layout,
  index: number,
  translation: string,
): Promise<Draft> {
  const { paperId, language, title, project } = context
  const { page, version_id: version, items } = layout
  const { original, column } = items[index]
  const query = new URLSearchParams({
    version: String(version),
    page: String(page),
    paragraph: String(index + 1),
    digest: await fingerprint(original),
    language,
  })
  const path = '/reader/' + paperId + '?' + query.toString()
  const origin = `PDF #${version} · 第 ${page} 页 · ${columnNames[column]}第 ${index + 1} 段`
  const body = [
    '## 原文',
    quote(original),
    '## ' + language + '译文',
    quote(translation),
    '## 阅读笔记',
    '',
  ].join('\n\n')
  return {
    ...blank('note'),
    title: title.slice(0, 425) + ' · ' + origin,
    body,
    papers: [paperId],
    project_id: project,
    evidence: [{ kind: 'paper', id: paperId, path, label: title + ' · ' + origin, text: original }],
  }
}
