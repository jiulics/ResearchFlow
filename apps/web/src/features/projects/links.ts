import { stages } from '../remote/types'
import type { Kind, Summary } from './models'

export function stamp(value?: string) {
  if (!value) return ''
  const iso = /^\d{4}-\d{2}-\d{2} /.test(value) ? value.replace(' ', 'T') + 'Z' : value
  return new Date(iso).toLocaleString('zh-CN', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  })
}

export function target(kind: Kind, row: Summary) {
  switch (kind) {
    case 'papers':
      return row.version_id ? '/reader/' + row.id : '/library?paper=' + row.id
    case 'runs':
      return '/experiments?run=' + row.id
    case 'plots':
      return '/plots?saved=' + row.id
    case 'reports':
      return '/reports?id=' + row.id
    case 'notes':
      return '/knowledge?id=' + row.id
    case 'jobs':
      return row.server_id
        ? '/servers?server=' + row.server_id + '&job=' + encodeURIComponent(row.id)
        : ''
  }
}

export function caption(kind: Kind, row: Summary) {
  switch (kind) {
    case 'papers':
      return [row.year, row.doi || row.arxiv_id, row.version_id ? 'PDF' : '书目']
        .filter(Boolean)
        .join(' · ')
    case 'runs':
      return (row.dataset || row.filename) + ' · ' + row.row_count + ' 轮'
    case 'plots':
      return 'v' + row.version + ' · ' + row.metric
    case 'jobs':
      return [
        row.server || '服务器配置已移除',
        String(row.id).slice(0, 8),
        row.state ? stages[row.state] : '',
        stamp(row.updated_at),
      ]
        .filter(Boolean)
        .join(' · ')
    default:
      return 'v' + row.version + ' · ' + stamp(row.updated_at)
  }
}
