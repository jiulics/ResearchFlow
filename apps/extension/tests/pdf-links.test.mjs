import assert from 'node:assert/strict'
import test from 'node:test'
import { readPaper } from '../extract.js'

function article(meta = {}, links = [], baseURI) {
  const entries = Object.entries(meta).map(([name, content]) => ({ name, content }))
  return {
    title: 'Synthetic research',
    querySelector: () => undefined,
    baseURI,
    querySelectorAll(selector) {
      return (selector.startsWith('meta') ? entries : links).map((attrs) => ({
        getAttribute: (key) => attrs[key] || null,
        tagName: attrs.tag || 'A',
        textContent: attrs.text || '',
        closest: () => attrs.hidden,
      }))
    },
  }
}

const source = 'https://journal.example.org/article?arnumber=71&utm_source=lab#overview'
const extract = Function('return (' + readPaper.toString() + ')')()
const candidate = (attributes) => extract(article({}, [attributes]), source).pdf_url

test('PDF metadata takes precedence and preserves paper-specific public keys', () => {
  const data = extract(
    article({ citation_pdf_url: '/stamp?arnumber=71&format=pdf&utm_term=test#p4' }, [
      { href: '/supplement.pdf', text: 'PDF' },
    ]),
    source,
  )
  assert.equal(data.url, 'https://journal.example.org/article?arnumber=71')
  assert.equal(data.pdf_url, 'https://journal.example.org/stamp?arnumber=71&format=pdf')
})

test('explicit visible article links, alternate MIME types and document bases', () => {
  assert.equal(
    candidate({ href: './paper.pdf', text: 'Download PDF' }),
    'https://journal.example.org/paper.pdf',
  )
  assert.equal(
    candidate({ href: '/read', type: 'application/pdf', tag: 'LINK', rel: 'alternate' }),
    'https://journal.example.org/read',
  )
  assert.equal(
    candidate({ href: '/open/1', 'aria-label': 'View PDF' }),
    'https://journal.example.org/open/1',
  )
  const data = extract(
    article({}, [{ href: 'raw.pdf', text: '全文 PDF' }], 'https://cdn.example.org/assets/'),
    source,
  )
  assert.equal(data.pdf_url, 'https://cdn.example.org/assets/raw.pdf')
  assert.equal(candidate({ href: '/pdf/supp.pdf', text: 'Supplementary PDF' }), undefined)
  assert.equal(candidate({ href: '/p.pdf', text: 'PDF', hidden: true }), undefined)
  assert.equal(candidate({ href: '/a.pdf', text: 'References' }), undefined)
  const ambiguous = article({}, [
    { href: '/a.pdf', text: 'PDF' },
    { href: '/b.pdf', text: 'PDF' },
  ])
  assert.equal(extract(ambiguous, source).pdf_url, undefined)
})

test('arXiv uses public versioned endpoints and keeps category prefixes', () => {
  for (const id of ['2401.00001v3', 'hep-th/9901001v1']) {
    assert.equal(
      extract(article(), 'https://arxiv.org/abs/' + id).pdf_url,
      'https://arxiv.org/pdf/' + id,
    )
    assert.equal(
      extract(article({ citation_arxiv_id: id }), source).pdf_url,
      'https://arxiv.org/pdf/' + id,
    )
  }
})

test('skip local addresses, private credentials, signed URLs and ambiguous query keys', () => {
  for (const unsafe of [
    'file:///document.pdf',
    'javascript:alert(1)',
    'https://name:secret@example.org/doc.pdf',
    'http://127.0.0.1/x.pdf',
    'http://localhost/x.pdf',
    'https://192.168.0.3/x.pdf',
    'http://[::1]/x.pdf',
    'https://notes.local/a.pdf',
    'https://example.org/a.pdf?signature=abc',
    'https://example.org/view?id=15&token=private',
    'https://example.org/view?piece=unrecognized',
    'https://example.org/file?doi=https://example.org/other',
  ]) {
    assert.equal(extract(article({ citation_pdf_url: unsafe }), source).pdf_url, undefined, unsafe)
  }
})
