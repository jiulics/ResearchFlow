// chrome.scripting serializes this function into an isolated world, without module scope.
export function readPaper(root = document, href = location.href) {
  const page = new URL(href)
  if (!['http:', 'https:'].includes(page.protocol)) throw new Error('Unsupported page')
  const meta = new Map()
  for (const item of root.querySelectorAll('meta[name], meta[property]')) {
    const key = (item.getAttribute('name') || item.getAttribute('property') || '').toLowerCase()
    const value = item.getAttribute('content')?.trim()
    if (!key || !value) continue
    if (!meta.has(key)) meta.set(key, [])
    meta.get(key).push(value)
  }
  function all(...keys) {
    for (const key of keys) if (meta.has(key)) return meta.get(key)
    return []
  }
  const first = (...keys) => all(...keys)[0] || ''
  const text = (selector) => root.querySelector(selector)?.textContent.trim() || ''
  const isArxiv = /(^|\.)arxiv\.org$/i.test(page.hostname)
  const isDoi = /^(?:dx\.)?doi\.org$/i.test(page.hostname)
  const identifiers = [
    ...all('citation_doi', 'prism.doi'),
    ...all('dc.identifier', 'dcterms.identifier'),
    isDoi ? page.pathname : '',
  ]
  const doi = identifiers.map((value) => value.match(/10\.\d{4,9}\/[^\s?#]+/i)?.[0]).find(Boolean)
  const arxiv = [
    ...all('citation_arxiv_id', 'arxiv_id'),
    ...all('dc.identifier', 'dcterms.identifier'),
    isArxiv ? page.pathname : '',
  ]
    .map(
      (value) =>
        value.match(
          /(?:^|arxiv:\s*|\/(?:abs|pdf|html)\/)((?:\d{4}\.\d{4,5}|[a-z.-]+\/\d{7})(?:v\d+)?)(?:\.pdf)?$/i,
        )?.[1],
    )
    .find(Boolean)
  const date = first(
    'citation_publication_date',
    'citation_date',
    'dc.date',
    'dcterms.issued',
    'prism.publicationdate',
    'article:published_time',
  )
  const title =
    first('citation_title', 'dc.title', 'dcterms.title', 'og:title') ||
    (isArxiv && text('h1.title').replace(/^title:\s*/i, '')) ||
    root.title.trim()
  const abstract =
    first('citation_abstract', 'dc.description', 'dcterms.abstract') ||
    (isArxiv && text('blockquote.abstract').replace(/^abstract:\s*/i, '')) ||
    first('og:description', 'description')
  return {
    title,
    authors: all('citation_author', 'dc.creator', 'dcterms.creator', 'author'),
    year: date.match(/\b(?:18|19|20|21)\d{2}\b/)?.[0] || '',
    journal: first('citation_journal_title', 'citation_conference_title', 'prism.publicationname'),
    doi: doi || '',
    arxiv_id: arxiv || '',
    abstract,
    // Do not copy URL credentials, query parameters or fragments into the inbox.
    url: page.origin + page.pathname,
  }
}
