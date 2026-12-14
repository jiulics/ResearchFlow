<script setup lang="ts">
import { ChartLine, FileText, RefreshCw, RotateCcw, Square, Unlink } from '@lucide/vue'
import { computed } from 'vue'
import { ended } from './follow'
import { canStop } from './jobActions'
import { progress } from './progress'
import { jobPath } from './reminders/session'
import type { Action, Job } from './types'

const props = defineProps<{ job: Job; busy: boolean; serverId: number; showingLog: boolean }>()
const emit = defineEmits<{ act: [action: Action]; curve: [] }>()
const cursor = computed(() => progress(jobPath(props.serverId, props.job.id))?.log?.cursor)
</script>
<template>
  <p v-if="job.state === 'unknown'" class="footnote">
    暂时无法确认训练状态。连接恢复后，请刷新状态核对原任务。
  </p>
  <p v-else-if="job.state === 'missing'" class="footnote">
    服务器未找到这次训练的服务记录，自动跟踪已暂停。可刷新状态再次核对，或仅结束本地跟踪。
  </p>
  <p v-else-if="job.state === 'detached'" class="footnote">
    远端结果仍未知。可手动读取日志和指标，重试前请先确认原训练是否仍在运行。
  </p>
  <div class="tools-row">
    <button class="btn" :disabled="busy" @click="emit('curve')">
      <ChartLine />
      查看指标曲线
    </button>
    <button class="btn" v-if="!ended(job.state)" :disabled="busy" @click="emit('act', 'refresh')">
      <RefreshCw />
      刷新状态
    </button>
    <button class="btn" :disabled="busy" @click="emit('act', 'log')">
      <FileText />
      读取日志
    </button>
    <button class="btn" v-if="ended(job.state)" :disabled="busy" @click="emit('act', 'retry')">
      <RotateCcw />
      重试
    </button>
    <button
      class="btn"
      v-else-if="job.state === 'missing'"
      :disabled="busy"
      @click="emit('act', 'detach')"
    >
      <Unlink />
      结束本地跟踪
    </button>
    <button
      class="btn"
      v-else-if="canStop(job.state)"
      :disabled="busy"
      @click="emit('act', 'stop')"
    >
      <Square />
      停止训练
    </button>
  </div>
  <small v-if="cursor && !showingLog">
    日志可从第 {{ cursor.toLocaleString() }} 字节处续读 · 仅本窗口
  </small>
</template>
