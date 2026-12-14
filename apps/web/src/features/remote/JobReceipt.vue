<script setup lang="ts">
import { computed } from 'vue'
import { stages, type Job } from './types'
import LaunchDetails from './launch/LaunchDetails.vue'
import VerifyCode from './VerifyCode.vue'
const props = defineProps<{ serverId: number; job: Job }>()
const environment = computed(() =>
  Object.entries(props.job.context?.environment ?? {})
    .map(([field, value]) => field + '=' + value)
    .join(' · '),
)
const source = computed(() => props.job.context?.code_source)
const reused = computed(() => new Set(source.value?.reused_paths))
const origin = computed(() => source.value?.base_job_id || props.job.retry_of)
</script>

<template>
  <details>
    <summary>参数与状态记录 · {{ job.id.slice(0, 8) }}</summary>
    <div class="stack job-info">
      <LaunchDetails :job="job" />
      <small>
        工作目录
        <code>{{ job.directory }}</code>
      </small>
      <small>
        程序和参数
        <code>{{ JSON.stringify(job.argv) }}</code>
      </small>
      <small v-if="origin" class="code-origin">
        {{ job.retry_of ? '重试来源' : '代码来源' }}
        <RouterLink :to="{ name: 'servers', query: { server: serverId, job: origin } }">
          任务 {{ origin }}
        </RouterLink>
        <span v-if="source">复用 {{ reused.size }} 个文件</span>
      </small>
      <small v-if="job.context?.git_commit">填写的 Git 提交号 {{ job.context.git_commit }}</small>
      <small v-if="job.context?.code_sha256">代码快照 SHA-256 {{ job.context.code_sha256 }}</small>
      <small v-if="environment">提交时的 SSH 环境 · {{ environment }}</small>
      <small v-for="(digest, name) in job.files" :key="name">
        <span v-if="source">{{ reused.has(name) ? '复用' : '本机上传' }} ·</span>
        {{ name }} · SHA-256 {{ digest }}
      </small>
      <VerifyCode v-if="Object.keys(job.files).length" :server-id="serverId" :job-id="job.id" />
      <small v-for="(event, i) in job.events" :key="i">
        {{ new Date(event.created_at).toLocaleString() }} · {{ stages[event.state] }}
        {{ event.message }}
      </small>
      <small v-for="item in job.results" :key="item.run_id">
        <RouterLink :to="'/experiments?run=' + item.run_id">实验 #{{ item.run_id }}</RouterLink>
        · {{ item.relative_path }} · SHA-256 {{ item.sha256 }}
      </small>
    </div>
  </details>
</template>

<style scoped>
.code-origin {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 8px;
}
.code-origin a {
  color: var(--blue);
  text-decoration: underline;
  text-underline-offset: 3px;
}
</style>
