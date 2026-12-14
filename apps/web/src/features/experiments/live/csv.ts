import type { Row } from '../../../types/experiment'

const numeric = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/

function number(value: string, line: number, key: string) {
  const token = value.trim()
  if (/^(?:nan|n\/a|null)?$/i.test(token)) return null
  const result = Number(token)
  const underflow = result === 0 && /[1-9]/.test(token.split(/e/i)[0])
  if (!numeric.test(token) || !Number.isFinite(result) || underflow)
    throw new Error(`第 ${line} 行的 ${key} 不是有效数值`)
  return result
}

function fields(raw: string, line: number) {
  const cells: string[] = []
  let value = ''
  let quoted = false
  let closed = false
  for (let i = 0; i < raw.length; i++) {
    const char = raw[i]
    if (quoted) {
      if (char !== '"') value += char
      else if (raw[i + 1] === '"') {
        value += '"'
        i++
      } else {
        quoted = false
        closed = true
      }
    } else if (char === ',') {
      cells.push(value)
      value = ''
      closed = false
    } else if (closed) throw new Error(`第 ${line} 行的引号位置无效`)
    else if (char === '"' && !value) quoted = true
    else value += char
  }
  if (quoted || raw.includes('\0')) throw new Error(`第 ${line} 行 CSV 格式错误`)
  cells.push(value)
  return cells
}

export type CsvState = {
  columns: string[]
  rows: Row[]
  seen: Set<number>
  pending: Uint8Array<ArrayBuffer>
  line: number
}

function observation(columns: string[], values: string[], line: number): Row {
  if (columns.length !== values.length)
    throw new Error(`第 ${line} 行需要 ${columns.length} 列，实际有 ${values.length} 列`)
  const token = values[columns.indexOf('epoch')].trim()
  const epoch = Number(token)
  if (!/^\d+$/.test(token) || !Number.isSafeInteger(epoch))
    throw new Error(`第 ${line} 行的 epoch 应为非负整数`)
  const metrics: Row['values'] = Object.create(null)
  columns.forEach((key, i) => {
    if (key !== 'epoch') metrics[key] = number(values[i], line, key)
  })
  return { epoch, line, values: metrics }
}

function parse(state: CsvState, raw: string) {
  if (!raw.trim()) return
  const cells = fields(raw, state.line)
  if (!state.columns.length) {
    const names = cells.map((s) => s.trim())
    if (!names.includes('epoch') || names.length < 2)
      throw new Error('表头须含 epoch 和至少一个指标')
    if (names.includes('') || new Set(names).size !== names.length)
      throw new Error('请检查空列或重复的列名')
    state.columns = names
    return
  }
  const row = observation(state.columns, cells, state.line)
  if (state.seen.has(row.epoch)) throw new Error(`第 ${row.line} 行的 epoch ${row.epoch} 重复`)
  state.seen.add(row.epoch)
  state.rows.push(row)
}

// Work in bytes so a split UTF-8 character or quoted field can be resumed exactly.
export function appendCsv(previous: CsvState | undefined, chunk: Uint8Array): CsvState {
  const data = new Uint8Array((previous?.pending.length ?? 0) + chunk.length)
  if (previous) data.set(previous.pending)
  data.set(chunk, previous?.pending.length ?? 0)
  const state: CsvState = {
    columns: previous?.columns ?? [],
    rows: previous?.rows.slice() ?? [],
    seen: new Set(previous?.seen),
    pending: new Uint8Array(),
    line: previous?.line ?? 1,
  }
  const decoder = new TextDecoder('utf-8', { fatal: true })
  let start = 0
  let quoted = false
  let line = state.line
  for (let i = 0; i < data.length; i++) {
    if (data[i] === 34) quoted = !quoted
    if (data[i] !== 10) continue
    line++
    if (quoted) continue
    const end = data[i - 1] === 13 ? i - 1 : i
    let raw: string
    try {
      raw = decoder.decode(data.subarray(start, end))
    } catch {
      throw new Error(`第 ${state.line} 行无法解码，请使用 UTF-8 CSV`)
    }
    parse(state, raw)
    state.line = line
    start = i + 1
  }
  state.pending = data.slice(start)
  return state
}
