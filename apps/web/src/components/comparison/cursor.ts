import { computed, shallowRef } from 'vue'
import type { ECharts } from 'echarts/core'

type Values = { position: number; markers: ([number, number] | undefined)[] }
type Projection = { chart: ECharts; top: number; height: number }

// Measure the plotting area after layout. Tick labels change its height on resize.
function verticalEdge(chart: ECharts, outside: number) {
  const x = chart.getWidth() / 2
  let inside = chart.getHeight() / 2
  while (Math.abs(outside - inside) > 0.5) {
    const middle = (outside + inside) / 2
    if (chart.containPixel('grid', [x, middle])) inside = middle
    else outside = middle
  }
  return inside
}

export function useCursor(values: Values) {
  const projection = shallowRef<Projection>()
  function measure(chart: ECharts) {
    const top = verticalEdge(chart, 0)
    const height = verticalEdge(chart, chart.getHeight()) - top
    projection.value = { chart, top, height }
  }

  // Moving a cursor should not re-layout every observation or rebuild the series.
  const cursor = computed(() => {
    if (!projection.value) return
    const { chart, top, height } = projection.value
    const x = chart.convertToPixel({ xAxisIndex: 0 }, values.position)
    const points = values.markers.flatMap((marker, index) => {
      if (!marker) return []
      const [left, y] = chart.convertToPixel('grid', marker)
      return [{ left: left + 'px', top: y + 'px', index }]
    })
    return { line: { left: x + 'px', top: top + 'px', height: height + 'px' }, points }
  })
  return { cursor, measure }
}
