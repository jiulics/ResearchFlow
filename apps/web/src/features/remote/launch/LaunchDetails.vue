<script setup lang="ts">
import { computed } from 'vue'
import type { Job } from '../types'
import CudaSummary from './CudaSummary.vue'

const props = defineProps<{ job: Job }>()
const launch = computed(() => props.job.context?.launch)
</script>

<template>
  <section class="launch-details" aria-label="启动记录">
    <div>
      <small>指定启动程序</small>
      <code>{{ launch?.requested ?? job.argv[0] }}</code>
    </div>
    <template v-if="launch">
      <div>
        <small>systemd 核对路径</small>
        <code v-if="launch.unit_executable">{{ launch.unit_executable }}</code>
        <small v-else>尚无匹配记录</small>
      </div>
      <CudaSummary :devices="launch.cuda_visible_devices" :args="job.argv.slice(3)" />
    </template>
    <small v-else>旧任务未记录启动路径核验结果和 CUDA 设置。</small>
  </section>
</template>

<style scoped>
.launch-details {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 12px;
  border: 1px solid var(--edge);
  border-radius: 10px;
  padding: 12px;
  min-width: 0;
}
@media (min-width: 660px) {
  .launch-details {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
.launch-details > div {
  min-width: 0;
  display: grid;
  gap: 5px;
}
.launch-details > :last-child {
  grid-column: 1/-1;
}
</style>
