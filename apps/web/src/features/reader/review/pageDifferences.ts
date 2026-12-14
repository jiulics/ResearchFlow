import { differences, type TermDifference } from '../scientificTerms'

export type PageDifference = TermDifference & { paragraph?: number }
const boundary = /\r?\n[ \t]*\r?\n/

// Equal totals can hide a swap between two paragraphs. Only compare aligned groups.
export function pageDifferences(original: string, translation: string): PageDifference[] {
  if (original === translation) return []
  const source = original.split(boundary)
  const draft = translation.split(boundary)
  if (source.length < 2 || source.length !== draft.length) return differences(original, translation)
  return source.flatMap((part, index) =>
    differences(part, draft[index]).map((term) => ({ ...term, paragraph: index + 1 })),
  )
}

export function paragraphRange(value: string, number: number) {
  let start = 0
  let index = 1
  for (const match of value.matchAll(new RegExp(boundary, 'g'))) {
    if (index++ === number) return { start, end: match.index }
    start = match.index + match[0].length
  }
  if (index === number) return { start, end: value.length }
}
