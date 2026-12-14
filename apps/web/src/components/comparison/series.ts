import type { Detail } from '../../types/experiment'

export function series(run: Detail, index: number, metric: string, times?: number[]) {
  const data: [number, number | null][] = []
  for (const [i, row] of run.rows.entries()) {
    const previous = run.rows[i - 1]
    if (previous && row.epoch > previous.epoch + 1) {
      // One placeholder breaks a line even when two recorded epochs are millions apart.
      data.push([times ? times[i - 1] : previous.epoch + 1, null])
    }
    data.push([times?.[i] ?? row.epoch, row.values[metric]])
  }
  const isolated = data.filter(
    (point, i) => point[1] !== null && data[i - 1]?.[1] == null && data[i + 1]?.[1] == null,
  )
  return {
    id: String(run.id),
    name: run.name,
    type: 'line',
    data,
    connectNulls: false,
    symbol: index === 0 ? 'circle' : 'rect',
    symbolSize: 5,
    showSymbol: data.length <= 32,
    lineStyle: { width: 2.6, type: index === 0 ? 'solid' : 'dashed' },
    emphasis: { disabled: true },
    isolated: data.length <= 32 ? [] : isolated.map((coord) => ({ coord, symbolSize: 5 })),
  }
}
