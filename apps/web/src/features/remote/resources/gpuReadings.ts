import type { Card, Sample } from '../types'
import { amount } from './capacity'

export function degrees(value?: number | null) {
  return value != null && Number.isFinite(value) && value >= -273.15 ? value : null
}

export function displayReading(value: number | null, unit: string) {
  return value === null ? '未采集' : value + ' ' + unit
}

export function trend(values: (number | null)[]) {
  const known = values.filter((v) => v !== null)
  if (!known.length) return
  const min = Math.min(...known)
  const max = Math.max(...known)
  const floor = Math.min(0, min)
  const span = Math.max(0, max) - floor || 1
  return {
    min,
    max,
    count: known.length,
    values: values.map((v) => (v === null ? null : ((v - floor) / span) * 100)),
  }
}

export function trends(card: Card, history: Sample[]) {
  const points = history.map((sample) =>
    sample.gpus.find((g) => g.index === card.index && g.name === card.name),
  )
  return [
    {
      name: '温度',
      unit: '°C',
      color: 'var(--teal)',
      series: trend(points.map((g) => degrees(g?.temperature_c))),
    },
    {
      name: '功耗',
      unit: 'W',
      color: 'var(--blue)',
      series: trend(points.map((g) => amount(g?.power_w))),
    },
  ]
}
