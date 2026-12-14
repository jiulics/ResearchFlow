<script setup lang="ts">
import { computed } from 'vue'
import { Microchip } from '@lucide/vue'
import GpuReadings from './GpuReadings.vue'
import type { Card, Sample } from '../types'
import { amount, below, displayPercent, free, utilization } from './capacity'

const props = defineProps<{ cards: Card[]; history: Sample[]; minimum: number | null }>()
const rows = computed(() =>
  props.cards.map((card) => ({
    ...card,
    load: utilization(card.util),
    available: free(card),
    low: below(free(card), props.minimum),
  })),
)
</script>
<template>
  <div v-if="rows.length" class="graphics" aria-label="各卡显存余量">
    <section
      v-for="card in rows"
      :key="card.index"
      class="gpu-capacity"
      :class="{ low: card.low }"
      :aria-label="'GPU ' + card.index + ' 资源'"
    >
      <div>
        <strong>
          <Microchip />
          GPU {{ card.index }}
        </strong>
        <small>{{ card.name }}</small>
      </div>
      <div>
        <span>利用率 {{ displayPercent(card.load) }}</span>
        <progress
          v-if="card.load !== null"
          :aria-label="'GPU ' + card.index + ' 利用率'"
          :value="card.load"
          max="100"
        ></progress>
      </div>
      <div class="available">
        <strong>
          可用显存 {{ card.available === null ? '未采集' : card.available + ' MiB' }}
          <small class="shortage" v-if="card.low">余量不足</small>
        </strong>
        <small>已用 {{ amount(card.used) ?? '—' }} / {{ amount(card.total) ?? '—' }} MiB</small>
      </div>
      <GpuReadings :card="card" :history="history" />
    </section>
  </div>
  <p v-else class="footnote">未读取到 GPU 信息，请确认已安装 NVIDIA 驱动且能使用 nvidia-smi。</p>
</template>
<style scoped>
.graphics {
  display: grid;
  gap: 9px;
  grid-template-columns: minmax(0, 1fr);
}
.gpu-capacity {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 0.7fr) minmax(218px, 1fr);
  align-items: center;
  gap: 16px;
  background: var(--soft);
  padding: 14px 18px;
  border-radius: 10px;
  font-size: 14px;
  color: var(--body);
}
.gpu-capacity > div {
  display: grid;
  gap: 6px;
  min-width: 0;
  overflow-wrap: anywhere;
}
.gpu-capacity strong {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  color: var(--ink);
}
.gpu-capacity small {
  color: var(--muted);
  font-size: 13px;
}
.gpu-capacity progress::-webkit-progress-value {
  background: var(--teal);
}
.gpu-capacity.low {
  box-shadow: inset 3px 0 #d48b23;
}
.gpu-capacity .shortage {
  color: #874100;
  background: #ffe9bf;
  padding: 2px 6px;
  border-radius: 5px;
}
@media (max-width: 850px) {
  .gpu-capacity {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    gap: 12px;
  }
  .gpu-capacity > .available {
    grid-column: 1/-1;
  }
}
</style>
