import type { Stage } from '../remote/types'

export type Page<T> = { page: number; page_size: number; total: number; items: T[] }
export type ProjectOption = { id: number; name: string; archived: boolean }
export type Card = ProjectOption & {
  color: string
  description: string
  tags: string[]
  deleted_at: string | null
  updated_at: string
  paper_count: number
  run_count: number
  completed: number
  tasks: number
}
export type Reading = {
  id: number
  title: string
  version_id: number
  current_id: number
  page: number
  page_count: number
  filename: string
  updated_at: string
}
export type Task = {
  id: number
  title: string
  project_id: number | null
  project: string | null
  stage: string
  due: string | null
  done: boolean
}
export type RunItem = {
  id: number
  name: string
  dataset: string | null
  filename: string
  row_count: number
  created_at: string
}
export type JobItem = {
  id: string
  name: string
  state: Stage
  updated_at: string
  server: string | null
  server_id: number | null
  result_count: number
}
export type Kind = 'papers' | 'runs' | 'jobs' | 'plots' | 'notes' | 'reports'
export type Summary = {
  id: number | string
  name: string
  year?: number | null
  doi?: string
  arxiv_id?: string
  version_id?: number | null
  dataset?: string | null
  filename?: string
  row_count?: number
  state?: Stage
  server_id?: number | null
  server?: string | null
  updated_at?: string
  result_count?: number
  metric?: string
  version?: number
}
export type Overview = {
  stats: Record<'projects' | 'papers' | 'runs' | 'reading', number>
  reading: Reading[]
  runs: RunItem[]
  jobs: JobItem[]
  projects: ProjectOption[]
}
export type Home = {
  project: Card
  counts: Record<Kind, number>
  reading: Reading[]
  jobs: JobItem[]
}

export const names: Record<Kind, string> = {
  papers: '文献',
  runs: '实验',
  jobs: '训练任务',
  plots: '图表',
  notes: '笔记',
  reports: '报告',
}
