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

async function samePrefix(old: Blob, bytes: Uint8Array) {
  if (old.size > bytes.length) return false
  const prior = new Uint8Array(await old.arrayBuffer())
  for (let i = 0; i < prior.length; i++) {
    if (prior[i] !== bytes[i]) return false
  }
  return true
}

// Read the selected File once. Even a paused snapshot must survive replacement on disk.
async function readBytes(file: File) {
  const { size, lastModified } = file
  if (size > maxLogBytes) throw new Error('单份训练日志上限为 10 MiB')
  const bytes = new Uint8Array(await file.arrayBuffer())
  if (bytes.length !== size || file.size !== size || file.lastModified !== lastModified)
    throw new Error('读取时文件发生变化，请稍后刷新。')
  return bytes
}

export async function readSnapshot(previous: Snapshot | undefined, file: File): Promise<Snapshot> {
  if (!/\.csv$/i.test(file.name)) throw new Error('请选择含 epoch 列的 CSV 训练日志')
  const bytes = await readBytes(file)
  const old = previous?.name === file.name ? previous : undefined
  const base = old && (await samePrefix(old.data, bytes)) ? old : undefined
  if (base && base.data.size === bytes.length)
    return base.modified === file.lastModified ? base : { ...base, modified: file.lastModified }
  const csv = appendCsv(base?.csv, bytes.subarray(base?.data.size ?? 0))
  const data = new Blob([bytes], { type: 'text/csv' })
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
