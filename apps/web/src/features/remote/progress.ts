import { shallowReactive } from 'vue'
import type { LogView } from './follow'

type Progress = { log?: LogView; csvPath?: string }

// Only this window holds the recent log tails and verified CSV paths. Keys include the server.
const recent = shallowReactive(new Map<string, Progress>())
export const progress = (path: string) => recent.get(path)

export function remember(path: string, update: Progress) {
  const previous = recent.get(path)
  recent.delete(path)
  recent.set(path, { ...previous, ...update })
  if (recent.size > 32) recent.delete(recent.keys().next().value!)
}

export function forgetProgress(serverId?: number) {
  if (serverId === undefined) return recent.clear()
  for (const path of recent.keys()) {
    if (path.startsWith('/servers/' + serverId + '/')) recent.delete(path)
  }
}
