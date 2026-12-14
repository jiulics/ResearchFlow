import { expect, it } from 'vitest'
import {
  degrees,
  displayReading,
  trend,
  trends,
} from '../src/features/remote/resources/gpuReadings'
import { isolated, path } from '../src/features/remote/resources/seriesPath'
import type { Card, Sample } from '../src/features/remote/types'

const card: Card = { index: '2', name: 'Card', util: 0, used: 12, total: 256 }
const sample = (gpus: Card[]): Sample => ({
  gpus,
  cpu: 0,
  memory: { total: 2, used: 1 },
  disk: { total: 2, used: 1 },
  sampled_at: '2026-10-02T01:03:02Z',
})

it('does not substitute zero for unavailable, nonfinite or invalid telemetry', () => {
  expect(degrees(0)).toBe(0)
  expect(degrees(-2)).toBe(-2)
  for (const value of [-280, undefined, null, NaN, Infinity]) expect(degrees(value)).toBeNull()
  expect(displayReading(0, 'W')).toBe('0 W')
  expect(displayReading(81.57, 'W')).toBe('81.57 W')
  expect(displayReading(null, 'W')).toBe('未采集')
  expect(trend([null, null])).toBeUndefined()
})

it('only joins matching card indices and models and leaves gaps in a series', () => {
  const [temp, watts] = trends(card, [
    sample([{ ...card, temperature_c: 61, power_w: 40 }]),
    sample([{ ...card, index: '1', power_w: 130 }]),
    sample([{ ...card, name: 'Other card', temperature_c: 70 }]),
    sample([card]),
    sample([{ ...card, temperature_c: 42, power_w: 0 }]),
    sample([{ ...card, temperature_c: 38, power_w: 80 }]),
  ])
  expect(temp.series).toMatchObject({ min: 38, max: 61, count: 3 })
  expect(watts.series?.values).toEqual([50, null, null, null, 0, 100])
  expect(isolated(watts.series!.values)).toEqual([{ x: 0, y: 50 }])
  expect(path(watts.series!.values).trim().split(/\s+/)).toEqual([
    'M0',
    '50',
    'M608',
    '100',
    'L760',
    '0',
  ])
})

it('renders a real zero without dividing by zero on the first sample', () => {
  expect(trend([0])?.values).toEqual([0])
  expect(path([0])).toBe('M0 100')
  expect(isolated([0])).toEqual([{ x: 0, y: 100 }])
})
