<script setup lang="ts">
import { computed, ref } from 'vue'
import { Activity, Cpu, HardDrive, MemoryStick, SlidersHorizontal } from '@lucide/vue'
import ResourceChart from './ResourceChart.vue'
import NetworkRates from './NetworkRates.vue'
import GpuCapacity from './resources/GpuCapacity.vue'
import SampleTime from './resources/SampleTime.vue'
import ThresholdEditor from './resources/ThresholdEditor.vue'
import {
  displayPercent,
  fraction,
  free,
  gibibytes,
  lowDisk,
  summary,
  utilization,
  warnings,
} from './resources/capacity'
import { readLimits, saveLimits, type Limits } from './resources/limits'
import type { SampleSource } from './resources/useSampling'
import type { Sample } from './types'

const props = defineProps<{
  data?: Sample
  history: Sample[]
  serverId: number
  source: SampleSource
}>()
const limits = ref(readLimits(props.serverId))
const editing = ref(false)
const saved = ref(true)
const alerts = computed(() => warnings(props.data, limits.value))
const diskFree = computed(() => free(props.data?.disk))

function apply(settings: Limits) {
  limits.value = settings
  saved.value = saveLimits(props.serverId, settings)
}
const cards = computed(() => [
  { name: 'CPU', usage: utilization(props.data?.cpu), detail: '处理器使用率', icon: Cpu },
  {
    name: '内存',
    usage: fraction(props.data?.memory),
    detail: summary(props.data?.memory, 2 ** 20),
    icon: MemoryStick,
  },
  {
    name: '主目录磁盘',
    usage: fraction(props.data?.disk),
    detail: summary(props.data?.disk),
    icon: HardDrive,
    disk: true,
    low: lowDisk(props.data?.disk, limits.value.diskGiB),
  },
])
</script>

<template>
  <section class="panel stack" aria-label="资源概览">
    <div class="section-head capacity-head">
      <h2>
        <Activity />
        资源概览
      </h2>
      <SampleTime :source="source" :at="data?.sampled_at" />
      <button class="btn" @click="editing = true">
        <SlidersHorizontal />
        提醒设置
      </button>
    </div>
    <p v-if="!saved" class="notice warning">当前环境无法保存设置，本次更改只在当前页面生效。</p>
    <div class="notice warning limits-summary" v-if="alerts.length" role="status">
      <p v-for="alert in alerts" :key="alert">{{ alert }}</p>
    </div>
    <div class="resources">
      <article v-for="card in cards" :key="card.name" :class="{ low: card.low }">
        <span>
          <component :is="card.icon" />
          {{ card.name }}
        </span>
        <strong>{{ displayPercent(card.usage) }}</strong>
        <progress
          v-if="card.usage !== null"
          :aria-label="card.name"
          :value="card.usage"
          max="100"
        ></progress>
        <small>{{ card.detail }}</small>
        <small
          class="disk-free"
          v-if="card.disk"
          :title="diskFree === null ? undefined : diskFree.toLocaleString() + ' 字节'"
        >
          可用空间 {{ diskFree === null ? '未采集' : gibibytes(diskFree) + ' GiB' }}
        </small>
      </article>
    </div>
    <GpuCapacity v-if="data" :cards="data.gpus" :history="history" :minimum="limits.gpuMiB" />
    <NetworkRates :history="history" />
    <ResourceChart :history="history" />
    <ThresholdEditor v-if="editing" :limits="limits" @close="editing = false" @apply="apply" />
  </section>
</template>

<style scoped>
.capacity-head button {
  margin-left: auto;
}
.limits-summary {
  flex-wrap: wrap;
  gap: 3px 20px;
}
.limits-summary p {
  overflow-wrap: anywhere;
}
.limits-summary p::before {
  content: '•';
  margin-right: 6px;
}
.resources article.low {
  box-shadow: inset 3px 0 #d48b23;
}
.resources article {
  align-content: start;
  overflow-wrap: anywhere;
}
.disk-free {
  color: var(--ink);
  font-weight: 600;
}
@media (max-width: 700px) {
  .limits-summary {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
  }
  .capacity-head .sample-time {
    order: 1;
    width: 100%;
  }
}
</style>
