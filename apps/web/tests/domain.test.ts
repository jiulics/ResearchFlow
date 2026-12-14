import { describe, it, expect } from 'vitest'
import { blank, templates } from '../src/features/knowledge/types'
import { localImage } from '../src/features/knowledge/media'
import { defaultModel } from '../src/features/shared'

describe('Workspace defaults', () => {
  it('creates independent draft relationships', () => {
    const a = blank('note'),
      b = blank('report')
    a.tags.push(1)
    a.runs.push(2)
    a.papers.push(3)
    expect([b.tags, b.runs, b.papers]).toEqual([[], [], []])
    expect(Object.keys(templates)).toContain('文献对比')
  })
  it('keeps generated captions on one line', () => {
    expect(localImage('图[1]\n草稿', 4).trim()).toBe('![图 1  草稿](rf-image:4)')
  })
  it('requires configuration before invoking a model', () => {
    expect(defaultModel().configured).toBe(false)
    expect(defaultModel().url).toMatch(/^http:\/\/127\.0\.0\.1:/)
  })
})
