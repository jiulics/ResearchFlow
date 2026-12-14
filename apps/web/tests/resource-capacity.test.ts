import { expect, it } from 'vitest'
import {
  GiB,
  below,
  fraction,
  free,
  peak,
  warnings,
  displayPercent,
  gibibytes,
} from '../src/features/remote/resources/capacity'
import { defaults, valid } from '../src/features/remote/resources/limits'
import type { Sample } from '../src/features/remote/types'

const sample: Sample = {
  sampled_at: '2026-11-10T00:00:00Z',
  cpu: 0,
  memory: { used: null, total: 300 },
  disk: { used: 21 * GiB, total: 32 * GiB, free: 4 * GiB },
  gpus: [
    { index: '0', name: 'A', util: 1, used: 6500, total: 8192, free: 819 },
    { index: '1', name: 'B', util: 98, used: 512, total: 8192, free: 7412 },
    { index: '2', name: 'C', util: null, used: 2048, total: 4096, free: null },
    { index: '3', name: 'D', util: null, used: 8192, total: 8192, free: 0 },
  ],
}

it('checks observed free capacity independently from utilization and reserved memory', () => {
  expect(warnings(sample, defaults())).toEqual(['GPU 1 使用率达到 90%'])
  expect(warnings(sample, { usage: null, diskGiB: 5, gpuMiB: 1024 })).toEqual([
    '主目录磁盘可用空间低于 5 GiB',
    'GPU 0、GPU 3 可用显存低于 1024 MiB',
  ])
  expect(free(sample.disk)).toBe(4 * GiB)
  expect(peak(sample)).toBe(98)
  expect(below(free(sample.gpus[0]), 819)).toBe(false)
  expect(below(free(sample.gpus[2]), 8192)).toBe(false)
  expect(below(free(sample.gpus[3]), 1)).toBe(true)
})

it('does not turn incomplete or invalid observations into readings', () => {
  expect(free({ used: 15, total: 16 })).toBeNull()
  expect(free({ used: 0, total: 16, free: 20 })).toBeNull()
  expect(fraction(sample.memory)).toBeNull()
  expect(fraction({ used: 0, total: 0 })).toBeNull()
  expect(fraction({ used: 0, total: 16 })).toBe(0)
  expect(fraction({ used: 29, total: 100 })).toBe(29)
  expect(peak({ ...sample, gpus: sample.gpus.slice(2) })).toBeNull()
  expect(gibibytes(10 * GiB - 1)).toBe('9.99')
  expect(gibibytes(1)).toBe('< 0.01')
  expect(displayPercent(89.999)).toBe('89.9%')
  expect(displayPercent(null)).toBe('—')
})

it('allows disabling individual criteria and refuses out-of-range saved values', () => {
  expect(valid({ usage: null, diskGiB: 1.25, gpuMiB: 1024 })).toBe(true)
  expect(valid({ ...defaults(), usage: 101 })).toBe(false)
  expect(valid({ ...defaults(), diskGiB: -1 })).toBe(false)
  expect(valid({ ...defaults(), gpuMiB: 1.5 })).toBe(false)
})
