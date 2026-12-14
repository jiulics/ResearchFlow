<script setup lang="ts">
import { ArrowRight, Activity, Server } from '@lucide/vue'
import { stages } from '../remote/types'
import { target, stamp } from './links'
import type { JobItem } from './models'
defineProps<{ items: JobItem[]; project?: number; linkedCount?: number }>()
</script>
<template>
  <section class="panel project-panel" aria-label="待跟进训练">
    <div class="section-head">
      <h2>
        <Activity />
        待跟进训练
      </h2>
      <RouterLink
        class="text-button"
        :to="project ? '/projects/' + project + '?section=jobs' : '/servers'"
      >
        {{ project ? '任务列表' : '服务器' }}
        <ArrowRight />
      </RouterLink>
    </div>
    <p class="footnote">显示最近一次本地记录，实时状态可在服务器页刷新。</p>
    <component
      v-for="job in items"
      :key="job.id"
      :is="job.server_id ? 'RouterLink' : 'div'"
      :to="target('jobs', job)"
      class="project-line"
    >
      <span class="project-label">
        <strong :title="job.name">{{ job.name }}</strong>
        <small>
          {{ job.server || '配置已移除' }} · {{ job.id.slice(0, 8) }} · {{ stamp(job.updated_at) }}
        </small>
      </span>
      <span class="badge" :class="{ live: job.state === 'running' }">
        {{ stages[job.state] || '待核对' }}
      </span>
    </component>
    <p v-if="!items.length" class="project-empty">
      <Server />
      {{
        project && !linkedCount
          ? '在项目资料中关联已有训练任务，即可跟进进度。'
          : '暂无待跟进的训练任务。'
      }}
    </p>
  </section>
</template>
<style scoped>
.badge {
  flex: none;
}
.live {
  color: var(--teal);
  background: color-mix(in srgb, var(--teal) 10%, transparent);
}
</style>
