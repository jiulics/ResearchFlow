<script setup lang="ts">
import { computed, ref } from 'vue'
import { Info, LocateFixed } from '@lucide/vue'
import type { Run } from '../../types/experiment'
import { number, kinds, reduced, type Preview, type Plot } from './models'
import PlotTrace from './PlotTrace.vue'
const props = defineProps<{ result: Preview; plot: Plot; runs: Run[] }>()
const illustration = computed(() => 'data:image/svg+xml;base64,' + props.result.image)
const series = computed(() => !reduced(props.plot.kind))
const source = ref<InstanceType<typeof PlotTrace>>()
function inspect(event: MouseEvent) {
  const { scale, statistics } = props.result
  const bounds = (event.currentTarget as HTMLElement).getBoundingClientRect()
  const x = event.detail === 0 ? 0.5 : (event.clientX - bounds.left) / bounds.width
  const ratio = (x - scale.left) / (scale.right - scale.left)
  const value = scale.low + ratio * (scale.high - scale.low)
  if (scale.steps && scale.top != null && scale.bottom != null) {
    const y = event.detail === 0 ? 0.5 : (event.clientY - bounds.top) / bounds.height
    const row = Math.floor(((y - scale.top) / (scale.bottom - scale.top)) * statistics.length)
    const trace = statistics[Math.max(0, Math.min(statistics.length - 1, row))]
    const step = scale.steps[Math.max(0, Math.min(scale.steps.length - 1, Math.floor(value)))]
    source.value?.open(trace.members.map((m) => ({ id: m.id, step })))
  } else if (series.value)
    source.value?.open(
      statistics.flatMap((s) => s.members.map((m) => ({ id: m.id, step: Math.round(value) }))),
    )
  else {
    const i = Math.min(statistics.length - 1, Math.max(0, Math.round(value)))
    source.value?.open(statistics[i].members)
  }
}
</script>
<template>
  <div class="stack">
    <div class="panel figure-paper">
      <button
        type="button"
        class="figure-probe"
        :style="{ width: 'min(100%, ' + (54 * plot.width) / plot.height + 'vh)' }"
        aria-label="查看图表来源"
        @click="inspect"
      >
        <img id="plot-preview" :src="illustration" :alt="kinds[plot.kind]" />
      </button>
    </div>
    <div v-if="result.warnings.length" class="notice warning">
      <Info />
      {{ result.warnings.join('、') }}
    </div>
    <section class="panel plot-panel">
      <div class="section-head">
        <h2>{{ series ? '各系列最后有效轮次' : '对比统计' }}</h2>
        <small class="footnote">
          <LocateFixed />
          点按图表回查来源
        </small>
      </div>
      <div class="plot-table">
        <table>
          <thead>
            <tr>
              <th>系列</th>
              <th>Epoch / Step</th>
              <th>有效数</th>
              <th>{{ plot.grouped ? '均值' : '指标值' }}</th>
              <th v-if="plot.grouped">样本标准差</th>
              <th v-if="plot.kind === 'box'">Q1 · 中位数 · Q3</th>
              <th>溯源</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, i) in result.statistics" :key="i">
              <td>{{ row.label }}</td>
              <td>{{ row.step ?? '—' }}</td>
              <td>{{ row.n }}</td>
              <td>{{ number(row.mean) }}</td>
              <td v-if="plot.grouped">{{ number(row.sd) }}</td>
              <td v-if="row.quartiles">{{ row.quartiles.map(number).join(' · ') }}</td>
              <td>
                <button class="text-button" :data-trace="i" @click="source?.open(row.members)">
                  来源
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-if="plot.kind === 'box'" class="footnote">
        每次实验贡献一个点。相同组名合并展示中位数和四分位距，须线取 1.5
        倍四分位距内的最远观测。单个观测显示为点。
      </p>
      <p v-else-if="plot.kind === 'heatmap'" class="footnote">
        按已记录轮次等距排布。颜色深浅对应指标值，分组时展示组均值，灰色代表缺失。
      </p>
      <p v-else-if="plot.grouped" class="footnote">
        {{
          series
            ? '逐轮统计，' + (plot.kind === 'line' ? '阴影' : '误差线') + '表示均值 ± 样本标准差。'
            : '先对每次实验取值，再按组计算均值与样本标准差。'
        }}有效数不足 2 时不显示标准差。
      </p>
      <p class="footnote" v-if="plot.smoothing > 1 || plot.normalize">
        各实验{{ plot.normalize ? '先归一化至 [0, 1]，' : ''
        }}{{ plot.smoothing > 1 ? '按 ' + plot.smoothing + ' 轮滑动平均，' : '' }}再汇总。
      </p>
    </section>
  </div>
  <PlotTrace ref="source" :plot="plot" :runs="runs" />
</template>
