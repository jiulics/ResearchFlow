<script setup lang="ts">
import { ListChecks } from '@lucide/vue'
import { computed, defineAsyncComponent, ref, watch, onBeforeUnmount } from 'vue'
import ArtifactForm from './ArtifactForm.vue'
import JobReceipt from './JobReceipt.vue'
import JobControls from './JobControls.vue'
import TaskOutput from './TaskOutput.vue'
import ReminderOption from './reminders/ReminderOption.vue'
import { canFollow, ended, type LogView } from './follow'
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
  if (!job || output?.id !== id || !canFollow(job.state, output)) {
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
      <JobControls
        :job="job"
        :busy="busy"
        :server-id="serverId"
        :showing-log="log?.id === job.id"
        @curve="curveId = job.id"
        @act="emit('act', job, $event)"
      />
      <ReminderOption
        v-if="!ended(job.state)"
        :server-id="serverId"
        :server-name="serverName"
        :job="job"
      />
      <TaskOutput
        v-if="log?.id === job.id"
        :output="log"
        :can-follow="canFollow(job.state, log)"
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
