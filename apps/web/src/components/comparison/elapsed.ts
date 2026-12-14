import type { Detail, Row, TimeUnit } from '../../types/experiment'

export const timeUnits = { s: '秒', ms: '毫秒', min: '分钟', h: '小时' } satisfies Record<
  TimeUnit,
  string
>
export type Timing = {
  // Per-run coordinates keep the original row and epoch identifiable after unit conversion.
  coordinates: number[][]
  ticks: number[]
  units: TimeUnit[]
  repeated: boolean
  domain: [number, number]
}

type Result = { problem?: string; timing?: Timing }

function seconds(raw: number, unit: TimeUnit) {
  if (unit === 's') return raw
  if (Number.isSafeInteger(raw))
    return unit === 'ms' ? raw / 1000 : raw * (unit === 'min' ? 60 : 3600)
  // Rescale the shortest decimal representation before rounding once to seconds.
  // A blanket epsilon would accidentally include observations beyond the budget.
  const [decimal, exponent = '0'] = String(raw).split('e')
  const [whole, fraction = ''] = decimal.split('.')
  const multiplier = unit === 'ms' ? 1n : unit === 'min' ? 60n : 3600n
  const coefficient = BigInt(whole + fraction) * multiplier
  const shift = Number(exponent) - fraction.length - (unit === 'ms' ? 3 : 0)
  return Number(coefficient + 'e' + shift)
}

function timeline(run: Detail, unit?: TimeUnit) {
  const points: number[] = []
  let repeated = false
  const prefix = '「' + run.name + '」'
  if (!run.metrics.includes('time') || !run.rows.length)
    return { problem: prefix + '缺少 time 记录。' }
  for (const { epoch, values } of run.rows) {
    const t = values.time
    const at = prefix + '第 ' + epoch + ' 轮'
    if (t == null || !Number.isFinite(t) || t < 0)
      return { problem: at + '的 time 缺失或不是非负数。' }
    const x = unit ? seconds(t, unit) : t
    if (!Number.isFinite(x) || (x === 0 && t > 0)) return { problem: at + '的耗时超出可转换范围。' }
    if (points.length && x < points.at(-1)!) return { problem: at + '的 time 出现回退。' }
    if (x === points.at(-1)) repeated = true
    points.push(x)
  }
  return { points, repeated }
}

export function align(runs: Detail[], units: (TimeUnit | '')[]): Result {
  if (!runs.length) return {}
  const coordinates: number[][] = []
  let repeated = false
  for (const [i, run] of runs.entries()) {
    const checked = timeline(run, units[i] || undefined)
    if (!checked.points) return { problem: checked.problem }
    repeated ||= checked.repeated
    coordinates.push(checked.points)
  }
  const selected = units.filter((unit): unit is TimeUnit => !!unit)
  if (selected.length !== runs.length) return {}
  const starts = coordinates.map((line) => line[0])
  const ends = coordinates.map((line) => line.at(-1)!)
  const first = Math.max(...starts)
  const last = Math.min(...ends)
  if (first > last) return { problem: '所选实验的记录时段没有交集，请核对时间单位。' }
  const union = new Set<number>()
  for (const line of coordinates) {
    for (const t of line) if (t >= first && t <= last) union.add(t)
  }
  const ticks = Array.from(union).sort((a, b) => a - b)
  const domain: [number, number] = [Math.min(...starts), Math.max(...ends)]
  return { timing: { coordinates, units: selected, ticks, repeated, domain } }
}

// Rightmost real observation no later than the given budget. No interpolation.
export function priorIndex(points: number[], budget: number) {
  let low = 0
  let high = points.length
  while (low < high) {
    const mid = Math.floor((low + high) / 2)
    if (points[mid] <= budget) low = mid + 1
    else high = mid
  }
  return low - 1
}

export function reading(rows: Row[], points: number[], budget: number) {
  if (budget < points[0] || budget > points.at(-1)!) return undefined
  const index = priorIndex(points, budget)
  return { row: rows[index], time: points[index] }
}
