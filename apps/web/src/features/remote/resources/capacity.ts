import type { Sample, Usage } from '../types'
import type { Limits } from './limits'

export const GiB = 2 ** 30

export function amount(value?: number | null) {
  return value != null && Number.isFinite(value) && value >= 0 ? value : null
}

export function utilization(value?: number | null) {
  return value != null && value <= 100 ? amount(value) : null
}

export function fraction(usage?: Usage) {
  const used = amount(usage?.used)
  const total = amount(usage?.total)
  return !total || used === null || used > total ? null : (used * 100) / total
}

// Old samples lack free space. Reserved storage makes total minus used unreliable.
export function free(usage?: Usage) {
  const available = amount(usage?.free)
  const total = amount(usage?.total)
  if (total !== null && (!total || (available !== null && available > total))) return null
  return available
}

export function displayPercent(percent: number | null) {
  if (percent === null) return '—'
  if (percent > 0 && percent < 0.1) return '< 0.1%'
  return Math.floor(percent * 10) / 10 + '%'
}

export function gibibytes(value?: number | null, divisor = GiB) {
  const count = amount(value)
  if (count === null) return '—'
  if (count > 0 && count / divisor < 0.01) return '< 0.01'
  return (Math.floor((count / divisor) * 100) / 100).toString()
}

export function summary(usage?: Usage, divisor = GiB) {
  return (
    '已用 ' + gibibytes(usage?.used, divisor) + ' / ' + gibibytes(usage?.total, divisor) + ' GiB'
  )
}

export function below(value: number | null, limit: number | null) {
  return limit !== null && value !== null && value < limit
}

export function lowDisk(disk: Usage | undefined, limit: number | null) {
  return limit !== null && below(free(disk), limit * GiB)
}

export function peak(sample: Sample) {
  const values = sample.gpus.map((gpu) => utilization(gpu.util)).filter((v) => v !== null)
  return values.length ? Math.max(...values) : null
}

export function warnings(sample: Sample | undefined, limits: Limits) {
  if (!sample) return []
  const lines: string[] = []
  const { usage, diskGiB, gpuMiB } = limits
  if (usage !== null) {
    const values: [string, number | null][] = [
      ['CPU', utilization(sample.cpu)],
      ['内存', fraction(sample.memory)],
      ['主目录磁盘', fraction(sample.disk)],
    ]
    const names = values.filter(([, v]) => v !== null && v >= usage).map(([name]) => name)
    for (const gpu of sample.gpus) {
      const util = utilization(gpu.util)
      if (util !== null && util >= usage) names.push('GPU ' + gpu.index)
    }
    if (names.length) lines.push(names.join('、') + ' 使用率达到 ' + usage + '%')
  }
  if (lowDisk(sample.disk, diskGiB)) lines.push('主目录磁盘可用空间低于 ' + diskGiB + ' GiB')
  const low = sample.gpus
    .filter((card) => below(free(card), gpuMiB))
    .map((card) => 'GPU ' + card.index)
  if (low.length) lines.push(low.join('、') + ' 可用显存低于 ' + gpuMiB + ' MiB')
  return lines
}
