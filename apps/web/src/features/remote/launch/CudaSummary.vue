<script setup lang="ts">
import { computed } from 'vue'
import { cudaMapping, cudaSetting, deviceHint, type CudaDevices } from './cuda'

const props = defineProps<{ devices: CudaDevices; args: string[] }>()
const hint = computed(() => deviceHint(props.args))
</script>

<template>
  <div class="cuda-summary">
    <code v-if="devices?.length">{{ cudaSetting(devices) }}</code>
    <small v-else>{{ cudaSetting(devices) }}</small>
    <template v-if="devices?.length">
      <small>预期逻辑卡序 · 实际用卡请核对训练日志</small>
      <ul aria-label="预期逻辑卡序">
        <li v-for="line in cudaMapping(devices)" :key="line">{{ line }}</li>
      </ul>
    </template>
    <small v-if="hint" class="notice warning">{{ hint }}</small>
  </div>
</template>

<style scoped>
.cuda-summary {
  display: grid;
  gap: 6px;
  overflow-wrap: anywhere;
  min-width: 0;
}
.cuda-summary ul {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
  max-height: 10rem;
  overflow: auto;
}
.cuda-summary li {
  padding: 4px 8px;
  border: 1px solid var(--edge);
  border-radius: 6px;
  background: var(--soft);
  color: var(--ink);
  font-size: 13px;
  font-variant-numeric: tabular-nums;
}
</style>
