import { send } from '../../../features/shared'
import type { Tag } from '../../../types/library'

export const labels = {
  papers: '文献',
  annotations: '批注',
  projects: '项目',
  notes: '笔记',
  reports: '报告',
  collections: '智能收藏夹',
}

type Impact = {
  source: number
  target: number
  overlap: number
  merged: number
  trashed: number
}
export type Preview = {
  source: Tag
  target: Tag
  counts: Record<keyof typeof labels, Impact>
  fingerprint: string
}

export function previewTags(source_id: number, target_id: number) {
  return send<Preview>('/tags/merge/preview', { source_id, target_id })
}

export function mergeTags(preview: Preview) {
  return send<Preview>('/tags/merge', {
    source_id: preview.source.id,
    target_id: preview.target.id,
    fingerprint: preview.fingerprint,
    confirmed: true,
  })
}
