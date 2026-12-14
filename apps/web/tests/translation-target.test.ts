import { describe, expect, it } from 'vitest'
import { translationTarget } from '../src/features/reader/search/translationTarget'
import { translationRange } from '../src/features/reader/search/translationRange'
import { textDigest } from '../src/features/reader/textDigest'
import { fingerprint } from '../src/features/reader/passageNote'

describe('translation links', () => {
  const link = {
    version: '4',
    page: '17',
    language: '中文',
    translationHash: 'b'.repeat(64),
    findTranslation: '结果',
  }
  it('only binds to the exact saved page and supported language', () => {
    expect(translationTarget(link, 4, 17)).toEqual({
      digest: link.translationHash,
      phrase: link.findTranslation,
      language: link.language,
    })
    expect(translationTarget(link, 4, 18)).toBeUndefined()
    expect(translationTarget(link, 5, 17)).toBeUndefined()
    for (const extra of [
      { page: ['17', '17'] },
      { version: ['4'] },
      { language: '中文译文' },
      { language: ['中文'] },
      { translationHash: 'b'.repeat(63) },
      { findTranslation: '' },
      { findTranslation: 'a'.repeat(1001) },
      { paragraph: '2' },
      { annotation: '9' },
      { origin: '3' },
      { find: 'abc' },
    ])
      expect(translationTarget({ ...link, ...extra }, 4, 17)).toBeUndefined()
  })

  it('hashes the exact bytes without changing the paragraph citation format', async () => {
    const spaced = ' A\r\n B '
    expect(await textDigest(spaced)).not.toEqual(await textDigest('A B'))
    expect(await fingerprint(spaced)).toEqual(await textDigest('A B'))
  })
})

describe('textarea offsets of the first search hit', () => {
  it.each([
    ['第 二\n 章 重 复。第二章', '第二章', '第 二\n 章'],
    ['统计 \n法\t\tand   data', '法 and data', '法\t\tand   data'],
    ['0.2%\u00ad ４.８ GHz', '4.8 GHz', '４.８ GHz'],
    ['标定 ＭＡＰ５０ 与 MAP50', 'MAP50', 'ＭＡＰ５０'],
    ['ﬁnal ﬂow', 'flow', 'ﬂow'],
    ['ﬁnal ﬂow', 'i', 'ﬁ'],
    ['数据📝 ℃ = 2', '°C', '℃'],
    ['e\u0301galité', 'ég', 'e\u0301g'],
    ['混合 A\u00adBC 中文', 'ABC', 'A\u00adBC'],
    ['𝙵1\nscore', 'F1 score', '𝙵1\nscore'],
    ['引用 [1]，\u0085[2]', '[1], [2]', '[1]，\u0085[2]'],
  ])('matches %s', (source, query, raw) => {
    const match = translationRange(source, query)
    expect(match).toEqual({ start: source.indexOf(raw), end: source.indexOf(raw) + raw.length })
  })
  it('does not guess when absent', () => {
    expect(translationRange('本文', '本项')).toBeUndefined()
    expect(translationRange('本文', '')).toBeUndefined()
  })
})
