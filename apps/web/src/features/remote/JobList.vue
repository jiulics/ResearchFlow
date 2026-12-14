<script setup lang="ts">
import { ListChecks, RefreshCw, FileText, Square, RotateCcw } from '@lucide/vue'
import { ref, watch, onBeforeUnmount } from 'vue'
import ArtifactForm from './ArtifactForm.vue'
import { stages, type Action, type Job, type Stage } from './types'
const props = defineProps<{
  serverId: number
  jobs: Job[]
  busy: boolean
  log?: { id: string; log: string }
}>()
const emit = defineEmits<{ act: [job: Job, action: Action] }>()
const ended = (state: Stage) => ['succeeded', 'failed', 'stopped'].includes(state)
const following = ref('')
let timer: number | undefined
watch(following, (id) => {
  window.clearInterval(timer)
  if (id)
    timer = window.setInterval(() => {
      if (document.hidden || props.busy) return
      const job = props.jobs.find((item) => item.id === id)
      if (!job || props.log?.id !== id) {
        following.value = ''
        return
      }
      emit('act', job, 'log')
    }, 10000)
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
    <p v-if="!jobs.length" class="footnote">
      这里显示由本工作台提交的任务。刷新状态和查看日志时会连接对应服务器。
    </p>
    <article class="job stack" v-for="job in jobs" :key="job.id">
      <div class="section-head">
        <h3>
          {{ job.name }}
          <span class="badge">{{ stages[job.state] }}</span>
        </h3>
        <small>{{ job.template }} · {{ new Date(job.created_at).toLocaleString() }}</small>
      </div>
      <p v-if="job.message" class="notice warning">{{ job.message }}</p>
      <details>
        <summary>参数与状态记录 · {{ job.id.slice(0, 8) }}</summary>
        <div class="stack job-info">
          <small v-if="job.retry_of">重试来源 {{ job.retry_of.slice(0, 8) }}</small>
          <code>{{ job.directory }}</code>
          <code>{{ JSON.stringify(job.argv) }}</code>
          <small v-for="(digest, name) in job.files" :key="name">
            {{ name }} · SHA-256 {{ digest }}
          </small>
          <small v-for="(event, i) in job.events" :key="i">
            {{ new Date(event.created_at).toLocaleString() }} · {{ stages[event.state] }}
            {{ event.message }}
          </small>
        </div>
      </details>
      <div class="tools-row">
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
      <template v-if="log?.id === job.id">
        <div class="section-head">
          <small>上次读取的日志末尾 · 最多 16 KiB</small>
          <label class="auto">
            <input
              type="checkbox"
              :checked="following === job.id"
              @change="following = following === job.id ? '' : job.id"
            />
            每 10 秒读取日志
          </label>
        </div>
        <pre tabindex="0">{{ log.log || '日志为空' }}</pre>
      </template>
      <ArtifactForm :server-id="serverId" :job-id="job.id" />
    </article>
  </section>
</template>
