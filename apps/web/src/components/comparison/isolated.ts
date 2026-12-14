/** Isolated measurements get one batched scatter layer without bridging gaps. */
type Point = [number, number | null]

export function isolatedPoints(data: Point[]) {
  const points: [number, number][] = []
  for (let i = 0; i < data.length; i++) {
    const [x, y] = data[i]
    if (y !== null && data[i - 1]?.[1] == null && data[i + 1]?.[1] == null) {
      points.push([x, y])
    }
  }
  return points
}

export function pointLayer(data: [number, number][], id: string, color: string, symbol: string) {
  return {
    id: 'isolated-' + id,
    type: 'scatter',
    data,
    symbol,
    symbolSize: 4,
    silent: true,
    large: true,
    largeThreshold: 128,
    progressive: 0,
    tooltip: { show: false, trigger: 'none' },
    itemStyle: { color, opacity: 0.86 },
    emphasis: { disabled: true },
  }
}
