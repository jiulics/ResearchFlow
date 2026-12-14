import { send } from '../shared'
import type { Mark } from '../reader/pdf'

export type PageLink = { paper_id: number; version_id: number; page: number }
export type Annotation = Mark & {
  reader_id: number
  paper_id: number
  title: string
  version_id: number | null
  current_version_id: number | null
  updated_at: string
}
export type Archive = {
  page: number
  page_size: number
  total: number
  paper_count: number
  items: Annotation[]
}

export function locationOf(item: Annotation) {
  return {
    path: '/reader/' + item.reader_id,
    query: { version: item.version_id, page: item.page, annotation: item.id },
  }
}
export function originOf(mark: Mark) {
  const source = mark.origin!
  return {
    path: '/reader/' + source.paper_id,
    query: { version: source.version_id, page: source.page, origin: mark.id },
  }
}

export function changeTags(ids: number[], tag: number, mode: 'add' | 'remove') {
  return send<{ changed: number }>('/annotations/batch-tags', {
    annotation_ids: ids,
    tag_id: tag,
    mode,
  })
}
