<script setup lang="ts">
import { computed, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import { init, use, type ECharts } from 'echarts/core'
import { LineChart } from 'echarts/charts'
import {
  GridComponent,
  MarkLineComponent,
  MarkPointComponent,
  TooltipComponent,
} from 'echarts/components'
import { SVGRenderer } from 'echarts/renderers'
import type { Detail } from '../../types/experiment'
import { series } from './series'
import type { Timing } from './elapsed'
import { usePreferences } from '../../stores/preferences'

use([
  LineChart,
  GridComponent,
  MarkLineComponent,
  MarkPointComponent,
  TooltipComponent,
  SVGRenderer,
])
const props = defineProps<{
  runs: Detail[]
  metric: string
  positions: number[]
  position: number
  timing?: Timing
  markers: ([number, number] | undefined)[]
}>()
const emit = defineEmits<{ pick: [position: number] }>()
const container = ref<HTMLDivElement>()
const prefs = usePreferences()
const colors = computed(() => (prefs.dark ? ['#92b0ff', '#54d3bb'] : ['#2855eb', '#078779']))
let chart: ECharts | undefined
let observer: ResizeObserver | undefined

const lines = computed(() =>
  props.runs.map((run, index) =>
    series(run, index, props.metric, props.timing?.coordinates[index]),
  ),
)

function cursor() {
  return {
    silent: true,
    symbol: 'none',
    label: { show: false },
    lineStyle: { color: '#7688aa', type: 'dashed', width: 1.4 },
    data: [{ xAxis: props.position }],
  }
}

function selectedPoint(index: number) {
  const line = lines.value[index]
  const data = [...line.isolated]
  const point = props.markers[index]
  if (point) data.push({ coord: point, symbolSize: 11 })
  return {
    silent: true,
    label: { show: false },
    symbol: line.symbol,
    itemStyle: {
      color: colors.value[index],
      borderWidth: 2,
      borderColor: prefs.dark ? '#17243a' : '#fff',
    },
    data,
  }
}

function draw() {
  const low = props.timing?.domain[0] ?? props.positions[0]
  const high = props.timing?.domain[1] ?? props.positions.at(-1)!
  const labels = {
    color: prefs.dark ? '#bed0ee' : '#526583',
    fontFamily: 'Segoe UI, sans-serif',
    hideOverlap: true,
  }
  chart?.setOption(
    {
      animation: false,
      color: colors.value,
      grid: { top: 20, bottom: 12, left: 8, right: 20, containLabel: true },
      tooltip: {
        trigger: 'axis',
        renderMode: 'richText',
        confine: true,
        transitionDuration: 0,
        axisPointer: { type: 'line', snap: true },
        textStyle: { fontSize: 12 },
      },
      xAxis: {
        type: 'value',
        min: low === high ? low - 1 : low,
        max: low === high ? high + 1 : high,
        minInterval: props.timing ? undefined : 1,
        splitNumber: 6,
        axisTick: { show: false },
        splitLine: { show: false },
        axisLine: { show: true, onZero: false, lineStyle: { color: '#dce4f0' } },
        axisLabel: {
          ...labels,
          margin: 14,
          formatter: (v: number) => String(v) + (props.timing ? ' s' : ''),
        },
      },
      yAxis: {
        type: 'value',
        scale: true,
        splitNumber: 5,
        axisLabel: labels,
        splitLine: { lineStyle: { type: 'dashed', color: prefs.dark ? '#344763' : '#dbe3ef' } },
      },
      series: lines.value.map(({ isolated, ...line }, i) => ({
        ...line,
        markPoint: selectedPoint(i),
        markLine: i ? undefined : cursor(),
      })),
    },
    { notMerge: true },
  )
}

onMounted(() => {
  const el = container.value!
  chart = init(el, undefined, { renderer: 'svg' })
  draw()
  observer = new ResizeObserver(() => chart?.resize())
  observer.observe(el)
  chart.getZr().on('click', (event) => {
    const pixel = [event.offsetX, event.offsetY]
    if (!chart?.containPixel('grid', pixel)) return
    const [value] = chart.convertFromPixel('grid', pixel)
    const closest = props.positions.reduce((best, n) =>
      Math.abs(n - value) < Math.abs(best - value) ? n : best,
    )
    emit('pick', closest)
  })
})
watch([lines, colors], draw)
watch([() => props.position, () => props.markers], () =>
  chart?.setOption({
    series: lines.value.map((line, i) => ({
      id: line.id,
      markPoint: selectedPoint(i),
      markLine: i ? undefined : cursor(),
    })),
  }),
)
onBeforeUnmount(() => {
  observer?.disconnect()
  chart?.dispose()
})
</script>

<template>
  <div
    id="chart"
    ref="container"
    role="img"
    :aria-label="
      metric +
      (timing
        ? ' 训练曲线，横轴为累计耗时（秒）。'
        : ' 训练曲线。可用下方轮次控件查看各点数值和来源。')
    "
  ></div>
</template>
