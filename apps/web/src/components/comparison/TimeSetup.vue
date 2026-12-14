<script setup lang="ts">
import { computed } from 'vue'
import type { Detail, TimeUnit } from '../../types/experiment'
import { timeUnits, type Timing } from './elapsed'

const props = defineProps<{ runs: Detail[]; problem?: string; timing?: Timing }>()
const enabled = defineModel<boolean>('enabled', { required: true })
const units = defineModel<(TimeUnit | '')[]>('units', { required: true })
const times = computed(() => props.timing?.ticks)
function setUnit(index: number, event: Event) {
  const next = [...units.value]
  next[index] = (event.target as HTMLSelectElement).value as TimeUnit | ''
  units.value = next
}
</script>

<template>
  <div class="axis-setup">
    <div class="segment" role="group" aria-label="训练曲线横轴">
      <button type="button" :aria-pressed="!enabled" @click="enabled = false">按轮次</button>
      <button type="button" :aria-pressed="enabled" @click="enabled = true">按耗时</button>
    </div>
    <template v-if="enabled">
      <div class="tools-row">
        <label v-for="(run, i) in runs" :key="run.id">
          <span :title="run.name">{{ run.name }} · time</span>
          <select
            :aria-label="run.name + ' 的时间单位'"
            :value="units[i] || ''"
            @change="setUnit(i, $event)"
          >
            <option value="">选择单位</option>
            <option v-for="(label, value) in timeUnits" :key="value" :value="value">
              {{ label }}
            </option>
          </select>
        </label>
      </div>
      <p v-if="problem" class="notice warning" role="status">{{ problem }}当前按轮次显示。</p>
      <p v-else-if="!times" class="footnote">
        请为每份日志选择累计耗时的单位。选好后横轴将切换为秒。
      </p>
      <p v-else class="footnote">
        可比较范围为 {{ times[0] }} 至 {{ times.at(-1) }} 秒。每次实验取预算内最后一条实测记录。
        <template v-if="timing?.repeated">同一耗时有多轮记录时，选轮次最大的一条。</template>
      </p>
    </template>
  </div>
</template>

<style scoped>
.axis-setup {
  display: grid;
  justify-items: start;
  gap: 10px;
  margin-top: 14px;
}
.axis-setup label {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  min-width: 0;
}
.axis-setup label span {
  max-width: 18ch;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.axis-setup select {
  padding: 6px 10px;
}
.axis-setup .footnote,
.axis-setup .notice {
  margin: 0;
}
</style>
