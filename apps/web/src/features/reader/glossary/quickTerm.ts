import { limit, parsePair, size } from './terms'

export type TermForm = { term: string; definition: string; hint: string }
type Occurrence = { line: number; definition: string; start: number; end: number }
type Plan = { matches: Occurrence[]; issue?: string; body?: string }

const controls = /[\p{Cc}\u2028\u2029]/u
const same = (a: string, b: string) => a.normalize('NFC') === b.normalize('NFC')

export function selectionHint(selection: string) {
  if (controls.test(selection)) return '选区有换行或特殊字符，请重新选词或手动填写。'
  if (size(selection.trim()) > 200) return '选区超过 200 字，请缩小选区或手动填写。'
  return ''
}

export function createForm(selection = ''): TermForm {
  const hint = selectionHint(selection)
  return { term: hint ? '' : selection.trim(), definition: '', hint }
}

function append(body: string, row: string) {
  if (!body || body === '\uFEFF') return body + row
  const ending = body.match(/(?:\r\n|\r|\n)$/)?.[0]
  if (ending) return body + row + ending
  const separator = body.match(/\r\n|\r|\n/)?.[0] ?? '\n'
  return body + separator + row
}

function locate(lines: string[], term: string) {
  const matches: Occurrence[] = []
  let tab = false
  // Capturing the separator lets us rebuild mixed CR, CRLF and LF text verbatim.
  for (let i = 0; i < lines.length; i += 2) {
    const pair = parsePair(lines[i])
    if (!pair) continue
    tab = pair.separator === '\t'
    if (same(pair.term, term)) matches.push({ ...pair, line: i / 2 + 1 })
  }
  return { matches, tab }
}

export function propose(body: string, input: string, value: string): Plan {
  const term = input.trim()
  const definition = value.trim()
  if (controls.test(input) || controls.test(value))
    return { matches: [], issue: '每项请填写一行文字，去掉制表符或其他控制字符。' }
  if (!term) return { matches: [] }
  const lines = body.split(/(\r\n|\r|\n)/)
  const { matches, tab } = locate(lines, term)
  if (matches.some((row) => same(row.definition, definition)))
    return { matches, issue: '已存在相同词条，无需重复添加。' }
  if (matches.length > 1) return { matches, issue: '有多行同名术语，请定位到需要修改的行再编辑。' }
  if (!definition) return { matches }

  let next: string
  if (matches.length) {
    const { line, start, end } = matches[0]
    const index = (line - 1) * 2
    const original = lines[index]
    lines[index] = original.slice(0, start) + definition + original.slice(end)
    next = lines.join('')
  } else {
    const separator = tab || term.includes('=') ? '\t' : ' = '
    next = append(body, term + separator + definition)
  }
  if (size(next) > limit)
    return { matches, issue: '加入后超过 16000 字，请精简术语内容或缩短译法。' }
  return { matches, body: next }
}
