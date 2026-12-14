<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { use, type ECharts } from 'echarts/core'
import { LineChart, ScatterChart } from 'echarts/charts'
import { GridComponent, TooltipComponent } from 'echarts/components'
import { useCurveSurface } from './curveSurface'
import type { Detail } from '../../types/experiment'
import { series } from './series'
import { pointLayer } from './isolated'
import { useCursor } from './cursor'
import { priorIndex, type Timing } from './elapsed'
import { usePreferences } from '../../stores/preferences'

use([LineChart, ScatterChart, GridComponent, TooltipComponent])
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
const { cursor, measure } = useCursor(props)
const surface = useCurveSurface(container, bind, measure)

const lines = computed(() =>
  props.runs.map((run, index) =>
    series(run, index, props.metric, props.timing?.coordinates[index]),
  ),
)

function layers() {
  const curves = lines.value.map(({ isolated, ...line }) => line)
  const points = lines.value.flatMap(({ isolated, id, symbol }, i) =>
    isolated.length ? [pointLayer(isolated, id, colors.value[i], symbol)] : [],
  )
  return [...curves, ...points]
}

function draw() {
  const chart = surface(lines.value.reduce((n, line) => n + line.isolated.length, 0))
  if (!chart) return
  const low = props.timing?.domain[0] ?? props.positions[0]
  const high = props.timing?.domain[1] ?? props.positions.at(-1)!
  const labels = {
    color: prefs.dark ? '#bed0ee' : '#526583',
    fontFamily: 'Segoe UI, sans-serif',
    hideOverlap: true,
  }
  chart.setOption(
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
      series: layers(),
    },
    { notMerge: true },
  )
  measure(chart)
}

function bind(chart: ECharts) {
  chart.getZr().on('click', (event) => {
    const pixel = [event.offsetX, event.offsetY]
    if (!chart.containPixel('grid', pixel)) return
    const [value] = chart.convertFromPixel('grid', pixel)
    const index = Math.max(0, priorIndex(props.positions, value))
    const left = props.positions[index]
    const right = props.positions[index + 1]
    emit('pick', right !== undefined && right - value < value - left ? right : left)
  })
}
onMounted(draw)
watch([lines, colors], draw)
</script>

<template>
  <div
    id="chart"
    role="img"
    :aria-label="
      metric +
      (timing
        ? ' 训练曲线，横轴为累计耗时（秒）。'
        : ' 训练曲线。可用下方轮次控件查看各点数值和来源。')
    "
  >
    <div class="curve-surface" ref="container"></div>
    <template v-if="cursor">
      <i class="chart-cursor" aria-hidden="true" :style="cursor.line" />
      <i
        v-for="{ left, top, index } in cursor.points"
        :key="index"
        class="chart-marker"
        aria-hidden="true"
        :style="{ left, top, background: colors[index], borderRadius: index ? '1px' : '50%' }"
      />
    </template>
  </div>
</template>

<style scoped>
#chart {
  position: relative;
}
.curve-surface {
  position: absolute;
  inset: 0;
}
.chart-cursor,
.chart-marker {
  position: absolute;
  pointer-events: none;
}
.chart-cursor {
  border-left: 1.5px dashed #7688aa;
}
.chart-marker {
  width: 12px;
  height: 12px;
  transform: translate(-50%, -50%);
  border: 2px solid var(--surface);
}
</style>
