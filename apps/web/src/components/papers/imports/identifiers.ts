/** Offline parsing. Only a normalized identifier is sent to the lookup endpoint. */
export type Identifier = { kind: 'DOI' | 'arXiv'; value: string; key: string }
export type IdentifierLine = {
  line: number
  raw: string
  item?: Identifier
  duplicateOf?: number
  issue?: string
}

const doiLink = /^(?:https?:\/\/)?(?:dx\.)?doi\.org\//i
const arxivLink = /^(?:https?:\/\/)?(?:(?:www|export)\.)?arxiv\.org\/(?:abs|pdf|html)\//i
const doi = /^10\.\d{4,9}\/[^\s?#\p{C}]+$/u
const arxiv =
  /^(?:\d{2}(?:0[1-9]|1[0-2])\.\d{4,5}|[a-z][a-z.-]*\/\d{2}(?:0[1-9]|1[0-2])\d{3})(?:v[1-9]\d*)?$/i
const splitBefore =
  /[,; ]+(?=https?:\/\/|(?:dx\.)?doi\.org\/|(?:(?:www|export)\.)?arxiv\.org\/|doi:|arxiv:|10\.\d+\/|\d{4}\.\d{4,5}|[a-z.-]+\/\d{7})/i

function tokens(line: string) {
  const text = line.trim().replace(/(^|[\s,;，；、<])(doi|arxiv)\s*[:：]\s*/gi, '$1$2:')
  // Older DOI suffixes can contain semicolons, commas and balanced parentheses.
  return text
    .split(/[\t，；、]+|[,;]\s+/)
    .flatMap((part) => part.split(splitBefore))
    .map((item) => item.trim())
    .filter(Boolean)
}

function normalized(raw: string): Identifier | string {
  const text = raw.replace(/[。；，]$/u, '').replace(/^<(.+)>$/, '$1')
  const label = text.match(/^(doi|arxiv):/i)?.[1].toLowerCase()
  let value = text.replace(/^(doi|arxiv):/i, '')
  const resolver = doiLink.test(value) ? doiLink : arxivLink.test(value) ? arxivLink : undefined
  if (resolver) {
    try {
      value = decodeURIComponent(value.replace(resolver, '').split(/[?#]/, 1)[0])
    } catch {
      return '链接编码不完整'
    }
  } else if (value.includes('://')) {
    return '请使用 doi.org 或 arxiv.org 的原始链接'
  }
  if (value.includes('://')) return '链接中的编号无效'
  if (value.length > 512) return '编号超过 512 个字符'
  if (label !== 'arxiv' && resolver !== arxivLink && doi.test(value)) {
    const canonical = value.toLowerCase()
    return { kind: 'DOI', value: canonical, key: 'doi:' + canonical }
  }
  if (resolver === arxivLink) value = value.replace(/\/$/, '').replace(/\.pdf$/i, '')
  if (label !== 'doi' && resolver !== doiLink && arxiv.test(value)) {
    const canonical = value.replace(/V(\d+)$/, 'v$1')
    return { kind: 'arXiv', value: canonical, key: 'arxiv:' + canonical.toLowerCase() }
  }
  if (resolver === doiLink || label === 'doi' || value.startsWith('10.')) return 'DOI 格式不完整'
  if (resolver === arxivLink || label === 'arxiv' || /^\d{4}\./.test(value))
    return '请核对 arXiv 编号与版本'
  return '未识别的编号'
}

export function previewIdentifiers(text: string): IdentifierLine[] {
  const seen = new Map<string, number>()
  const result: IdentifierLine[] = []
  for (const [index, source] of text.split(/\r\n?|\n/).entries()) {
    const line = index + 1
    for (const raw of tokens(source)) {
      const item = normalized(raw)
      if (typeof item === 'string') result.push({ line, raw, issue: item })
      else {
        const duplicateOf = seen.get(item.key)
        result.push({ line, raw, item, duplicateOf })
        if (!duplicateOf) seen.set(item.key, line)
      }
    }
  }
  return result
}
