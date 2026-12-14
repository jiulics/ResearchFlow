import { expect, it } from 'vitest'
import { pageDifferences, paragraphRange } from '../src/features/reader/review/pageDifferences'

it('catches swapped frequencies even when the page total is unchanged', () => {
  const changes = pageDifferences(
    'Band A: 4.8 GHz.\r\n \r\nBand B: 2.4 GHz.',
    'A 频段 2.4 GHz。\n\nB 频段 4.8 GHz。',
  )
  expect(changes.map((entry) => [entry.paragraph, entry.side, entry.value])).toEqual([
    [1, 'missing', '4.8 GHz'],
    [1, 'added', '2.4 GHz'],
    [2, 'missing', '2.4 GHz'],
    [2, 'added', '4.8 GHz'],
  ])
})

it('compares the whole page if a paragraph is split or joined', () => {
  expect(pageDifferences('4.8 GHz\n\n2.4 GHz', '2.4 GHz、4.8 GHz')).toEqual([])
  const notes = pageDifferences('4.8 GHz\n\n2.4 GHz', '2.4 GHz')
  expect(notes[0].paragraph).toBeUndefined()
  expect(notes[0].value).toBe('4.8 GHz')
})

it('preserves UTF-16 text ranges in a multiline correction', () => {
  const draft = '📝\n摘要\n  \n第三行\n\n文末'
  expect(paragraphRange(draft, 1)).toEqual({ start: 0, end: 5 })
  expect(paragraphRange(draft, 2)).toEqual({ start: 9, end: 12 })
  expect(paragraphRange(draft, 3)).toEqual({ start: 14, end: 16 })
  expect(paragraphRange(draft, 4)).toBeUndefined()
})
