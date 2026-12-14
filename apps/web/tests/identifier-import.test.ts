import { afterEach, describe, expect, it, vi } from 'vitest'
import { libraryApi } from '../src/api/library'
import { previewIdentifiers } from '../src/components/papers/imports/identifiers'
import { useIdentifierImport } from '../src/composables/useIdentifierImport'
import type { Citation, Paper } from '../src/types/library'

describe('offline identifier preview', () => {
  it('recognizes mixed clipboard formats, deduplicates aliases and keeps explicit revisions', () => {
    const rows = previewIdentifiers(
      [
        'DOI： 10.5555/ABc，https://dx.doi.org/10.5555%2FABC?ref=x#part',
        '',
        'arXiv: 2501.01234V2; https://arxiv.org/pdf/2501.01234v2.pdf#p2',
        'arxiv.org/html/2501.01234v1 https://export.arxiv.org/abs/2501.01234/',
        '<https://arxiv.org/pdf/hep-th/9901001v4.pdf>\tarXiv:hep-th/9901001v4',
      ].join('\r\n'),
    )
    expect(rows.map(({ line, item, duplicateOf }) => [line, item?.value, duplicateOf])).toEqual([
      [1, '10.5555/abc', undefined],
      [1, '10.5555/abc', 1],
      [3, '2501.01234v2', undefined],
      [3, '2501.01234v2', 3],
      [4, '2501.01234v1', undefined],
      [4, '2501.01234', undefined],
      [5, 'hep-th/9901001v4', undefined],
      [5, 'hep-th/9901001v4', 5],
    ])
  })

  it('keeps punctuation in older DOI suffixes when splitting list separators', () => {
    const rows = previewIdentifiers('10.5555/(abc).doi:4;X,Y,10.5555/Next;arXiv:2401.00003v2')
    expect(rows.map((row) => row.item?.value)).toEqual([
      '10.5555/(abc).doi:4;x,y',
      '10.5555/next',
      '2401.00003v2',
    ])
  })

  it('annotates invalid rows without treating arbitrary URLs, query strings or broken escapes as IDs', () => {
    const bad = [
      'https://other.invalid/abs/2401.00001',
      'https://arxiv.org.invalid/pdf/2401.00001',
      'arxiv:2401.00001v0',
      '2413.00001v1',
      'hep-th/9900001v1',
      'doi.org/2401.00001',
      'doi.org/10.5555/%3',
      '10.5555/key?extra=abc',
      '10.123/x',
      '10.5555/' + 'a'.repeat(510),
    ]
    const rows = previewIdentifiers(bad.join('\n'))
    expect(rows.filter(({ item, issue }) => !item && !!issue).map((row) => row.raw)).toEqual(bad)
  })
})

function mockBatch() {
  vi.useFakeTimers()
  const reload = vi.fn(async () => {})
  const batch = useIdentifierImport(reload)
  const lookup = vi
    .spyOn(libraryApi, 'lookup')
    .mockImplementation(async (id) => ({ title: id }) as Citation)
  const save = vi.spyOn(libraryApi, 'paper').mockResolvedValue({ id: 1 } as Paper)
  return { batch, lookup, save, reload }
}

afterEach(() => {
  vi.restoreAllMocks()
  vi.useRealTimers()
})

describe('confirmed imports', () => {
  it('ignores invalid, duplicate and excluded entries and passes selected associations to the library', async () => {
    const { batch, lookup, save } = mockBatch()
    batch.identifiers.value = '10.5555/A\ndoi.org/10.5555/a\n2401.00001v2\ninvalid'
    expect(batch.selected.value).toHaveLength(2)
    batch.chooseAll()
    await expect(batch.importIds()).rejects.toThrow('至少一条')
    expect(lookup).not.toHaveBeenCalled()
    batch.chooseAll()
    batch.choose('arxiv:2401.00001v2', false)
    await expect(batch.importIds(2, 3, [4, 5])).resolves.toContain('跳过无效编号 1 项')
    expect(lookup.mock.calls).toEqual([['10.5555/a']])
    expect(save).toHaveBeenCalledWith({
      title: '10.5555/a',
      project_ids: [2],
      folder_ids: [3],
      tag_ids: [4, 5],
    })
  })

  it('retries only failed queries and keeps prior success when an equivalent link is pasted', async () => {
    const { batch, lookup, save, reload } = mockBatch()
    batch.identifiers.value = '10.5555/a\n10.5555/b'
    lookup
      .mockResolvedValueOnce({ title: 'a' } as Citation)
      .mockRejectedValueOnce(new Error('offline'))
    const first = expect(batch.importIds()).rejects.toThrow('还有 1 项')
    await vi.advanceTimersByTimeAsync(3099)
    expect(lookup).toHaveBeenCalledTimes(1)
    await vi.runAllTimersAsync()
    await first
    expect(batch.results.get('doi:10.5555/b')?.message).toContain('offline')
    batch.identifiers.value = 'doi.org/10.5555/A\n10.5555/b'
    const retry = batch.importIds()
    await vi.runAllTimersAsync()
    await expect(retry).resolves.toContain('新增 2 篇')
    expect(lookup.mock.calls).toEqual([['10.5555/a'], ['10.5555/b'], ['10.5555/b']])
    expect(save).toHaveBeenCalledTimes(2)
    expect(reload).toHaveBeenCalledTimes(2)
  })

  it('reuses resolved metadata after a local save failure with a corrected destination', async () => {
    const { batch, lookup, save } = mockBatch()
    batch.identifiers.value = '2401.00001v2'
    save.mockRejectedValueOnce(new Error('folder removed'))
    await expect(batch.importIds(1, 2)).rejects.toThrow('还有 1 项')
    batch.identifiers.value = 'arxiv.org/pdf/2401.00001v2.pdf'
    expect(batch.action.value).toBe('重试本地保存')
    await batch.importIds(1, 3)
    expect(save).toHaveBeenLastCalledWith(
      expect.objectContaining({ folder_ids: [3], title: '2401.00001v2' }),
    )
    expect(lookup).toHaveBeenCalledTimes(1)
  })

  it('stops during the interval and resumes without resubmitting an existing paper', async () => {
    const { batch, lookup, save } = mockBatch()
    batch.identifiers.value = '10.5555/a\n10.5555/b'
    save.mockResolvedValueOnce({ id: 7, duplicate: true } as Paper)
    const first = expect(batch.importIds()).rejects.toThrow('还有 1 项')
    await vi.advanceTimersByTimeAsync(5)
    batch.cancel()
    await first
    expect(lookup).toHaveBeenCalledTimes(1)
    expect(batch.results.get('doi:10.5555/a')?.phase).toBe('existing')
    const resumed = batch.importIds()
    await vi.runAllTimersAsync()
    await expect(resumed).resolves.toContain('新增 1 篇，重复 1 篇')
    expect(lookup.mock.calls).toEqual([['10.5555/a'], ['10.5555/b']])
  })
})
