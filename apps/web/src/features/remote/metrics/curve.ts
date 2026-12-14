import { appendCsv, type CsvState } from '../../experiments/live/csv'
import { digest } from '../digest'
import type { Job } from '../types'

type Checkpoint = { cursor: number; stamp: string; file_id: string }
type Receipt = {
  sha256: string
  length: number
  file_id: string
  signature: string
  observed_at: string
}
const labels = {
  initial: '首次读取',
  rotated: '文件已轮转，从头读取',
  rewritten: '文件已改写，从头读取',
  truncated: '文件已截短，从头读取',
}
export type Chunk = Checkpoint & {
  job: Job
  status: 'ok'
  reset_reason: keyof typeof labels | null
  size: number
  block: string
  receipt: Receipt
}
export type Sample = Chunk | { job: Job; status: 'missing' | 'changing' }
export type Curve = {
  data: Blob
  csv: CsvState
  pendingCsv?: CsvState
  checkpoint: Checkpoint
  receipt: Receipt
  size: number
  update: string
}

function decode(block: string) {
  const raw = atob(block)
  const bytes = new Uint8Array(raw.length)
  for (let i = 0; i < raw.length; i++) bytes[i] = raw.charCodeAt(i)
  return bytes
}

async function check(previous: Curve | undefined, data: Blob, chunk: Chunk) {
  const { cursor, file_id, stamp, receipt } = chunk
  if (
    data.size !== cursor ||
    file_id !== receipt.file_id ||
    (!chunk.reset_reason && previous?.checkpoint.file_id !== file_id)
  )
    throw new Error('文件标识或字节偏移已变化，请重新读取')
  const hash = data === previous?.data ? previous.checkpoint.stamp : await digest(data)
  if (hash !== stamp) throw new Error('收到的指标文件校验失败，请重新读取')
  const complete =
    receipt.length === cursor
      ? hash
      : receipt.length === previous?.receipt.length
        ? previous.receipt.sha256
        : await digest(data.slice(0, receipt.length))
  if (complete !== receipt.sha256) throw new Error('完整记录与预览凭据不一致，请重新读取')
}

export async function merge(previous: Curve | undefined, chunk: Chunk): Promise<Curve> {
  const base = chunk.reset_reason ? undefined : previous
  const { cursor, stamp, file_id, receipt, size } = chunk
  const bytes = decode(chunk.block)
  const changed = !base || bytes.length > 0
  const data = changed ? new Blob(base ? [base.data, bytes] : [bytes]) : base.data
  await check(base, data, chunk)
  const previousCsv = base?.pendingCsv ?? base?.csv
  const parsed = changed ? appendCsv(previousCsv, bytes) : previousCsv!
  // A successful service may close the file without a final newline. Keep original bytes.
  const pendingCsv =
    receipt.length === cursor && parsed.pending.length && chunk.job.state === 'succeeded'
      ? parsed
      : undefined
  const csv = pendingCsv ? appendCsv(parsed, new Uint8Array([10])) : parsed
  if (receipt.length !== cursor - csv.pending.length)
    throw new Error('未能核对完整记录边界，请重新读取')
  const count = csv.rows.length - (base?.csv.rows.length ?? 0)
  const update = chunk.reset_reason
    ? labels[chunk.reset_reason]
    : count
      ? '新增 ' + count + ' 轮'
      : '暂无新增记录'
  return { data, csv, pendingCsv, checkpoint: { cursor, stamp, file_id }, receipt, size, update }
}
