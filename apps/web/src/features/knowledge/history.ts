import { download } from '../shared'
import type { Draft } from './types'

export type Revision = {
  version: number
  title: string
  source_version: number | null
  created_at: string
  sha256: string
}

type RecordLink = {
  id: number
  missing?: boolean
  name?: string
  sha256?: string
}
type FileLink = RecordLink & { filename?: string }
type PaperLink = FileLink & {
  title?: string
  version_id?: number
  doi?: string
  year?: number
  authors?: string[]
}
type RunLink = FileLink & {
  dataset?: string
  seed?: number
  evaluation?: string
  metadata?: { link_seed?: number; resampling_seed?: number; code_version?: string }
}
type PlotLink = RecordLink & {
  version?: number
  metric?: string
  sources?: RecordLink[]
}
export type SourceSnapshot = {
  project: RecordLink | null
  tags: RecordLink[]
  papers: PaperLink[]
  cited_versions: FileLink[]
  runs: RunLink[]
  plots: PlotLink[]
  images: RecordLink[]
}
export type Snapshot = Revision & {
  document: Draft
  sources: SourceSnapshot
}

export const versionPath = (id: number, version: number) =>
  '/documents/' + id + '/versions/' + version

export function exportVersion(id: number, version: number, name: string, format: string) {
  return download(versionPath(id, version) + '/export?format=' + format, name + '.' + format)
}

export function localTime(timestamp: string) {
  return new Date(timestamp.replace(' ', 'T') + 'Z').toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  })
}
