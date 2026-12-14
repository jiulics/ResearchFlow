export type Run = {
  id: number
  name: string
  filename: string
  sha256: string
  dataset: string | null
  seed: number | null
  evaluation: string | null
  created_at: string
  row_count: number
  metrics: string[]
}

export type Row = { epoch: number; line: number; values: Record<string, number | null> }
export type Detail = Run & { rows: Row[] }
export type Source = {
  filename: string
  sha256: string
  epoch: number
  line: number
  column: number
  metric: string
  value: number | null
  raw_header: string
  raw_row: string
  raw_value: string
}

type ValidationMessage = { msg: string }

async function request(path: string, options?: RequestInit): Promise<Response> {
  const response = await fetch('/api' + path, { ...options, cache: 'no-store' }).catch(() => {
    throw new Error('无法连接本地服务，请检查服务是否已启动。')
  })
  if (!response.ok) {
    const { detail } = await response.json().catch(() => ({}))
    if (Array.isArray(detail)) throw new Error(detail.map((item: ValidationMessage) => item.msg).join('。'))
    throw new Error(typeof detail === 'string' ? detail : `本地服务返回错误（${response.status}），请刷新后重试。`)
  }
  return response
}

async function json<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await request(path, options)
  return response.json()
}

export const api = {
  list: () => json<Run[]>('/runs'),
  get: (id: number) => json<Detail>(`/runs/${id}`),
  import: (body: FormData) => json<Run>('/runs', { method: 'POST', body }),
  remove: (id: number) => request(`/runs/${id}`, { method: 'DELETE' }),
  source(id: number, epoch: number, metric: string) {
    const query = new URLSearchParams({ epoch: String(epoch), metric })
    return json<Source>(`/runs/${id}/source?${query}`)
  },
  async download(ids: number[], metric: string) {
    const query = new URLSearchParams({ metric })
    ids.forEach(id => query.append('run_id', String(id)))
    const response = await request(`/export.csv?${query}`)
    const link = document.createElement('a')
    link.href = URL.createObjectURL(await response.blob())
    link.download = 'researchflow-' + ids.join('-') + '.csv'
    document.body.append(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(link.href), 60_000)
  },
}

export function errorText(error: unknown) {
  return error instanceof Error ? error.message : '请求未完成，请重试。'
}
