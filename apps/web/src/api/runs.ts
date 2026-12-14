import type { Budget, Detail, Run, Source } from '../types/experiment'

import { request, json } from './http'
export const api = {
  list: () => json<Run[]>('/runs'),
  get: (id: number) => json<Detail>(`/runs/${id}`),
  import: (body: FormData) => json<Run>('/runs', { method: 'POST', body }),
  remove: (id: number) => request(`/runs/${id}`, { method: 'DELETE' }),
  source(id: number, epoch: number, metric: string) {
    const query = new URLSearchParams({ epoch: String(epoch), metric })
    return json<Source>(`/runs/${id}/source?${query}`)
  },
  async download(ids: number[], metric: string, budget?: Budget) {
    const query = new URLSearchParams({ metric })
    ids.forEach((id) => query.append('run_id', String(id)))
    if (budget) {
      budget.units.forEach((unit) => query.append('time_unit', unit))
      query.set('budget_seconds', String(budget.seconds))
    }
    const response = await request(`/export.csv?${query}`)
    const link = document.createElement('a')
    link.href = URL.createObjectURL(await response.blob())
    link.download = 'researchflow-' + ids.join('-') + (budget ? '-time.csv' : '.csv')
    document.body.append(link)
    link.click()
    link.remove()
    setTimeout(() => URL.revokeObjectURL(link.href), 60_000)
  },
}
