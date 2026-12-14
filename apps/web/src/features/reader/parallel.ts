import type { Mark } from './pdf'
import { differences, type TermDifference } from './scientificTerms'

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

const labels = { 公式: '公式或编号', 引文: '引用', 数值: '数字', 缩写: '缩写', 标记: '标记' }

function summary(changes: TermDifference[], side: TermDifference['side']) {
  const values = changes
    .filter((item) => item.side === side)
    .map((item) => (item.count > 1 ? item.value + ' × ' + item.count : item.value))
  if (!values.length) return ''
  return (side === 'missing' ? '译文缺少 ' : '译文新增 ') + values.join('、')
}

export function issues(original: string, translated: string) {
  const changes = differences(original, translated)
  const notes: string[] = []
  const placeholder = /⟦\d+⟧/.test(translated)
  for (const [kind, label] of Object.entries(labels)) {
    if (kind === '标记' && placeholder) continue
    const group = changes.filter((item) => item.kind === kind)
    if (!group.length) continue
    const details = [summary(group, 'missing'), summary(group, 'added')]
    notes.push(label + '不一致。' + details.filter(Boolean).join('，'))
  }
  if (placeholder) notes.push('存在未替换的标记')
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
