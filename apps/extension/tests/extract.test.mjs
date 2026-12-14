import assert from 'node:assert/strict'
import test from 'node:test'
import { readPaper } from '../extract.js'

function documentWith(tags, elements = {}) {
  return {
    title: 'Fallback',
    querySelectorAll: () =>
      tags.map(([name, content]) => ({
        getAttribute: (key) => ({ name, content })[key],
      })),
    querySelector: (selector) => elements[selector] && { textContent: elements[selector] },
  }
}

test('citation metadata preserves ordered authors and drops query credentials', () => {
  const page = documentWith([
    ['citation_title', 'Synthetic paper'],
    ['Citation_Author', 'Liu, Xia'],
    ['citation_author', 'Xu, Li'],
    ['citation_publication_date', '2024/12/12'],
    ['citation_doi', 'https://doi.org/10.5555/AbC'],
    ['citation_abstract', 'Synthetic abstract'],
    ['citation_conference_title', 'Demo'],
  ])
  assert.deepEqual(readPaper(page, 'https://example.org/p/1?token=discard#section'), {
    title: 'Synthetic paper',
    authors: ['Liu, Xia', 'Xu, Li'],
    year: '2024',
    journal: 'Demo',
    abstract: 'Synthetic abstract',
    doi: '10.5555/AbC',
    arxiv_id: '',
    url: 'https://example.org/p/1',
  })
})

test('arXiv versions survive extraction, including old category-based identifiers', () => {
  const page = documentWith([], {
    'h1.title': 'Title: Example',
    'blockquote.abstract': 'Abstract: Example summary',
  })
  const result = readPaper(page, 'https://arxiv.org/pdf/2401.99999v3.pdf#page=2')
  assert.equal(result.arxiv_id, '2401.99999v3')
  assert.equal(result.title, 'Example')
  assert.equal(result.abstract, 'Example summary')
  assert.equal(
    readPaper(page, 'https://arxiv.org/abs/hep-th/9901001v1').arxiv_id,
    'hep-th/9901001v1',
  )
  assert.equal(readPaper(page, 'https://example.org/abs/2401.99999').arxiv_id, '')
})

test('the injected function is self-contained, accepts DOI pages and rejects local URLs', () => {
  const injected = Function('return (' + readPaper.toString() + ')')()
  assert.equal(injected(documentWith([]), 'https://doi.org/10.5555/example').doi, '10.5555/example')
  assert.throws(() => injected(documentWith([]), 'file:///not-a-webpage'))
})
