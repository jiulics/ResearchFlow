import { describe, it, expect } from 'vitest'
import { align, priorIndex, reading } from '../src/components/comparison/elapsed'
import { series } from '../src/components/comparison/series'
import type { Detail } from '../src/types/experiment'

function timed(times: (number | null)[]): Detail {
  return {
    id: 1,
    name: 'Synthetic',
    filename: 'example.csv',
    sha256: 'a'.repeat(64),
    dataset: null,
    seed: 0,
    evaluation: null,
    created_at: '',
    row_count: times.length,
    metrics: ['time', 'loss'],
    rows: times.map((time, epoch) => ({
      epoch,
      line: epoch + 2,
      values: { time, loss: epoch === 2 ? null : epoch },
    })),
  }
}

describe('Elapsed-time comparison', () => {
  it('requires explicit per-file units and overlaps only actual recorded intervals', () => {
    const runs = [timed([0, 400, 800]), timed([0.2, 1])]
    expect(align(runs, ['ms']).timing).toBeUndefined()
    const result = align(runs, ['ms', 's']).timing!
    expect(result.ticks).toEqual([0.2, 0.4, 0.8])
    expect(result.domain).toEqual([0, 1])
    expect(result.coordinates).toEqual([
      [0, 0.4, 0.8],
      [0.2, 1],
    ])
    expect(reading(runs[0].rows, result.coordinates[0], 0.39)?.row.epoch).toBe(0)
    expect(reading(runs[0].rows, result.coordinates[0], 0.39)?.row.values.loss).toBe(0)
    expect(reading(runs[1].rows, result.coordinates[1], 0.19)).toBeUndefined()
    expect(reading(runs[0].rows, result.coordinates[0], 0.81)).toBeUndefined()
  })

  it('selects the final tied epoch including missing metric values', () => {
    const run = timed([0, 1, 1, 1.5])
    const clock = align([run], ['min']).timing!
    expect(clock.ticks).toEqual([0, 60, 90])
    expect(clock.repeated).toBe(true)
    const measure = reading(run.rows, clock.coordinates[0], 60)
    expect(measure?.row.epoch).toBe(2)
    expect(measure?.row.values.loss).toBeNull()
    expect(priorIndex(clock.ticks, 62)).toBe(1)
    expect(priorIndex(clock.ticks, 0)).toBe(0)
  })

  it('rejects missing, negative, non-finite, overflowing, decreasing and disjoint timelines', () => {
    const absent = { ...timed([0]), metrics: ['loss'] }
    expect(align([absent], ['s']).problem).toContain('缺少 time')
    for (const values of [[0, null], [-1], [2, 1], [Infinity], [Number.MAX_VALUE]]) {
      expect(align([timed(values)], ['h']).problem).toBeTruthy()
    }
    expect(align([timed([0, 1]), timed([2, 3])], ['s', 's']).problem).toContain('没有交集')
    expect(align([timed([0, 1]), timed([1, 3])], ['s', 's']).timing?.ticks).toEqual([1])
  })

  it('breaks at missing epochs without inserting fabricated time or metric points', () => {
    const run = timed([0, 0.23])
    run.rows[1].epoch = 999
    expect(series(run, 0, 'loss', [0, 0.23]).data).toEqual([
      [0, 0],
      [0, null],
      [0.23, 1],
    ])
    expect(series(run, 0, 'loss').data).toEqual([
      [0, 0],
      [1, null],
      [999, 1],
    ])
  })
})
