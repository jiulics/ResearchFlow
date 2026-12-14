import { onScopeDispose, watch, type Ref } from 'vue'
import { ended } from '../follow'
import type { Job } from '../types'
import { finish, onRefresh } from './session'

// Only state, messages and the event history belong to the background reply.
// Local links to newly archived experiments can be newer than that reply.
export function useReminders(server: Ref<number>, jobs: Ref<Job[]>) {
  const release = onRefresh((serverId, job) => {
    if (serverId !== server.value) return
    const { state, message, events } = job
    jobs.value = jobs.value.map((row) =>
      row.id === job.id && !ended(row.state)
        ? { ...row, state, message: message ?? '', events: events ?? row.events }
        : row,
    )
  })
  onScopeDispose(release)
  watch(jobs, (list) => {
    for (const job of list) if (ended(job.state)) finish(server.value, job)
  })
}
