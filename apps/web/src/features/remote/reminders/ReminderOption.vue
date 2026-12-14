<script setup lang="ts">
import { computed } from 'vue'
import { isExample } from '../../../api/workspaceMode'
import type { Job } from '../types'
import { cancel, enable, enabled, jobPath } from './session'

const props = defineProps<{ serverId: number; serverName: string; job: Job }>()
const path = computed(() => jobPath(props.serverId, props.job.id))
const active = computed(() => enabled(path.value))
function toggle() {
  if (active.value) cancel(path.value)
  else enable(props.serverId, props.serverName, props.job)
}
</script>
<template>
  <div v-if="!isExample && (job.state !== 'missing' || active)" class="tools-row">
    <label class="auto">
      <input
        type="checkbox"
        :checked="active"
        :aria-describedby="'reminder-' + job.id"
        @change="toggle"
      />
      训练结束提醒
    </label>
    <small :id="'reminder-' + job.id">
      <template v-if="job.state === 'missing'">提醒已暂停 · 手动刷新状态核实任务后可继续</template>
      <template v-else>仅本窗口 · 每 30 秒通过 SSH 只读核对，切换页面后继续</template>
    </small>
  </div>
</template>
