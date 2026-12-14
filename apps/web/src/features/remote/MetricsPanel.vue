<script setup lang="ts">
import ResourceChart from './ResourceChart.vue'
import NetworkRates from './NetworkRates.vue'
import { computed } from 'vue'
import { Activity, Cpu, HardDrive, MemoryStick, Microchip } from '@lucide/vue'
import type { Sample, Usage } from './types'
const props = defineProps<{ data?: Sample; history: Sample[] }>()
function percent(usage?: Usage) {
  return usage?.total ? Math.round((usage.used / usage.total) * 100) : null
}
function space(usage?: Usage, divisor = 1) {
  return usage
    ? (usage.used / divisor).toFixed(1) + ' / ' + (usage.total / divisor).toFixed(1) + ' GiB'
    : '—'
}
const cards = computed(() => [
  { name: 'CPU', usage: props.data?.cpu, detail: '处理器使用率', icon: Cpu },
  {
    name: '内存',
    usage: percent(props.data?.memory),
    detail: space(props.data?.memory, 2 ** 20),
    icon: MemoryStick,
  },
  {
    name: '主目录磁盘',
    usage: percent(props.data?.disk),
    detail: space(props.data?.disk, 2 ** 30),
    icon: HardDrive,
  },
])
</script>
<template>
  <section class="panel stack">
    <div class="section-head">
      <h2>
        <Activity />
        资源概览
      </h2>
      <small>
        {{ data ? '采样于 ' + new Date(data.sampled_at).toLocaleString() : '尚未采样' }}
      </small>
    </div>
    <div class="resources">
      <article v-for="card in cards" :key="card.name">
        <span>
          <component :is="card.icon" />
          {{ card.name }}
        </span>
        <strong>{{ card.usage == null ? '—' : card.usage + '%' }}</strong>
        <progress :aria-label="card.name" :value="card.usage ?? 0" max="100"></progress>
        <small>{{ card.detail }}</small>
      </article>
    </div>
    <div v-for="gpu in data?.gpus" :key="gpu.index" class="gpu">
      <span>
        <Microchip />
        GPU {{ gpu.index }} · {{ gpu.name }}
      </span>
      <strong>{{ gpu.util == null ? '—' : gpu.util + '%' }}</strong>
      <progress :aria-label="'GPU ' + gpu.index" :value="gpu.util ?? 0" max="100"></progress>
      <small>显存 {{ gpu.used ?? '—' }} / {{ gpu.total ?? '—' }} MiB</small>
    </div>
    <p v-if="data && !data.gpus.length" class="footnote">
      未读取到 GPU 信息，请确认已安装 NVIDIA 驱动且能使用 nvidia-smi。
    </p>
    <NetworkRates :history="history" />
    <ResourceChart :history="history" />
  </section>
</template>
