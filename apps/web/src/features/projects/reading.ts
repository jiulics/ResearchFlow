import { errorText, json } from '../../api/http'
import type { Paper } from '../../types/library'
import { send } from '../shared'

type Position = { version: number; page: number }

// Keep the latest pending turn while a previous page is being saved.
export function useReadingPosition(id: number, report: (error: string) => void) {
  const path = (version: number) => '/projects/reading/' + id + '/' + version
  let pending: Position | undefined
  let active = false
  async function resume(paper: Paper, version: number, requested: number) {
    if (Number.isInteger(requested) && requested > 0) return requested
    if (paper.version_id === version) return paper.page
    const result = await json<{ page: number | null }>(path(version))
    return result.page ?? 1
  }
  async function record(version: number, page: number) {
    pending = { version, page }
    if (active) return
    active = true
    while (pending) {
      const next: Position = pending
      pending = undefined
      try {
        await send(path(next.version), { page: next.page }, 'PUT')
      } catch (e) {
        report(errorText(e))
      }
    }
    active = false
  }
  return { resume, record }
}
