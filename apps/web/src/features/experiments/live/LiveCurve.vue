<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { init, use, type ECharts } from 'echarts/core'
import { LineChart } from 'echarts/charts'
import { GridComponent, TooltipComponent } from 'echarts/components'
import { SVGRenderer } from 'echarts/renderers'
import { usePreferences } from '../../../stores/preferences'
import { displayValue } from '../../../utils/comparison'
import type { Row } from '../../../types/experiment'
import type { CsvState } from './csv'

use([LineChart, GridComponent, TooltipComponent, SVGRenderer])
const props = defineProps<{ csv: CsvState }>()
const prefs = usePreferences()
const root = ref<HTMLDivElement>()
const metric = ref('')
const axis = ref<'epoch' | 'time'>('epoch')
const metrics = computed(() => props.csv.columns.filter((k) => k !== 'epoch'))
const rows = computed(() => props.csv.rows.slice().sort((a, b) => a.epoch - b.epoch))
const last = computed(() => rows.value.at(-1)!)
const elapsed = computed(
  () =>
    metrics.value.includes('time') &&
    rows.value.every((row, i, list) => {
      const t = row.values.time
      return t != null && t >= 0 && (i === 0 || t >= list[i - 1].values.time!)
    }),
)
watch(
  metrics,
  (list) => {
    if (!list.includes(metric.value))
      metric.value =
        list.find((k) => k === 'metrics/mAP50-95(B)') ?? list.find((k) => k !== 'time') ?? list[0]
  },
  { immediate: true },
)
watch(elapsed, (valid) => {
  if (!valid) axis.value = 'epoch'
})
let chart: ECharts | undefined
let observer: ResizeObserver | undefined
const x = (row: Row) => (axis.value === 'epoch' ? row.epoch : row.values.time!)
function draw() {
  const data: [number, number | null][] = []
  for (const [i, row] of rows.value.entries()) {
    const prev = rows.value[i - 1]
    if (prev && row.epoch > prev.epoch + 1) data.push([x(prev), null])
    data.push([x(row), row.values[metric.value]])
  }
  const labels = { color: prefs.dark ? '#bdd1ed' : '#526583', hideOverlap: true }
  const color = prefs.dark ? '#92b0ff' : '#2855eb'
  chart?.setOption(
    {
      animation: false,
      color: [color],
      grid: { left: 8, right: 20, top: 24, bottom: 15, containLabel: true },
      tooltip: {
        trigger: 'axis',
        renderMode: 'richText',
        confine: true,
        axisPointer: { type: 'line', snap: true },
      },
      xAxis: {
        type: 'value',
        scale: true,
        minInterval: axis.value === 'epoch' ? 1 : undefined,
        splitNumber: 6,
        axisLine: { onZero: false },
        axisLabel: labels,
        splitLine: { show: false },
      },
      yAxis: {
        type: 'value',
        scale: true,
        splitNumber: 5,
        axisLabel: labels,
        splitLine: { lineStyle: { type: 'dashed', color: prefs.dark ? '#344763' : '#dbe3ef' } },
      },
      series: [
        {
          name: metric.value,
          type: 'line',
          data,
          connectNulls: false,
          showSymbol: data.length <= 50,
          symbol: 'circle',
          symbolSize: 6,
          lineStyle: { width: 2.6 },
          areaStyle: {
            color: {
              type: 'linear',
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: 'rgba(53,100,235,.22)' },
                { offset: 1, color: 'rgba(53,100,235,.01)' },
              ],
            },
          },
        },
      ],
    },
    true,
  )
}
onMounted(() => {
  chart = init(root.value!, undefined, { renderer: 'svg' })
  draw()
  observer = new ResizeObserver(() => chart?.resize())
  observer.observe(root.value!)
})
watch([rows, metric, axis, () => prefs.dark], draw)
onBeforeUnmount(() => {
  observer?.disconnect()
  chart?.dispose()
})
</script>

<template>
  <div class="live-readings">
    <div>
      <small>最新轮次</small>
      <strong id="live-epoch">{{ last.epoch }}</strong>
    </div>
    <div>
      <small>当前指标值</small>
      <strong id="live-value">{{ displayValue(last.values[metric]) }}</strong>
    </div>
    <div>
      <small>完整记录</small>
      <strong id="live-count">{{ rows.length }}</strong>
    </div>
    <div v-if="elapsed">
      <small>日志耗时 · time</small>
      <strong>{{ last.values.time }}</strong>
    </div>
  </div>
  <div class="live-axis">
    <select id="live-metric" aria-label="实时指标" v-model="metric">
      <option v-for="key in metrics" :key="key" :value="key">{{ key }}</option>
    </select>
    <div v-if="elapsed" class="segment">
      <button :aria-pressed="axis === 'epoch'" @click="axis = 'epoch'">轮次</button>
      <button id="live-time" :aria-pressed="axis === 'time'" @click="axis = 'time'">耗时</button>
    </div>
    <small v-else>横轴 · epoch</small>
  </div>
  <div id="live-chart" ref="root" role="img" :aria-label="metric + ' 训练曲线，横轴 ' + axis"></div>
  <small v-if="axis === 'time'" class="footnote">横轴使用原始 time 数值，单位与日志一致。</small>
</template>
