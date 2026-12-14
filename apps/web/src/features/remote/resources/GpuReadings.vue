<script setup lang="ts">
import { computed } from 'vue'
import { ChevronDown, Thermometer, Zap } from '@lucide/vue'
import type { Card, Sample } from '../types'
import { amount } from './capacity'
import { degrees, displayReading, trends } from './gpuReadings'
import { isolated, path } from './seriesPath'

const props = defineProps<{ card: Card; history: Sample[] }>()
const lines = computed(() => trends(props.card, props.history))
const collected = computed(() =>
  ['temperature_c', 'power_w', 'power_limit_w'].some((key) => key in props.card),
)
</script>

<template>
  <details v-if="collected" class="sensors">
    <summary :aria-label="'GPU ' + card.index + ' 温度和功耗趋势'">
      <span>
        <Thermometer />
        温度 {{ displayReading(degrees(card.temperature_c), '°C') }}
      </span>
      <span>
        <Zap />
        功耗 {{ displayReading(amount(card.power_w), 'W') }}
      </span>
      <span>功率上限 {{ displayReading(amount(card.power_limit_w), 'W') }}</span>
      <ChevronDown class="chevron" />
    </summary>
    <div class="trends">
      <div v-for="line in lines" :key="line.name">
        <strong>{{ line.name }} · {{ line.unit }}</strong>
        <template v-if="line.series">
          <svg
            :aria-label="'GPU ' + card.index + ' 历史' + line.name"
            role="img"
            viewBox="-4 -5 768 110"
            preserveAspectRatio="none"
          >
            <path d="M0 0H760M0 50H760M0 100H760" stroke="var(--edge)" stroke-dasharray="6 5" />
            <path
              :d="path(line.series.values)"
              :stroke="line.color"
              stroke-width="2"
              fill="none"
              vector-effect="non-scaling-stroke"
            />
            <circle
              v-for="point in isolated(line.series.values)"
              :key="point.x"
              :cx="point.x"
              :cy="point.y"
              :fill="line.color"
              r="4"
            />
          </svg>
          <small>
            最低 {{ line.series.min }} · 最高 {{ line.series.max }} · {{ line.series.count }} /
            {{ history.length }} 次有读数
          </small>
        </template>
        <small v-else>暂无读数</small>
      </div>
    </div>
    <small>按采样顺序显示相同编号与型号的显卡，读数缺失处留空。</small>
  </details>
</template>

<style scoped>
.sensors {
  grid-column: 1 / -1;
  border-top: 1px solid var(--edge);
  padding-top: 10px;
  font-size: 13px;
}
summary,
summary span {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}
summary {
  list-style: none;
  cursor: pointer;
  gap: 8px 22px;
  padding-block: 4px;
}
summary svg {
  width: 16px;
  height: 16px;
  color: var(--blue);
}
.chevron {
  margin-left: auto;
}
details[open] .chevron {
  transform: rotate(180deg);
}
.trends {
  display: grid;
  gap: 16px;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 240px), 1fr));
  padding-block: 14px;
}
.trends > div {
  display: grid;
  align-content: start;
  gap: 8px;
  min-width: 0;
}
.trends svg {
  height: 78px;
  width: 100%;
}
small {
  font-size: 12px;
  color: var(--muted);
}
</style>
