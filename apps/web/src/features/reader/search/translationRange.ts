type Span = { start: number; end: number }

const cjk = /[\u3400-\u9fff]/
const space = /[\p{White_Space}\u001c-\u001f]/u

// Keep a UTF-16 offset for every character retained by the search service.
function inNormalizedText(value: string, phrase: string): Span | undefined {
  const offsets: number[] = []
  let text = ''
  let separator = -1
  for (let i = 0; i < value.length; i++) {
    const ch = value[i]
    if (ch === '\u00ad') continue
    if (space.test(ch)) {
      if (separator < 0) separator = i
      continue
    }
    if (separator >= 0 && text && !(cjk.test(text.at(-1)!) && cjk.test(ch))) {
      offsets.push(separator)
      text += ' '
    }
    separator = -1
    text += ch
    offsets.push(i)
  }
  const first = text.indexOf(phrase)
  if (first < 0) return
  return { start: offsets[first], end: offsets[first + phrase.length - 1] + 1 }
}

// One source glyph may expand to several letters (e.g. ﬁ), or several may compose into one.
function inOriginalText(value: string, span: Span): Span | undefined {
  const graphemes = new Intl.Segmenter(undefined, { granularity: 'grapheme' })
  let start = -1
  let cursor = 0
  for (const { segment, index } of graphemes.segment(value)) {
    cursor += segment.normalize('NFKC').length
    if (start < 0 && cursor > span.start) start = index
    if (cursor >= span.end) return { start, end: index + segment.length }
  }
}

export function translationRange(value: string, phrase: string): Span | undefined {
  if (!phrase) return
  const normalized = value.normalize('NFKC')
  const match = inNormalizedText(normalized, phrase)
  if (match && normalized !== value) return inOriginalText(value, match)
  return match
}
