import type { CudaDevices } from './launch/cuda'

export type Profile = { id: number; name: string; host: string; username: string; port: number }
export type Usage = { used: number | null; total: number | null; free?: number | null }
export type Card = Usage & {
  index: string
  name: string
  util: number | null
  temperature_c?: number | null
  power_w?: number | null
  power_limit_w?: number | null
}
export type Sample = {
  sampled_at: string
  network?: {
    name: string
    rx_bytes_per_second: number | null
    tx_bytes_per_second: number | null
  }[]
  network_seconds?: number
  cpu: number | null
  memory: Usage
  disk: Usage
  gpus: Card[]
}
export type Action = 'refresh' | 'stop' | 'retry' | 'log' | 'detach'
export const stages = {
  preparing: '准备中',
  submitted: '已提交',
  running: '运行中',
  unknown: '待核对',
  missing: '服务记录缺失',
  detached: '已结束本地跟踪',
  stopped: '已停止',
  succeeded: '已完成',
  failed: '失败',
}
export type Stage = keyof typeof stages
export type JobResult = { run_id: number; relative_path: string; sha256: string }
export type Job = {
  id: string
  name: string
  template: string
  state: Stage
  directory: string
  argv: string[]
  files: Record<string, string>
  context?: {
    code_sha256?: string | null
    git_commit?: string
    environment?: Record<string, string>
    launch?: {
      requested: string
      unit_executable: string | null
      cuda_visible_devices: CudaDevices
    }
    code_source?: { base_job_id: string | null; reused_paths: string[] }
  }
  results?: JobResult[]
  message: string
  created_at: string
  retry_of: string | null
  events: { state: Stage; created_at: string; message: string }[]
}
export const endpoint = (server: Profile) => server.username + '@' + server.host + ':' + server.port
