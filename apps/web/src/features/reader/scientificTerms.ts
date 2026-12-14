type Kind = '公式' | '引文' | '数值' | '缩写' | '标记'
export type TermDifference = {
  kind: Kind
  value: string
  count: number
  side: 'missing' | 'added'
}

// Horizontal spacing belongs to units. Never attach a letter from the next paragraph.
const space = String.raw`[^\S\r\n]*`
const label = String.raw`\(\s*\d+(?:\s*[a-zA-Z])?\s*\)|\d+\s*\(\s*[a-zA-Z]\s*\)`
const cite = String.raw`\[\s*\d+(?:\s*[,;-]\s*\d+)*\s*\]`
const raised = '⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻'
const lowered = '₀₁₂₃₄₅₆₇₈₉₊₋'
const signedDigits = String.raw`(?:[+-]${space})?\d+`
const scriptNumber = String.raw`(?:${signedDigits}|\{${space}${signedDigits}${space}\})`
const power = String.raw`(?:\^${space}${scriptNumber}|[${raised}]+)`
const script = String.raw`${space}(?:_${space}${scriptNumber}|[${lowered}]+|${power})`

const decimal = String.raw`(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|(?<![A-Za-z])\.\d+)`
const exponent = String.raw`${space}(?:[eE]${space}${signedDigits}|[x×·⋅]${space}10${space}${power}|${power})`
const value = String.raw`[+-]?${decimal}(?:${exponent})?`
const range = String.raw`(?:(?:${space}[%‰])?${space}(?:±|\+/-|[-~])${space}${value})?`
const prefix = '(?:da|[EPTGMkhdcmµunpf])?'
const symbol = '(?:Hz|Pa|Wb|mol|cd|lm|lx|rad|sr|Gy|Sv|Bq|eV|Wh|bit|bps|FLOPS?|[mgsAKWVFCHJNSTLΩB])'
const unit = String.raw`(?:${prefix}${symbol}|°[CF]|[℃℉]|dBm?|[KMGT]iB|rpm|fps|FPS|ppm|min|px|h)(?:${space}${power})?`
const compound = String.raw`${unit}(?:${space}[/·]${space}${unit}){0,3}(?![A-Za-z0-9_])`
const numeric = String.raw`${value}${range}(?:${space}(?:[%‰]|°(?![CF])|${compound}))?`

const metric = String.raw`(?:[a-z]?[A-Z]{1,6}|[A-Z][a-z][A-Z]{1,4})(?:${space}@${space})?${decimal}(?:${space}[-:]${space}${decimal})?(?![A-Za-z0-9_])`
const indexed = String.raw`[A-Za-z][A-Za-z0-9]*(?:${script}[A-Za-z0-9]*)*`
const term = String.raw`${metric}|(?:${indexed}|[α-ωΑ-Ωµ]${script}|[23]D)(?:[-/][A-Z0-9]+(?![A-Za-z0-9]))*`

// Stopping at another opener bounds scanning on OCR text with missing closing delimiters.
const display = String.raw`(?:equation|align|gather|multline)\*?`
const environment = String.raw`\\begin\{(?<env>${display})\}(?:(?!\\begin\{${display}\}).)*?\\end\{\k<env>\}`
const math = String.raw`\$\$.*?\$\$|\$[^$\n]+\$|\\\[(?:(?!\\\[).)*?\\\]|\\\((?:(?!\\\().)*?\\\)`
const scan = new RegExp(
  [
    '(?<marker>⟦[^⟦⟧\\n]+⟧)',
    `(?<formula>${environment}|${math}|${label})`,
    `(?<citation>${cite})`,
    `(?<term>${term})`,
    numeric,
  ].join('|'),
  'gs',
)

function kind(m: RegExpMatchArray): Kind | undefined {
  if (m.groups?.marker) return '标记'
  if (m.groups?.formula) return '公式'
  if (m.groups?.citation) return '引文'
  if (m.groups?.term) return /[A-Z].*[A-Z]|\d|[^\x00-\x7f]/.test(m[0]) ? '缩写' : undefined
  return '数值'
}

// Keep one UTF-16 code unit per input character so offsets still address the original text.
function typography(raw: string) {
  return raw
    .replace(/[！-～]/g, (c) => String.fromCharCode(c.charCodeAt(0) - 0xfee0))
    .replace(/【/g, '[')
    .replace(/】/g, ']')
    .replace(/、/g, ',')
    .replace(/[−‐‑‒–—﹣]/g, '-')
    .replace(/μ/g, 'µ')
}
const superscript = new RegExp('[' + raised + ']+', 'g')
const subscript = new RegExp('[' + lowered + ']+', 'g')
function canonical(token: string, group: Kind) {
  let key = token
    .replace(/\s+/g, '')
    .replace(superscript, (s) => '^' + s.normalize('NFKC'))
    .replace(subscript, (s) => '_' + s.normalize('NFKC'))
    .replace(/−/g, '-')
    .replace(/([_^])\{([+-]?\d+)\}/g, '$1$2')
  if (group === '引文') return key.slice(1, -1).split(/[,;]/).sort().join(',')
  if (group === '公式') return key.replace(/^(?:\$+|\\[[(])|(?:\$+|\\[\])])$/g, '')
  if (group === '数值')
    key = key
      .replace(/℃/g, '°C')
      .replace(/℉/g, '°F')
      .replace(/,/g, '')
      .replace(/\+\/-/g, '±')
      .replace(/(?:[x×·⋅]10\^|[eE])(?=[+-]?\d+)/g, 'e')
  return key
}

type Term = Omit<TermDifference, 'side'>
function tally(raw: string) {
  const counts = new Map<string, Term>()
  for (const match of typography(raw).matchAll(scan)) {
    const group = kind(match)
    if (!group) continue
    const key = group + ':' + canonical(match[0], group)
    const item = counts.get(key)
    if (item) item.count++
    else
      counts.set(key, {
        kind: group,
        value: raw.slice(match.index, match.index! + match[0].length),
        count: 1,
      })
  }
  return counts
}

export function differences(original: string, translated: string): TermDifference[] {
  if (original === translated) return []
  const before = tally(original)
  const after = tally(translated)
  const result: TermDifference[] = []
  for (const [id, item] of before) {
    const other = after.get(id)
    const count = item.count - (other?.count ?? 0)
    if (count > 0) result.push({ ...item, count, side: 'missing' })
    if (other) other.count -= item.count
  }
  for (const item of after.values()) if (item.count > 0) result.push({ ...item, side: 'added' })
  return result
}
