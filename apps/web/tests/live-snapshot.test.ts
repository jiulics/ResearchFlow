import { createHash } from 'node:crypto'
import { describe, expect, it, vi } from 'vitest'
import { freeze, readSnapshot } from '../src/features/experiments/live/source'

const log = (text: string, lastModified = 10) => new File([text], 'results.csv', { lastModified })
const original = 'epoch,loss\n' + Array.from({ length: 700 }, (_, i) => i + ',0.10\n').join('')
const changed = original.replace('\n350,0.10\n', '\n350,0.95\n') + '700,0.50\n'
const sha = (text: string) => createHash('sha256').update(text).digest('hex')

describe('live snapshot integrity', () => {
  it('detects an interior correction followed by growth on an automatic poll', async () => {
    const before = await readSnapshot(undefined, log(original))
    const next = await readSnapshot(before, log(changed))
    expect(next.csv.rows[350].values.loss).toBe(0.95)
    expect(next.csv.rows[700].values.loss).toBe(0.5)
    expect(next.update).toContain('重写')
    expect(sha(await freeze(next).text())).toBe(sha(changed))
    expect(await freeze(before).text()).toBe(original)
  })

  it('reads one immutable byte buffer and parses only new rows on a true append', async () => {
    const before = await readSnapshot(undefined, log(original))
    const file = log(original + '700,0.02\n701,0.')
    const read = vi.spyOn(file, 'arrayBuffer')
    const slice = vi.spyOn(file, 'slice')
    const next = await readSnapshot(before, file)
    expect(read).toHaveBeenCalledTimes(1)
    expect(slice).not.toHaveBeenCalled()
    expect(next.csv.rows[350]).toBe(before.csv.rows[350])
    expect(next.update).toBe('新增 1 轮')
    expect(await freeze(next).text()).toBe(original + '700,0.02\n')
  })

  it('discards a short read and an invalidated File without changing the last snapshot', async () => {
    const before = await readSnapshot(undefined, log(original))
    const replacement = log(changed, 11)
    const unavailable = new DOMException('File changed', 'NotReadableError')
    vi.spyOn(replacement, 'arrayBuffer')
      .mockResolvedValueOnce(new TextEncoder().encode(original).buffer)
      .mockRejectedValueOnce(unavailable)
    await expect(readSnapshot(before, replacement)).rejects.toThrow('文件')
    await expect(readSnapshot(before, replacement)).rejects.toBe(unavailable)
    expect(await freeze(before).text()).toBe(original)
    const recovered = await readSnapshot(before, replacement)
    expect(await freeze(recovered).text()).toBe(changed)
  })
})
