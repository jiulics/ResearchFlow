import { viewStorage } from '../../../api/workspaceMode'

export type Limits = { usage: number | null; diskGiB: number | null; gpuMiB: number | null }
export const defaults = (): Limits => ({ usage: 90, diskGiB: null, gpuMiB: null })
const key = (id: number) => 'researchflow.capacity.' + id

export function valid(limits: Limits) {
  const { usage, diskGiB, gpuMiB } = limits
  return (
    (usage === null || (Number.isInteger(usage) && usage >= 1 && usage <= 100)) &&
    (diskGiB === null || (Number.isFinite(diskGiB) && diskGiB > 0)) &&
    (gpuMiB === null || (Number.isSafeInteger(gpuMiB) && gpuMiB > 0))
  )
}

export function readLimits(serverId: number): Limits {
  try {
    const saved = viewStorage.getItem(key(serverId))
    const values = saved && JSON.parse(saved)
    if (values && valid(values)) return values
  } catch {
    // A blocked browser store still permits per-view reminders.
  }
  return defaults()
}

export function saveLimits(serverId: number, limits?: Limits) {
  try {
    if (limits) viewStorage.setItem(key(serverId), JSON.stringify(limits))
    else viewStorage.removeItem(key(serverId))
    return true
  } catch {
    return false
  }
}
