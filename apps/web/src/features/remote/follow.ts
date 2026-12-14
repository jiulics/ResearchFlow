import { send } from '../shared'
import type { Job, Stage } from './types'

type Position = { cursor: number; stamp: string }
type Chunk = Position & { job: Job; log: string; reset: boolean; more: boolean }
export type LogView = Position & {
  id: string
  log: string
  more: boolean
  waiting: boolean
}

export function ended(state: Stage) {
  return ['succeeded', 'failed', 'stopped', 'detached'].includes(state)
}

export function manualOnly(state: Stage) {
  return state === 'missing' || state === 'detached'
}

export function canFollow(state: Stage, view: LogView) {
  return !manualOnly(state) && (!ended(state) || view.more || view.waiting)
}

export function current(id: string, prior?: LogView): LogView {
  return prior?.id === id
    ? prior
    : { id, cursor: 0, stamp: '', log: '', more: false, waiting: false }
}

export function append(previous: LogView, chunk: Chunk): LogView {
  const prefix = chunk.reset || previous.id !== chunk.job.id ? '' : previous.log
  // Avoid keeping an entire long-running training log in the desktop renderer.
  const log = (prefix + chunk.log).slice(-65536).replace(/^[\uDC00-\uDFFF]/, '')
  return {
    id: chunk.job.id,
    log,
    cursor: chunk.cursor,
    stamp: chunk.stamp,
    more: chunk.more,
    waiting: false,
  }
}

export async function follow(path: string, previous: LogView) {
  const { cursor, stamp } = previous
  const chunk = await send<Chunk>(path + '/follow', { cursor, stamp })
  return { job: chunk.job, view: append(previous, chunk) }
}
