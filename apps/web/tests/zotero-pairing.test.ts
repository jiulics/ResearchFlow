import { describe, expect, it } from 'vitest'
import { pairPdfs } from '../src/components/papers/imports/pairing'
import { incoming, reusable } from '../src/components/papers/imports/targets'
import type { Attachment, Reference, Batch } from '../src/components/papers/imports/preview'

function reference(fields: Partial<Reference>): Reference {
  return {
    title: 'Alpha study',
    year: null,
    doi: '',
    arxiv_id: '',
    id: null,
    trashed: false,
    filenames: [],
    ...fields,
  }
}

function pdf(fields: Partial<Attachment> = {}): Attachment {
  return {
    kind: 'pdf',
    sha256: 'unique',
    file: new File(['demo'], 'paper.pdf'),
    title: 'uncertain',
    dois: [],
    arxiv_ids: [],
    candidates: [],
    owner_id: null,
    index: 1,
    ...fields,
  }
}

function selected(entries: Reference[], pdfs: Attachment[]) {
  const batch: Batch = {
    books: [{ file: new File(['demo'], 'zotero.bib'), index: 0, entries }],
    pdfs,
  }
  return { batch, entries: incoming(batch), pairs: pairPdfs(pdfs, incoming(batch)) }
}

describe('locally selected Zotero attachments', () => {
  it('coalesces an existing record and the Zotero entry sharing a DOI', () => {
    const existing = reference({ id: 31, doi: '10.1234/a' })
    const { pairs } = selected([existing], [pdf({ dois: ['10.1234/A'], candidates: [existing] })])
    expect(pairs[0].hits).toHaveLength(1)
    expect(pairs[0].selected).toBe('entry-0-0')
    expect(pairs[0].message).toBe('DOI')
  })

  it('keeps explicit arXiv versions separate and flags conflicting evidence', () => {
    const old = reference({ arxiv_id: '2301.10001v1' })
    const revised = reference({ arxiv_id: '2301.10001v2' })
    const document = pdf({ arxiv_ids: [revised.arxiv_id] })
    expect(selected([old, revised], [document]).pairs[0].selected).toBe('entry-0-1')
    const sameTitle = { ...document, title: 'Ａlpha: Study' }
    expect(selected([old], [sameTitle]).pairs[0].selected).toBe('')
    const linked = { ...old, filenames: ['Paper.PDF'] }
    expect(selected([linked, revised], [document]).pairs[0].selected).toBe('')
  })

  it('never assigns a repeated basename by itself, but treats copies as one attachment', () => {
    const entry = reference({ filenames: ['paper.pdf'] })
    const copies = selected([entry], [pdf(), pdf()]).pairs
    expect(copies).toHaveLength(1)
    expect(copies[0].selected).toBe('entry-0-0')
    const distinct = selected([entry], [pdf(), pdf({ sha256: 'different' })])
    expect(distinct.pairs.map((pair) => pair.selected)).toEqual(['', ''])
    expect(selected([], [pdf({ candidates: [{ ...entry, id: 1 }] })]).pairs[0].selected).toBe('')
  })

  it('a matching hash always belongs to the original and trash cannot be reassigned', () => {
    const owner = reference({ id: 8 })
    const item = pdf({ owner_id: 8, candidates: [owner] })
    const source = reference({ filenames: ['paper.pdf'] })
    const { batch, entries, pairs } = selected([source], [item])
    expect(pairs[0].selected).toBe('paper-8')
    expect(reusable(batch, entries)[0].defaultId).toBe(8)
    const ambiguous = selected([source, source], [item])
    expect(reusable(ambiguous.batch, ambiguous.entries).map((item) => item.defaultId)).toEqual([
      0, 0,
    ])
    item.candidates[0].trashed = true
    expect(selected([source], [item]).pairs[0].selected).toBe('')
  })

  it('resolves 1,200 distinct entries by their exact normalized filenames and titles', () => {
    const entries = Array.from({ length: 1200 }, (_, index) =>
      reference({ title: 'Study ' + index }),
    )
    const pdfs = entries.map((_, index) =>
      pdf({
        index: index + 1,
        sha256: String(index),
        file: new File(['sample'], 'Study-' + index + '.PDF'),
      }),
    )
    const { pairs } = selected(entries, pdfs)
    expect(pairs.map((item) => item.selected)).toEqual(
      entries.map((_, index) => 'entry-0-' + index),
    )
  })
})
