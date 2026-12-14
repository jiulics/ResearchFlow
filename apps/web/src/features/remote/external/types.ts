export type Snapshot = {
  state: 'observed' | 'changed' | 'ended' | 'denied' | 'absent' | 'disconnected'
  sampled_at: string
  process_state?: string
  cpu?: number | null
  rss?: number
  threads?: number
  gpus?: { uuid: string; used_mib: number | null }[] | null
  log_status?: 'ok' | 'unreadable' | 'missing' | 'none'
}

export type Target = { name: string; pid: number; log_path: string }
export type Watch = Target & { id: number; created_at: string; latest: Snapshot }
export type Position = { cursor: number; file_id: string; stamp: string }
export type Chunk = Position & {
  log: string
  more: boolean
  reset_reason: 'initial' | 'rotated' | 'truncated' | 'rewritten' | null
}
export type Reading = { watch: Watch; chunk: Chunk | null }

export const endStates = ['ended', 'changed']

const phases: Record<string, string> = {
  R: '运行中',
  S: '休眠',
  D: '等待 I/O',
  T: '暂停',
  t: '跟踪暂停',
  I: '空闲',
}

export function status(sample: Snapshot) {
  if (sample.state === 'observed') {
    const code = sample.process_state || ''
    return (phases[code] || '已核对') + ' · ' + code
  }
  return {
    denied: '无法核对进程所属账号',
    changed: '主机或进程身份已变，已停止跟踪',
    ended: '原进程已结束，退出结果未知',
    absent: '原进程已退出或不可见',
    disconnected: '连接中断，等待核对',
  }[sample.state]
}

export function metric(value: number | null | undefined, unit: string) {
  return value == null ? '—' : value.toLocaleString() + unit
}

export function rss(sample: Snapshot) {
  return sample.rss == null ? '—' : (sample.rss / 2 ** 20).toFixed(1) + ' MiB'
}

export function tail(previous: string, chunk: Chunk) {
  const text = (chunk.reset_reason ? '' : previous) + chunk.log
  return text.slice(-65536).replace(/^[\uDC00-\uDFFF]/, '')
}
