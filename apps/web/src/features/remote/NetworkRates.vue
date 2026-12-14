<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ArrowDownToLine, ArrowUpFromLine } from '@lucide/vue'
import type { Sample } from './types'

const props = defineProps<{ history: Sample[] }>()
const choice = ref('')
const latest = computed(() => props.history.at(-1))
const ports = computed(() => latest.value?.network || [])
watch(
  ports,
  (interfaces) => {
    if (!interfaces.some((item) => item.name === choice.value)) {
      choice.value = interfaces[0]?.name || ''
    }
  },
  { immediate: true },
)
const current = computed(() => ports.value.find((item) => item.name === choice.value))
const previous = computed(() =>
  props.history
    .map((sample) => ({
      at: sample.sampled_at,
      rate: sample.network?.find((item) => item.name === choice.value),
    }))
    .reverse(),
)
function speed(value?: number | null) {
  if (value == null) return '—'
  const units = ['B/s', 'KiB/s', 'MiB/s', 'GiB/s']
  let i = 0
  while (value >= 1024 && i < units.length - 1) {
    value /= 1024
    i++
  }
  return value.toFixed(i ? 2 : 1) + ' ' + units[i]
}
</script>

<template>
  <section v-if="current" class="network stack">
    <div class="tools-row">
      <strong>网络</strong>
      <select v-model="choice" aria-label="采样网卡">
        <option v-for="item in ports" :key="item.name" :value="item.name">{{ item.name }}</option>
      </select>
      <span>
        <ArrowDownToLine />
        接收 {{ speed(current.rx_bytes_per_second) }}
      </span>
      <span>
        <ArrowUpFromLine />
        发送 {{ speed(current.tx_bytes_per_second) }}
      </span>
    </div>
    <details>
      <summary>
        网卡速率历史
        <template v-if="latest?.network_seconds != null">
          · 本次采样 {{ latest.network_seconds.toFixed(2) }} 秒
        </template>
      </summary>
      <div class="records">
        <div class="row" v-for="(entry, i) in previous" :key="i">
          <small>{{ new Date(entry.at).toLocaleString() }}</small>
          <small>接收 {{ speed(entry.rate?.rx_bytes_per_second) }}</small>
          <small>发送 {{ speed(entry.rate?.tx_bytes_per_second) }}</small>
        </div>
      </div>
    </details>
  </section>
  <small v-else-if="latest">本次采样未获取到非回环网卡速率。</small>
</template>

<style scoped>
.network {
  font-size: 14px;
  background: var(--soft);
  border-radius: 10px;
  padding: 12px 16px;
}
.network span {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
.network span svg {
  color: var(--blue);
}
.records {
  max-height: 200px;
  overflow: auto;
}
.row {
  display: grid;
  grid-template-columns: 2fr 1fr 1fr;
  gap: 8px;
  padding: 8px 0;
  border-bottom: 1px solid var(--edge);
}
@media (max-width: 640px) {
  .row,
  .network .tools-row {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .network span {
    font-size: 13px;
    overflow-wrap: anywhere;
  }
  .network span svg {
    flex-shrink: 0;
  }
  .row > :first-child {
    grid-column: 1/-1;
  }
}
</style>
