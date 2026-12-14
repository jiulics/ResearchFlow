export type OcrIssue = { kind: 'decimal' | 'power' | 'letter'; start: number; end: number }

// The DOM collapses CRLF and CR. All other offsets remain UTF-16 indices into the original.
export function editorText(raw: string) {
  return raw.replace(/\r\n?/g, '\n')
}

// Avoid matching the tail of a model code such as ResNet-101 or a chemical formula.
const numbers = /(?<![\w.])(?<![A-Za-z_][-\/])[\dOIl]+(?:[^\S\r\n]*\.[^\S\r\n]*[\dOIl]+)?/g
const unit = /^(?:[kMGcmnuµμ]?(?:m|s|g|A|V|W|B|Pa|Hz)|dB|rpm|fps|px|min)(?!\w)/
const power =
  /^[^\S\r\n]*[xX][^\S\r\n]*10[^\S\r\n]*(?:[⁺⁻]?[⁰¹²³⁴⁵⁶⁷⁸⁹]|\^[^\S\r\n]*\{?[^\S\r\n]*[+−-]?[^\S\r\n]*\d)/

function inspectDigits(token: string, offset: number, result: OcrIssue[]) {
  for (const match of token.matchAll(/[OIl]+|[^\S\r\n]*\.[^\S\r\n]*/g)) {
    const position = match.index
    const stop = position + match[0].length
    const start = offset + position
    const end = offset + stop
    if (match[0].includes('.')) {
      if (match[0] !== '.') result.push({ kind: 'decimal', start, end })
    } else if (
      (position > 0 && stop < token.length) ||
      token[position - 1] === '.' ||
      token[stop] === '.'
    ) {
      // A trailing l may be a litre. Require digits on both sides or a decimal point.
      result.push({ kind: 'letter', start, end })
    }
  }
}

export function findOcrIssues(text: string): OcrIssue[] {
  const result: OcrIssue[] = []
  const normalized = text.replace(/[０-９ＸｘＯＩｌ．]/g, (c) =>
    String.fromCharCode(c.charCodeAt(0) - 0xfee0),
  )
  for (const match of normalized.matchAll(numbers)) {
    const token = match[0]
    if (!/\d/.test(token)) continue
    const stop = match.index + token.length
    const tail = normalized.slice(stop, stop + 48)
    const scientific = power.test(tail)
    if (!scientific && /^\w/.test(tail) && !unit.test(tail)) continue
    if (/[OIl\s]/.test(token)) inspectDigits(token, match.index, result)
    if (scientific) {
      const start = stop + tail.search(/[xX]/)
      result.push({ kind: 'power', start, end: start + 1 })
    }
  }
  return result
}
