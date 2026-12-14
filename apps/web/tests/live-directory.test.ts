import { describe, expect, it, vi } from 'vitest'
import {
  discover,
  discoverFiles,
  recent,
  type Directory,
  type Entry,
} from '../src/features/experiments/live/discovery'
import { maxLogBytes } from '../src/features/experiments/live/source'

function file(path: string, lastModified = 100) {
  const item = new File(['epoch,loss\n1,0.5\n'], path.split('/').at(-1)!, { lastModified })
  Object.defineProperty(item, 'webkitRelativePath', { value: path })
  return item
}
function link(data: File) {
  return { name: data.name, kind: 'file' as const, getFile: vi.fn(async () => data) }
}
function folder(name: string, entries: Entry[]): Directory {
  return {
    name,
    kind: 'directory',
    async *values() {
      yield* entries
    },
    async getDirectoryHandle(key: string) {
      const child = entries.find((entry) => entry.name === key)
      if (child?.kind !== 'directory') throw new Error('missing directory')
      return child
    },
    async getFileHandle(key: string) {
      const child = entries.find((entry) => entry.name === key)
      if (child?.kind !== 'file') throw new Error('missing file')
      return child
    },
  }
}

const signal = () => new AbortController().signal

describe('Local training directory discovery', () => {
  it('reads only eligible metadata and skips hidden directories, datasets and weights', async () => {
    const chosen = file('results.csv')
    const ignored = link(file('notes.csv'))
    const hidden = link(file('metrics.csv'))
    const large = file('history.csv')
    const broken = link(file('progress.csv'))
    broken.getFile.mockRejectedValue(new Error('permission denied'))
    const read = vi.spyOn(chosen, 'slice')
    Object.defineProperty(large, 'size', { value: maxLogBytes + 1 })
    const result = await discover(
      folder('selected', [
        link(chosen),
        ignored,
        broken,
        link(large),
        folder('weights', [hidden]),
        folder('datasets', [hidden]),
        folder('.private', [hidden]),
        folder('node_modules', [hidden]),
      ]),
      signal(),
    )
    expect(result.items.map((row) => row.path)).toEqual(['results.csv'])
    expect(result).toMatchObject({ oversized: 1, failed: 1, partial: false })
    expect(ignored.getFile).not.toHaveBeenCalled()
    expect(hidden.getFile).not.toHaveBeenCalled()
    expect(read).not.toHaveBeenCalled()
  })

  it('keeps same-named runs separate, resolves replacements and compares only rescanned entries', async () => {
    const older = link(file('results.csv', 100))
    const newest = link(file('results.csv', 200))
    const entries: Entry[] = [older]
    const selected = folder('runs', [folder('baseline', entries), folder('variant', [newest])])
    const first = await discover(selected, signal())
    const paths = first.items.map((entry) => entry.path)
    expect(paths).toEqual(['variant/results.csv', 'baseline/results.csv'])
    const current = first.items[1]
    if (!('reader' in current)) throw new Error('Expected a file-system reader')
    const replacement = link(file('results.csv', 300))
    entries[0] = replacement
    entries.push(link(file('train_metrics.csv', 250)))
    expect((await current.reader.getFile()).lastModified).toBe(300)
    expect(newest.getFile).toHaveBeenCalledTimes(1)
    const next = await discover(selected, signal(), first)
    expect(next.items.map((entry) => entry.change)).toEqual(['modified', 'added', undefined])
  })

  it('cancels before traversal, bounds matching files and never opens oversized subtrees', async () => {
    const controller = new AbortController()
    const log = link(file('results.csv'))
    controller.abort()
    await expect(discover(folder('runs', [log]), controller.signal)).rejects.toMatchObject({
      name: 'AbortError',
    })
    const children = Array.from({ length: 301 }, (_, i) => folder('exp-' + i, [log]))
    const batch = await discover(folder('runs', children), signal())
    expect(batch.partial).toBe(true)
    expect(batch.items.length).toBe(300)
    expect(log.getFile).toHaveBeenCalledTimes(300)
    let deep: Directory = folder('x', [log])
    for (let i = 0; i < 7; i++) deep = folder(String(i), [deep])
    const result = await discover(deep, signal())
    expect(result.partial).toBe(true)
    expect(result.items).toHaveLength(0)
    expect(log.getFile).toHaveBeenCalledTimes(300)
  })

  it('supports static folders, preserves relative context locally and measures recency at scan time', () => {
    const result = discoverFiles([
      file('root/A/metrics.CSV', 400000),
      file('root/B/metrics.csv', 900000),
      file('root/.local/metrics.csv'),
      file('root/A/notes.txt'),
      file('root/C/weights/model.pt'),
    ])
    expect(result.name).toBe('root')
    expect(result.items.map((item) => item.path)).toEqual(['B/metrics.csv', 'A/metrics.CSV'])
    expect(result.items.every((item) => 'file' in item)).toBe(true)
    expect(recent(result.items[0], 1200000)).toBe(true)
    expect(recent(result.items[1], 1200000)).toBe(false)
    expect(recent(result.items[0], 899999)).toBe(false)
  })
})
