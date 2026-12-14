import { computed, shallowReactive } from 'vue'
import { json } from '../../../api/http'
import { isExample } from '../../../api/workspaceMode'
import { ended, manualOnly } from '../follow'
import type { Job, Profile, Stage } from '../types'

export type Reminder = {
  path: string
  id: string
  name: string
  serverId: number
  serverName: string
  state: Stage
  changed: number
  misses: number
  timer?: number
  request?: AbortController
}

const items = shallowReactive(new Map<string, Reminder>())
const interval = 30_000
type JobStatus = Pick<Job, 'id' | 'state'> & Partial<Pick<Job, 'message' | 'events'>>
type Listener = (serverId: number, job: JobStatus) => void
const listeners = new Set<Listener>()
const rank = (item: Reminder) =>
  ended(item.state) ? 2 : ['unknown', 'missing'].includes(item.state) ? 1 : 0
export const reminders = computed(() =>
  Array.from(items.values()).sort((a, b) => rank(b) - rank(a) || b.changed - a.changed),
)
export const jobPath = (serverId: number, id: string) => '/servers/' + serverId + '/jobs/' + id
export const enabled = (path: string) => items.has(path)

export function onRefresh(fn: Listener) {
  listeners.add(fn)
  return () => listeners.delete(fn)
}

function current(item: Reminder) {
  return items.get(item.path) === item
}

export function cancel(path: string) {
  const item = items.get(path)
  if (!item) return
  items.delete(path)
  window.clearTimeout(item.timer)
  item.request?.abort()
}

export function clearReminders(serverId?: number) {
  for (const item of items.values()) {
    if (serverId === undefined || item.serverId === serverId) cancel(item.path)
  }
}

function schedule(item: Reminder, delay: number) {
  if (ended(item.state) || item.state === 'missing') return
  item.timer = window.setTimeout(() => void check(item), delay)
}

export function enable(serverId: number, serverName: string, job: Job) {
  const path = jobPath(serverId, job.id)
  if (isExample || ended(job.state) || job.state === 'missing' || enabled(path)) return
  const item: Reminder = {
    path,
    id: job.id,
    name: job.name,
    serverId,
    serverName,
    state: job.state,
    changed: Date.now(),
    misses: 0,
  }
  items.set(path, item)
  schedule(item, interval)
}

function update(item: Reminder, state: Stage) {
  if (!current(item)) return
  if (state === 'detached') return cancel(item.path)
  window.clearTimeout(item.timer)
  const misses = state === 'unknown' ? item.misses + 1 : 0
  const next = {
    ...item,
    state,
    misses,
    timer: undefined,
    request: undefined,
    changed: state === item.state ? item.changed : Date.now(),
  }
  items.set(item.path, next)
  schedule(next, interval * 2 ** Math.min(2, misses))
}

export function reconcile(serverId: number, job: Job) {
  const item = items.get(jobPath(serverId, job.id))
  if (!item || item.state === job.state || ended(item.state)) return
  if (manualOnly(item.state) || manualOnly(job.state) || ended(job.state)) {
    item.request?.abort()
    update(item, job.state)
  }
}

async function unavailable(item: Reminder) {
  const profiles = await json<Profile[]>('/servers').catch(() => null)
  if (!current(item)) return
  if (profiles && !profiles.some((p) => p.id === item.serverId)) {
    clearReminders(item.serverId)
    return
  }
  update(item, 'unknown')
  for (const fn of listeners)
    fn(item.serverId, { id: item.id, state: 'unknown', message: '连接暂不可用，本次核对未完成。' })
}

async function check(item: Reminder) {
  if (!current(item)) return
  if (document.hidden) return schedule(item, 5000)
  const request = new AbortController()
  item.request = request
  try {
    const job = await json<Job>(item.path + '/refresh', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: '{}',
      signal: request.signal,
    })
    if (!current(item)) return
    if (job.id !== item.id) return cancel(item.path)
    update(item, job.state)
    for (const fn of listeners) fn(item.serverId, job)
  } catch {
    if (current(item)) await unavailable(item)
  }
}

function reportedJob(result: Job | { job: Job }): Job {
  return 'job' in result ? result.job : result
}

// The log, metrics and manual actions already check the service. Reuse their result and
// start the next 30-second interval after they finish, including across route changes.
export async function observe<T extends Job | { job: Job }>(
  path: string,
  operation: () => Promise<T>,
) {
  const prior = items.get(path)
  if (!prior || ended(prior.state)) return operation()
  window.clearTimeout(prior.timer)
  prior.request?.abort()
  const token = { ...prior, timer: undefined, request: undefined }
  items.set(path, token)
  try {
    const result = await operation()
    const job = reportedJob(result)
    if (job.id === token.id) update(token, job.state)
    else update(token, 'unknown')
    return result
  } catch (error) {
    // A rejected detach is followed by a local jobs read. Keep a missing record paused until then.
    update(token, token.state === 'missing' ? 'missing' : 'unknown')
    throw error
  }
}
