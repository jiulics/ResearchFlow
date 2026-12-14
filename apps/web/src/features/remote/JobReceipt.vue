<script setup lang="ts">
import { stages, type Job } from './types'
import VerifyCode from './VerifyCode.vue'
defineProps<{ serverId: number; job: Job }>()
</script>

<template>
  <details>
    <summary>参数与状态记录 · {{ job.id.slice(0, 8) }}</summary>
    <div class="stack job-info">
      <small v-if="job.retry_of">重试来源 {{ job.retry_of.slice(0, 8) }}</small>
      <code>{{ job.directory }}</code>
      <code>{{ JSON.stringify(job.argv) }}</code>
      <small v-if="job.context?.git_commit">填写的 Git 提交号 {{ job.context.git_commit }}</small>
      <small v-if="job.context?.code_sha256">代码快照 SHA-256 {{ job.context.code_sha256 }}</small>
      <small v-if="job.context?.environment?.system">
        提交时的 SSH 环境 ·
        <span v-for="(value, key) in job.context.environment" :key="key">
          {{ key }}={{ value }}
        </span>
      </small>
      <small v-for="(digest, name) in job.files" :key="name">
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
