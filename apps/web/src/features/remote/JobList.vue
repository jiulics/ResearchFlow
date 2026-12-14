<script setup lang="ts">
import { ListChecks, RefreshCw, FileText, Square, RotateCcw, ChartLine } from '@lucide/vue'
import { computed, defineAsyncComponent, ref, watch, onBeforeUnmount } from 'vue'
import ArtifactForm from './ArtifactForm.vue'
import JobReceipt from './JobReceipt.vue'
import TaskOutput from './TaskOutput.vue'
import ReminderOption from './reminders/ReminderOption.vue'
import { ended, type LogView } from './follow'
import { stages, type Action, type Job, type JobResult } from './types'
const RemoteCurve = defineAsyncComponent(() => import('./metrics/RemoteCurve.vue'))
const props = defineProps<{
  serverId: number
  serverName: string
  jobs: Job[]
  focusedJob: string
  busy: boolean
  log?: LogView
}>()
const emit = defineEmits<{ act: [job: Job, action: Action]; updated: [job: Job] }>()
const curveId = ref('')
const selected = computed(() => props.jobs.find((item) => item.id === curveId.value))
function archived(jobId: string, result: JobResult) {
  const current = props.jobs.find((item) => item.id === jobId)
  if (!current) return
  const previous = current.results?.filter((item) => item.run_id !== result.run_id) ?? []
  emit('updated', { ...current, results: [result, ...previous] })
}
const following = ref('')
const notice = ref('')
let timer: number | undefined
watch(
  () => props.jobs,
  (jobs, previous) => {
    for (const job of jobs) {
      const old = previous.find((row) => row.id === job.id)
      if (old && old.state !== job.state) {
        notice.value = job.name + ' · ' + stages[old.state] + ' → ' + stages[job.state]
      }
    }
  },
)
watch([following, () => props.log, () => props.jobs, curveId], ([id, output, jobs]) => {
  window.clearInterval(timer)
  if (!id || curveId.value) return
  const job = jobs.find((item) => item.id === id)
  if (!job || output?.id !== id || (ended(job.state) && !output.more && !output.waiting)) {
    following.value = ''
    return
  }
  timer = window.setInterval(
    () => {
      if (!document.hidden && !props.busy) emit('act', job, 'log')
    },
    output.more && !output.waiting ? 1000 : 10000,
  )
})
onBeforeUnmount(() => window.clearInterval(timer))
</script>
<template>
  <section class="panel stack">
    <div class="section-head">
      <h2>
        <ListChecks />
        训练记录
      </h2>
      <small>{{ jobs.length }} 个任务</small>
    </div>
    <p class="notice" role="status" v-if="notice">{{ notice }}</p>
    <p v-if="!jobs.length" class="footnote">
      这里显示由本工作台提交的任务。刷新状态和查看日志时会连接对应服务器。
    </p>
    <article
      class="job stack"
      v-for="job in jobs"
      :key="job.id"
      :id="'job-' + job.id"
      :aria-current="focusedJob === job.id ? 'true' : undefined"
      tabindex="-1"
    >
      <div class="section-head">
        <h3>
          {{ job.name }}
          <span class="badge">{{ stages[job.state] }}</span>
        </h3>
        <small>{{ job.template }} · {{ new Date(job.created_at).toLocaleString() }}</small>
      </div>
      <p v-if="job.message" class="notice warning">{{ job.message }}</p>
      <JobReceipt :server-id="serverId" :job="job" />
      <div class="tools-row">
        <button class="btn" :disabled="busy" @click="curveId = job.id">
          <ChartLine />
          查看指标曲线
        </button>
        <button
          class="btn"
          v-if="!ended(job.state)"
          :disabled="busy"
          @click="$emit('act', job, 'refresh')"
        >
          <RefreshCw />
          刷新状态
        </button>
        <button class="btn" :disabled="busy" @click="$emit('act', job, 'log')">
          <FileText />
          读取日志
        </button>
        <button
          class="btn"
          v-if="ended(job.state)"
          :disabled="busy"
          @click="$emit('act', job, 'retry')"
        >
          <RotateCcw />
          重试
        </button>
        <button class="btn" v-else :disabled="busy" @click="$emit('act', job, 'stop')">
          <Square />
          停止训练
        </button>
      </div>
      <ReminderOption
        v-if="!ended(job.state)"
        :server-id="serverId"
        :server-name="serverName"
        :job="job"
      />
      <TaskOutput
        v-if="log?.id === job.id"
        :output="log"
        :done="ended(job.state)"
        :following="following === job.id"
        @toggle="following = following === job.id ? '' : job.id"
      />
      <ArtifactForm :server-id="serverId" :job-id="job.id" @archived="archived(job.id, $event)" />
    </article>
    <RemoteCurve
      v-if="selected"
      :key="selected.id"
      :job="selected"
      :server-id="serverId"
      @updated="emit('updated', $event)"
      @archived="archived(curveId, $event)"
      @close="curveId = ''"
    />
  </section>
</template>

<style scoped>
.job[aria-current='true'] {
  border-top-color: var(--blue);
  box-shadow: inset 3px 0 var(--blue);
  padding-left: 14px;
}
</style>
