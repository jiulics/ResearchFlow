import { describe, expect, it } from 'vitest'
import { citation, findPassage, passageNote } from '../src/features/reader/passageNote'
import type { Layout, Paragraph } from '../src/features/reader/parallel'

function paragraph(original: string): Paragraph {
  return { original, column: 'right', rects: [] }
}
const note = { title: 'Synthetic', paperId: 5, project: 2, language: '德文' }
const layout: Layout = {
  version_id: 4,
  page: 6,
  layout: 'double',
  items: [paragraph('Opening'), paragraph('Result 90% [3].')],
}
const makeDraft = () => passageNote(note, layout, 1, 'Ergebnis 90% [3].\nNeue Zeile.')
async function reference() {
  const result = await makeDraft()
  const url = new URL(result.evidence[0].path, 'http://localhost')
  return Object.fromEntries(url.searchParams)
}

describe('bilingual passage references', () => {
  it('keeps the quoted source and current translation together, with no paper text in the URL', async () => {
    const draft = await makeDraft()
    expect(draft).toMatchObject({ project_id: 2, papers: [5], kind: 'note' })
    expect(draft.title).toContain('PDF #4 · 第 6 页 · 右栏第 2 段')
    expect(draft.body).toContain('> Result 90% [3].')
    expect(draft.body).toContain('> Ergebnis 90% [3].\n> Neue Zeile.')
    expect(draft.evidence[0].path).not.toContain('Result')
    expect(draft.evidence[0].path).not.toContain('Ergebnis')
    const query = await reference()
    expect(query.digest).toMatch(/^[a-f0-9]{64}$/)
    expect(citation(query, 4, 6)).toMatchObject({ index: 1, language: '德文' })
    expect(citation(query, 3, 6)).toBeUndefined()
    expect(citation(query, 4, 7)).toBeUndefined()
    expect(citation({ ...query, paragraph: '0' }, 4, 6)).toBeUndefined()
    expect(citation({ ...query, digest: 'broken' }, 4, 6)).toBeUndefined()
  })

  it('uses the saved position to disambiguate repetitions, then accepts only one moved match', async () => {
    const ref = citation(await reference(), 4, 6)!
    const same = paragraph('Result  90%\n[3].')
    const edited = paragraph('Result 99% [3].')
    expect(await findPassage([same, same], ref)).toBe(1)
    expect(await findPassage([same, edited], ref)).toBe(0)
    expect(await findPassage([edited, edited], ref)).toBe(-1)
    expect(await findPassage([same, edited, same], ref)).toBe(-1)
  })
})
