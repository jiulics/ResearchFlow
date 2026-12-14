import { describe, expect, it } from 'vitest'
import { isolatedPoints, pointLayer } from '../src/components/comparison/isolated'

describe('Disconnected observations in sparse training logs', () => {
  it('draws actual isolated observations, including zero and tied times', () => {
    const points = isolatedPoints([
      [0, 0],
      [0, null],
      [1, 7],
      [1, null],
      [1, 8],
      [1, null],
      [2, 3],
      [3, 4],
      [4, null],
      [5, 2],
    ])
    expect(points).toEqual([
      [0, 0],
      [1, 7],
      [1, 8],
      [5, 2],
    ])
    expect(
      isolatedPoints([
        [2, null],
        [5, null],
      ]),
    ).toEqual([])
    expect(isolatedPoints([[7, 0]])).toEqual([[7, 0]])
    expect(
      isolatedPoints([
        [1, 1],
        [2, 0],
      ]),
    ).toEqual([])
  })

  it('keeps all 100,000 recorded points in one layer without placeholders or averaging', () => {
    const input: [number, number | null][] = []
    for (let i = 0; i < 100000; i++) {
      input.push([i * 2, i === 54321 ? 10 : i % 17], [i * 2 + 1, null])
    }
    const layer = pointLayer(isolatedPoints(input), 'test', '#2855eb', 'circle')
    expect(layer.type).toBe('scatter')
    expect(layer.large).toBe(true)
    expect(layer.data.length).toBe(100000)
    expect(layer.data.every(([x, y], i) => x === i * 2 && y === input[i * 2][1])).toBe(true)
    expect(layer.data[54321]).toEqual([108642, 10])
  })
})
