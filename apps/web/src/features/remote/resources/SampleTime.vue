<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import type { SampleSource } from './useSampling'
const props = defineProps<{ source: SampleSource; at?: string }>()
const expired = ref(false)
let timer: number | undefined
const time = computed(() => Date.parse(props.at || ''))
watch(
  [time, () => props.source],
  ([stamp, source]) => {
    window.clearTimeout(timer)
    const remaining = stamp + 90000 - Date.now()
    expired.value = !Number.isFinite(stamp) || remaining <= 0
    if (source === 'current' && !expired.value)
      timer = window.setTimeout(() => {
        expired.value = true
      }, remaining)
  },
  { immediate: true },
)
onBeforeUnmount(() => window.clearTimeout(timer))
const label = computed(() => {
  if (props.source === 'interrupted')
    return props.at ? '采样中断，显示上次记录' : '采样中断，暂无记录'
  if (!props.at) return '尚未采样'
  if (props.source === 'history') return '历史采样'
  if (expired.value) return '上次采样，需刷新'
  return '采样于'
})
</script>

<template>
  <small
    class="sample-time"
    :class="{ old: source === 'interrupted' || (source === 'current' && expired) }"
  >
    {{ label }}
    <time v-if="Number.isFinite(time)" :datetime="at">
      {{ new Date(time).toLocaleString('zh-CN', { hour12: false }) }}
    </time>
  </small>
</template>
<style scoped>
.sample-time {
  line-height: 1.7;
  color: var(--muted);
  overflow-wrap: anywhere;
}
.old {
  color: var(--ink);
  font-weight: 600;
}
.old::before {
  content: '';
  display: inline-block;
  width: 8px;
  height: 8px;
  margin-right: 6px;
  border-radius: 50%;
  background: #d48b23;
}
</style>
