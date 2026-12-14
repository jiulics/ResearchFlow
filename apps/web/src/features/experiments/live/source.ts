import { appendCsv, type CsvState } from './csv'

export type Snapshot = {
  name: string
  data: Blob
  modified: number
  offset: number
  csv: CsvState
  update: string
  changedAt: string
}

export const maxLogBytes = 10 * 1024 * 1024
const sample = 1024

async function matches(old: Blob, file: File, start: number, end: number) {
  const [a, b] = await Promise.all(
    [old, file].map(async (blob) => new Uint8Array(await blob.slice(start, end).arrayBuffer())),
  )
  return a.length === b.length && a.every((n, i) => n === b[i])
}

// Probe both boundaries on append. Explicit refresh checks every retained byte.
async function samePrefix(old: Blob, file: File, verify: boolean) {
  if (old.size > file.size) return false
  if (verify || old.size <= 2 * sample || old.size === file.size)
    return matches(old, file, 0, old.size)
  return (
    (await matches(old, file, 0, sample)) && (await matches(old, file, old.size - sample, old.size))
  )
}

export async function readSnapshot(
  previous: Snapshot | undefined,
  file: File,
  verify = false,
): Promise<Snapshot> {
  if (!/\.csv$/i.test(file.name)) throw new Error('请选择含 epoch 列的 CSV 训练日志')
  if (file.size > maxLogBytes) throw new Error('单份训练日志上限为 10 MiB')
  const old = previous?.name === file.name ? previous : undefined
  if (!verify && old?.modified === file.lastModified && old.data.size === file.size) return old
  const base = old && (await samePrefix(old.data, file, verify)) ? old : undefined
  if (base && base.data.size === file.size) return { ...base, modified: file.lastModified }
  const chunk = new Uint8Array(await file.slice(base?.data.size ?? 0).arrayBuffer())
  const csv = appendCsv(base?.csv, chunk)
  const data = new Blob(base ? [base.data, chunk] : [chunk], { type: 'text/csv' })
  const offset = data.size - csv.pending.length
  const count = csv.rows.length - (base?.csv.rows.length ?? 0)
  let update = `已读取 ${count} 轮`
  if (base) update = count ? `新增 ${count} 轮` : '等待写完当前行'
  else if (old)
    update = file.size < old.data.size ? '日志已截断，已从头读取' : '日志已重写，已从头读取'
  return {
    name: file.name,
    modified: file.lastModified,
    data,
    csv,
    offset,
    update,
    changedAt: new Date().toLocaleTimeString('zh-CN'),
  }
}

export function freeze(view: Snapshot) {
  return new File([view.data.slice(0, view.offset)], view.name, { type: 'text/csv' })
}
