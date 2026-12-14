import type { Mark } from './pdf'

export type Paragraph = { original: string; rects: number[][]; column: 'left' | 'right' | 'body' }
export type Layout = {
  version_id: number
  page: number
  layout: 'double' | 'single' | 'ocr' | 'text'
  items: Paragraph[]
}
export const layoutNames = {
  double: '双栏 · 先左后右',
  single: '单栏',
  ocr: 'OCR 文字',
  text: '文字顺序',
}
export const columnNames = { left: '左栏', right: '右栏', body: '' }

const formula = String.raw`\\begin\{(?:equation|align)\*?\}.*?\\end\{(?:equation|align)\*?\}|\$\$.*?\$\$|\$[^$\n]+\$|\\\[.*?\\\]|\\\(.*?\\\)|\(\d+[a-z]?\)`
const citation = String.raw`\[\s*\d+(?:\s*[,;–-]\s*\d+)*\s*\]`
const number = String.raw`[+−-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?%?`

function tokens(value: string) {
  const matches = new RegExp('(' + formula + ')|(' + citation + ')|(' + number + ')', 'gs')
  const groups: string[][] = [[], [], []]
  for (const m of value.matchAll(matches)) {
    const index = m[1] ? 0 : m[2] ? 1 : 2
    groups[index].push(m[0].replace(/\s+/g, ''))
  }
  return groups.map((values) => values.sort().join('、'))
}
export function issues(original: string, translated: string) {
  const before = tokens(original)
  const after = tokens(translated)
  const notes: string[] = []
  for (const [i, label] of ['公式或编号', '引用', '数字'].entries()) {
    if (before[i] !== after[i])
      notes.push(label + '不一致。原文 ' + (before[i] || '无') + '，译文 ' + (after[i] || '无'))
  }
  if (/⟦\d+⟧/.test(translated)) notes.push('存在未替换的标记')
  return notes
}

export function anchor(item: Paragraph, page: number, index: number): Mark {
  return {
    id: -(index + 1),
    page,
    rects: item.rects,
    quote: item.original,
    kind: 'highlight',
    text: '',
    color: '#bcd6ff',
  }
}

export function parallelText(items: Paragraph[], source: string, draft: string) {
  if (!items.length || !source) return []
  const split = (text: string) => (items.length === 1 ? [text] : text.split(/\r?\n[ \t]*\r?\n/))
  const raw = split(source)
  if (raw.length !== items.length || items.some((item, i) => item.original !== raw[i])) return []
  const groups = split(draft)
  return groups.length === items.length ? groups : []
}
