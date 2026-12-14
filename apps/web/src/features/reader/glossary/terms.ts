import { saveBlob } from '../../shared'

export type ImportPreview = {
  name: string
  tsv: boolean
  text: string
  replace: boolean
}
export const limit = 16000
export const size = (text: string) => Array.from(text).length
export function combine(body: string, preview: ImportPreview) {
  if (!body || preview.replace) return preview.text
  const newline = /[\r\n]$/.test(body) ? '' : '\n'
  return body + newline + preview.text.replace(/^\uFEFF/, '')
}

export async function readTerms(file: File): Promise<ImportPreview> {
  if (!/\.(txt|tsv)$/i.test(file.name)) throw new Error('请选择 .txt 或 .tsv 文件。')
  if (file.size > 4 * limit + 3) throw new Error('文件过大，请按每份最多 16000 字拆分。')
  let text: string
  const buffer = await file.arrayBuffer()
  try {
    // Keep an initial UTF-8 BOM in the text so an untouched import exports byte-for-byte.
    text = new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(buffer)
  } catch {
    throw new Error('文件编码无法识别，请另存为 UTF-8 后重试。')
  }
  if (text.includes('\0')) throw new Error('文件中含有非文本字符，请另存为 UTF-8。')
  if (!text.trim()) throw new Error('文件没有可导入的文字。')
  return { name: file.name, tsv: /\.tsv$/i.test(file.name), replace: false, text }
}

export function parsePair(line: string, strict = false) {
  const separator = line.includes('\t') ? '\t' : '='
  if (
    (strict && separator !== '\t') ||
    (separator === '\t' && line.indexOf('\t') !== line.lastIndexOf('\t'))
  )
    return
  const pos = line.indexOf(separator)
  if (pos < 1) return
  const term = line.slice(0, pos).trim()
  const rest = line.slice(pos + 1)
  const definition = rest.trim()
  if (!term || !definition) return
  const start = line.length - rest.trimStart().length
  return { term, definition, start, end: start + definition.length, separator }
}

export function review(text: string, strict = false) {
  const entries = new Map<string, Map<string, number>>()
  let conflicts = 0,
    duplicates = 0,
    free = 0,
    pairs = 0,
    invalid = 0
  const messages: string[] = []
  const malformed: number[] = []
  const lines = text.split(/\r\n|\r|\n/)
  for (const [i, line] of lines.entries()) {
    if (!line.trim()) continue
    const pair = parsePair(line, strict)
    if (!pair) {
      if (strict) {
        invalid++
        malformed.push(i + 1)
      } else free++
      continue
    }
    const term = pair.term.normalize('NFC')
    const definition = pair.definition.normalize('NFC')
    pairs++
    const seen = entries.get(term) ?? new Map<string, number>()
    const previous = seen.get(definition)
    if (previous) {
      duplicates++
      messages.push('第 ' + (i + 1) + ' 行与第 ' + previous + ' 行重复 · ' + term)
    } else {
      if (seen.size) {
        conflicts++
        const first = seen.values().next().value
        messages.push('第 ' + (i + 1) + ' 行与第 ' + first + ' 行的译法不同 · ' + term)
      }
      seen.set(definition, i + 1)
      entries.set(term, seen)
    }
  }
  return { pairs, free, duplicates, conflicts, invalid, malformed, messages, count: size(text) }
}

export function exportTerms(id: number, body: string, draft = false) {
  const extension = review(body, true).invalid || !body.trim() ? 'txt' : 'tsv'
  const name = 'project-' + id + (draft ? '-draft' : '-glossary') + '.' + extension
  saveBlob(new Blob([body], { type: 'text/plain;charset=utf-8' }), name)
}
