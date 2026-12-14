import { describe, expect, it } from 'vitest'
import { appendCsv, type CsvState } from '../src/features/experiments/live/csv'
import { freeze, readSnapshot } from '../src/features/experiments/live/source'

const bytes = (text: string) => new TextEncoder().encode(text)
const log = (text: string) => new File([text], 'train.csv', { lastModified: 7 })

describe('live CSV', () => {
  it('resumes across UTF-8, quoted newlines, escaped quotes and CRLF boundaries', () => {
    const raw = bytes('\uFEFFepoch,"损失,""引号""",val\r\n0,"0\n",\r\n\r\n1,0.25,NaN\r\n2,0.')
    let state: CsvState | undefined
    for (const byte of raw) state = appendCsv(state, Uint8Array.of(byte))
    expect(state?.columns).toEqual(['epoch', '损失,"引号"', 'val'])
    expect(state?.rows).toEqual([
      { epoch: 0, line: 2, values: { '损失,"引号"': 0, val: null } },
      { epoch: 1, line: 5, values: { '损失,"引号"': 0.25, val: null } },
    ])
    expect(state?.pending).toEqual(bytes('2,0.'))
    expect(appendCsv(state, bytes('12,0\n')).rows[2].line).toBe(6)
  })

  it('rejects a malformed append without changing the previous rows or offset', async () => {
    const text = 'epoch,loss\n1,1\n'
    const view = await readSnapshot(undefined, log(text + '2,'))
    expect(view.offset).toBe(bytes(text).length)
    await expect(readSnapshot(view, log(text + '2,0\n1,4\n'))).rejects.toThrow('第 4 行')
    expect(view.csv.seen.size).toBe(1)
    expect(await freeze(view).text()).toBe(text)
    const next = await readSnapshot(view, log(text + '2,0\n'))
    expect(next.csv.rows[1].values.loss).toBe(0)
    expect(next.csv.rows[0]).toBe(view.csv.rows[0])
  })

  it('rechecks the middle of a same-size rewrite with a preserved timestamp', async () => {
    const text = 'epoch,x\n' + Array.from({ length: 600 }, (_, i) => i + ',1\n').join('')
    const original = await readSnapshot(undefined, log(text))
    const rewritten = text.replace('300,1\n', '300,2\n')
    const next = await readSnapshot(original, log(rewritten), true)
    expect(next.csv.rows[300].values.x).toBe(2)
    expect(await freeze(next).text()).toBe(rewritten)
  })

  it.each(['1e-500', 'NaN!', '0x1', 'Infinity'])('rejects invalid metric %s', (token) => {
    expect(() => appendCsv(undefined, bytes('epoch,x\n0,' + token + '\n'))).toThrow('第 2 行')
  })

  it('enforces the import size and format bounds', async () => {
    const oversized = new File([new Uint8Array(10 * 1024 * 1024 + 1)], 'train.csv')
    await expect(readSnapshot(undefined, oversized)).rejects.toThrow('10 MiB')
    await expect(readSnapshot(undefined, new File([], 'a.log'))).rejects.toThrow('CSV')
  })
})
