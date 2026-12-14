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
    isArxiv ? page.pathname : '',
    ...all('citation_arxiv_id', 'arxiv_id'),
    ...all('dc.identifier', 'dcterms.identifier'),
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
  // Keep identifiers that select a specific paper. Do not guess a signed URL without its key.
  function clean(url, pdf) {
    if (pdf && (!['http:', 'https:'].includes(url.protocol) || url.username || url.password))
      return ''
    const host = url.hostname.replace(/\.$/, '')
    if (
      pdf &&
      (!/^(?:[a-z0-9-]+\.)+[a-z][a-z0-9-]+$/.test(host) ||
        /\.(localhost|local|internal|lan|home\.arpa)$/.test(host) ||
        !['', '80', '443'].includes(url.port))
    )
      return ''
    const kept = new URLSearchParams()
    for (const [key, value] of url.searchParams) {
      if (/^(utm_|fbclid$|gclid$)/i.test(key)) continue
      const field =
        /^(id|article|articleid|article_id|arnumber|paperid|paper_id|doi|arxiv_id|pii|pmcid|pmid|pid|record|recordid|documentid|sequence|version|volume|issue|format|type|download|pdf)$/i
      if (field.test(key) && /^[a-z0-9._:()/+-]{1,240}$/i.test(value) && !value.includes('//')) {
        kept.append(key, value)
      } else if (pdf) return ''
    }
    if (pdf && url.pathname === '/' && !kept.size) return ''
    return url.origin + url.pathname + (kept.size ? '?' + kept : '')
  }

  function candidate(value) {
    if (!value?.trim() || /^\s*#/.test(value)) return ''
    try {
      return clean(new URL(value, root.baseURI || page.href), true)
    } catch {
      return ''
    }
  }

  function original() {
    for (const value of all('citation_pdf_url')) {
      const url = candidate(value)
      if (url) return url
    }
    if (isArxiv && arxiv) return 'https://arxiv.org/pdf/' + arxiv
    if (root.contentType === 'application/pdf' || /\.pdf$/i.test(page.pathname))
      return clean(page, true)
    const links = new Set()
    for (const item of root.querySelectorAll('link[rel~="alternate"][href], a[href]')) {
      if (item.closest?.('[hidden], [inert], [aria-hidden="true"], [aria-disabled="true"]'))
        continue
      if (item.tagName === 'A' && item.checkVisibility?.({ visibilityProperty: true }) === false)
        continue
      const label = (
        item.getAttribute('aria-label') ||
        item.getAttribute('title') ||
        item.textContent ||
        ''
      ).trim()
      const mime = (item.getAttribute('type') || '').toLowerCase()
      if (/supplement|appendix|supporting|附件|补充|附录/i.test(label)) continue
      const explicit =
        /^(?:(?:view|download|open|read|full[ -]?text|全文|查看|下载|阅读|原文)\s*){0,2}pdf(?:\s*[(（].*?[)）])?$/i
      if (mime !== 'application/pdf' && !(item.tagName === 'A' && explicit.test(label))) continue
      const link = candidate(item.getAttribute('href'))
      if (link && link !== clean(page, false)) links.add(link)
    }
    if (links.size === 1) return [...links][0]
    return arxiv ? 'https://arxiv.org/pdf/' + arxiv : ''
  }

  const pdf = original()
  return {
    title,
    authors: all('citation_author', 'dc.creator', 'dcterms.creator', 'author'),
    year: date.match(/\b(?:18|19|20|21)\d{2}\b/)?.[0] || '',
    journal: first('citation_journal_title', 'citation_conference_title', 'prism.publicationname'),
    doi: doi || '',
    arxiv_id: arxiv || '',
    abstract,
    url: clean(page, false),
    ...(pdf ? { pdf_url: pdf } : {}),
  }
}
