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
import { usePreferences } from '../../stores/preferences'

use([
  LineChart,
  GridComponent,
  MarkLineComponent,
  MarkPointComponent,
  TooltipComponent,
  SVGRenderer,
])
const props = defineProps<{ runs: Detail[]; metric: string; epochs: number[]; epoch: number }>()
const emit = defineEmits<{ pick: [epoch: number] }>()
const container = ref<HTMLDivElement>()
const prefs = usePreferences()
const colors = computed(() => (prefs.dark ? ['#92b0ff', '#54d3bb'] : ['#2855eb', '#078779']))
let chart: ECharts | undefined
let observer: ResizeObserver | undefined

const lines = computed(() =>
  props.runs.map((run, index) => {
    const data: [number, number | null][] = []
    let previous: number | undefined
    for (const row of run.rows) {
      // One placeholder breaks a line even when two recorded epochs are millions apart.
      if (previous !== undefined && row.epoch > previous + 1) data.push([previous + 1, null])
      data.push([row.epoch, row.values[props.metric]])
      previous = row.epoch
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
  }),
)

function cursor() {
  return {
    silent: true,
    symbol: 'none',
    label: { show: false },
    lineStyle: { color: '#7688aa', type: 'dashed', width: 1.4 },
    data: [{ xAxis: props.epoch }],
  }
}

function selectedPoint(index: number) {
  const line = lines.value[index]
  const data = [...line.isolated]
  const point = line.data.find(([n]) => n === props.epoch)
  if (point && point[1] !== null) data.push({ coord: point, symbolSize: 11 })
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
  const low = props.epochs[0]
  const high = props.epochs.at(-1)!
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
        minInterval: 1,
        splitNumber: 6,
        axisTick: { show: false },
        splitLine: { show: false },
        axisLine: { show: true, onZero: false, lineStyle: { color: '#dce4f0' } },
        axisLabel: { ...labels, margin: 14, formatter: (v: number) => String(v) },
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
    const closest = props.epochs.reduce((best, n) =>
      Math.abs(n - value) < Math.abs(best - value) ? n : best,
    )
    emit('pick', closest)
  })
})
watch([lines, colors], draw)
watch(
  () => props.epoch,
  () =>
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
    :aria-label="metric + ' 训练曲线。可用下方轮次控件查看各点数值和来源。'"
  ></div>
</template>
