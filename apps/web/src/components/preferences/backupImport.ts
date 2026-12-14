import { json } from '../../api/http'
import type { Backup } from '../../types/library'

export const countLabels = {
  projects: '项目',
  papers: '论文',
  runs: '实验',
  reports: '报告',
  notes: '笔记',
}

export type Preview = {
  version: number
  current_version: number
  size: number
  sha256: string
  ticket: string
  staged?: boolean
  counts: Record<keyof typeof countLabels, number>
}

export function inspectBackup(file: File) {
  const body = new FormData()
  body.append('file', file)
  return json<Preview>('/backups/import/preview', { method: 'POST', body })
}

export function confirmRestore(name: string) {
  return window.confirm(
    [
      '确认用「' + name + '」替换当前工作库？',
      '研流会先创建原库恢复点。当前标签页中未保存的笔记和报告草稿将被清除。',
      '请先保存工作，并关闭其他正在编辑的窗口。',
    ].join('\n\n'),
  )
}

export function restoreExternal(file: File, preview: Preview) {
  const body = new FormData()
  body.append('file', file)
  body.append('ticket', preview.ticket)
  body.append('sha256', preview.sha256)
  body.append('confirmed', 'restore')
  return json<{ previous: Backup }>('/backups/import/restore', { method: 'POST', body })
}
