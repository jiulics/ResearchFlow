<script setup lang="ts">
import { computed, ref } from 'vue'
import { ChartLine } from '@lucide/vue'
import type { Sample } from './types'
const props = defineProps<{ history: Sample[] }>()
const threshold = ref(90)
const lines = computed(() => [
  { name: 'CPU', color: 'var(--blue)', values: props.history.map((s) => s.cpu) },
  {
    name: '内存',
    color: 'var(--teal)',
    values: props.history.map((s) => (s.memory.used / s.memory.total) * 100),
  },
  {
    name: '磁盘',
    color: '#d48b23',
    values: props.history.map((s) => (s.disk.used / s.disk.total) * 100),
  },
  {
    name: 'GPU 峰值',
    color: '#9968d6',
    values: props.history.map((s) => {
      const values = s.gpus.map((g) => g.util).filter((n): n is number => n !== null)
      return values.length ? Math.max(...values) : null
    }),
  },
])
const alarm = computed(() =>
  lines.value.filter((line) => (line.values.at(-1) ?? -1) >= threshold.value).map((l) => l.name),
)
function at(s: Sample) {
  return new Date(s.sampled_at).toLocaleString()
}
function path(values: (number | null)[]) {
  return values
    .map((v, i) =>
      v === null
        ? ''
        : (values[i - 1] == null ? 'M' : 'L') + (i / (values.length - 1)) * 760 + ' ' + (100 - v),
    )
    .join(' ')
}
</script>
<template>
  <section class="stack chart">
    <div class="section-head">
      <h2>
        <ChartLine />
        资源历史
      </h2>
      <label>
        提醒阈值（%）
        <input type="number" min="1" max="100" v-model.number="threshold" />
      </label>
    </div>
    <p v-if="alarm.length && threshold >= 1 && threshold <= 100" class="notice warning">
      最近采样中，{{ alarm.join('、') }} 使用率达到 {{ threshold }}%。
    </p>
    <div v-if="history.length >= 2">
      <div class="tools-row">
        <small v-for="l in lines" :key="l.name">
          <i :style="{ background: l.color }" />
          {{ l.name }}
        </small>
      </div>
      <div class="plot">
        <div>
          <small>100%</small>
          <small>50%</small>
          <small>0%</small>
        </div>
        <svg
          role="img"
          aria-label="按采样顺序绘制的资源使用率曲线"
          viewBox="0 -2 760 104"
          preserveAspectRatio="none"
        >
          <path d="M0 0H760M0 50H760M0 100H760" stroke="var(--edge)" stroke-dasharray="5 4" />
          <path
            v-for="(line, i) in lines"
            :key="i"
            :d="path(line.values)"
            :stroke="line.color"
            stroke-width="2"
            fill="none"
            vector-effect="non-scaling-stroke"
            :stroke-dasharray="i % 2 ? '6 3' : undefined"
          />
        </svg>
      </div>
      <div class="section-head">
        <small>{{ at(history[0]) }}</small>
        <small>{{ at(history[history.length - 1]) }}</small>
      </div>
      <p class="footnote">
        按采样顺序排列，保留最近 {{ history.length }} 个点。GPU 峰值取该次采样中最高的单卡使用率。
      </p>
    </div>
    <p v-else class="footnote">采样两次后显示资源趋势。阈值提醒仅在此页面显示。</p>
  </section>
</template>
<style scoped>
.chart {
  border-top: 1px solid var(--edge);
  padding-top: 16px;
}
.chart label {
  display: flex;
  align-items: center;
  font-size: 13px;
}
.chart input {
  width: 74px;
}
.plot {
  display: grid;
  grid-template-columns: 40px minmax(0, 1fr);
  margin-block: 10px;
}
.plot > div {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.plot svg {
  width: 100%;
  height: 134px;
}
.chart i {
  display: inline-block;
  width: 10px;
  height: 10px;
  margin-right: 6px;
  border-radius: 3px;
}
</style>
