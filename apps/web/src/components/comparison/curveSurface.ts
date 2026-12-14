import { onBeforeUnmount, onMounted, type Ref } from 'vue'
import { init, use, type ECharts } from 'echarts/core'
import { CanvasRenderer, SVGRenderer } from 'echarts/renderers'

use([CanvasRenderer, SVGRenderer])

// Sparse logs can contain thousands of disconnected points. Drawing these on canvas
// avoids repeatedly serializing large paths into SVG when the active epoch changes.
export function useCurveSurface(
  root: Ref<HTMLDivElement | undefined>,
  bind?: (chart: ECharts) => void,
  resized?: (chart: ECharts) => void,
) {
  let chart: ECharts | undefined
  let renderer: 'svg' | 'canvas' = 'svg'
  let observer: ResizeObserver | undefined

  onMounted(() => {
    observer = new ResizeObserver(() => {
      if (!chart) return
      if (
        chart.getWidth() === root.value?.clientWidth &&
        chart.getHeight() === root.value?.clientHeight
      )
        return
      chart.resize()
      resized?.(chart)
    })
    observer.observe(root.value!)
  })
  onBeforeUnmount(() => {
    observer?.disconnect()
    chart?.dispose()
  })

  return function surface(isolatedCount: number) {
    if (!root.value) return
    const next = isolatedCount >= 512 ? 'canvas' : 'svg'
    if (!chart || renderer !== next) {
      chart?.dispose()
      renderer = next
      chart = init(root.value, undefined, { renderer })
      bind?.(chart)
    }
    return chart
  }
}
