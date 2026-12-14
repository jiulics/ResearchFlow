import { describe, expect, it } from 'vitest'
import { createForm, propose } from '../src/features/reader/glossary/quickTerm'
import { parsePair, review } from '../src/features/reader/glossary/terms'

describe('Quick glossary entries', () => {
  it('imports a short term without truncating a paragraph or picking one cell of a table', () => {
    expect(createForm('  Mean average precision  ').term).toBe('Mean average precision')
    expect(createForm('𠮷'.repeat(200)).term).toBe('𠮷'.repeat(200))
    for (const input of ['many\nlines', 'x\tone', 'x\u0000', '𠮷'.repeat(201)]) {
      const form = createForm(input)
      expect(form.term).toBe('')
      expect(form.hint).toMatch(/手动填写/)
    }
  })

  it.each([
    ['', 'seed = 种子'],
    ['\ufeff', '\ufeffseed = 种子'],
    ['自由文本', '自由文本\nseed = 种子'],
    ['自由文本\r\n', '自由文本\r\nseed = 种子\r\n'],
    ['其他\rA=B\r', '其他\rA=B\rseed = 种子\r'],
    ['x = y\n\n', 'x = y\n\nseed = 种子\n'],
    ['\ufeffx\ty  \r\n', '\ufeffx\ty  \r\nseed\t种子\r\n'],
    ['x = y\nz\t其他', 'x = y\nz\t其他\nseed\t种子'],
  ])('keeps existing bytes and line endings in %j', (body, expected) => {
    expect(propose(body, ' seed ', ' 种子 ').body).toBe(expected)
  })

  it('updates only the value, preserving whitespace, glyphs, free text and mixed endings', () => {
    const sample = '\ufeff  cafe\u0301 \t  旧译法   \r\n原文保留\n\nCount = 1 = 2\r'
    const result = propose(sample, 'café', '新译法')
    expect(result.matches).toMatchObject([{ line: 1, definition: '旧译法' }])
    expect(result.body).toBe(sample.replace('旧译法', '新译法'))
    expect(propose(sample, 'Count', '数量').body).toBe(sample.replace('1 = 2', '数量'))
  })

  it('shares syntax with the review panel and keeps formulas with equals signs unambiguous', () => {
    const formula = propose('', 'E = mc²', '质能方程')
    expect(formula.body).toBe('E = mc²\t质能方程')
    expect(review(formula.body!)).toMatchObject({ pairs: 1, free: 0 })
    expect(parsePair('x = y', true)).toBeUndefined()
    expect(parsePair('X\tY\tZ')).toBeUndefined()
    expect(parsePair(' count = 1 = 2 ')).toMatchObject({ term: 'count', definition: '1 = 2' })
    expect(propose('E = mc²\t质能方程', 'E = mc²', '质能方程').body).toBeUndefined()
  })

  it('prevents duplicates and ambiguous changes while preserving case differences', () => {
    const sample = 'AP = 平均精度\n注释\nAP\t平均准确率'
    expect(propose(sample, 'AP', '平均精度').issue).toContain('相同词条')
    expect(propose(sample, 'AP', '平均准确率').body).toBeUndefined()
    expect(propose(sample, 'ap', '另一含义').body).toBe(sample + '\nap\t另一含义')
    const result = propose(sample, 'AP', '新译法')
    expect(result.issue).toContain('多行同名')
    expect(result.matches.map((row) => row.line)).toEqual([1, 3])
    expect(result.body).toBeUndefined()
  })

  it.each([
    ['', 'b'],
    ['a', '  '],
    ['a\tb', '译法'],
    ['a', '译法\nX = Y'],
    ['A\u0000', 'B'],
  ])('cannot insert a partial or multi-line entry %j', (source, target) => {
    expect(propose('original', source, target).body).toBeUndefined()
  })

  it('counts unicode characters and allows replacement up to the project limit', () => {
    const text = '𠮷'.repeat(15994)
    expect(propose(text, 'x', 'y').body).toBe(text + '\nx = y')
    const full = text + '\nx = y'
    expect(propose(full, 'x', 'z').body).toBe(text + '\nx = z')
    expect(propose(full, 'x', 'zz').issue).toContain('16000')
    expect(propose(full, 'next', 'z').body).toBeUndefined()
  })
})
