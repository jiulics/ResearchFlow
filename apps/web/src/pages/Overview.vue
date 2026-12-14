<script setup lang="ts">
import { ref } from 'vue'
import { ArrowRight, BookOpen, FolderOpen, FlaskConical, BookMarked, RefreshCw } from '@lucide/vue'
import { isExample } from '../api/workspaceMode'
import TaskBoard from '../features/planning/TaskBoard.vue'
import JobPanel from '../features/projects/JobPanel.vue'
import ReadingPanel from '../features/projects/ReadingPanel.vue'
import { projectQuery } from '../features/projects/requests'
import type { Overview } from '../features/projects/models'
import '../features/projects/projects.css'

const board = ref<InstanceType<typeof TaskBoard>>()
const { data, busy, failure, reload } = projectQuery<Overview>(() => '/projects/overview')
const stats = [
  { key: 'projects', label: '进行中项目', to: '/projects', icon: FolderOpen },
  { key: 'papers', label: '全部文献', to: '/library', icon: BookOpen },
  { key: 'reading', label: '正在阅读', to: '/library?view=reading', icon: BookMarked },
  { key: 'runs', label: '实验记录', to: '/experiments', icon: FlaskConical },
] as const
const today = new Intl.DateTimeFormat('zh-CN', { dateStyle: 'full' }).format(new Date())
async function refresh() {
  await Promise.all([reload(), board.value?.reload()])
}
</script>
<template>
  <div class="page-heading">
    <div>
      <h1>工作台</h1>
      <p>{{ today }}</p>
    </div>
    <div class="page-actions">
      <RouterLink v-if="!isExample" class="btn" to="/tour">
        体验完整项目
        <ArrowRight />
      </RouterLink>
      <button class="btn" :disabled="busy" @click="refresh">
        <RefreshCw />
        刷新
      </button>
    </div>
  </div>
  <p v-if="failure" class="notice error page-message" role="alert">{{ failure }}</p>
  <section class="summary-grid">
    <RouterLink v-for="s in stats" :key="s.key" class="panel" :to="s.to">
      <component :is="s.icon" />
      <span>{{ s.label }}</span>
      <strong>{{ data?.stats[s.key] ?? '…' }}</strong>
    </RouterLink>
  </section>
  <template v-if="data">
    <div class="overview-panels">
      <section class="panel project-panel" aria-label="我的项目">
        <div class="section-head">
          <h2>
            <FolderOpen />
            我的项目
          </h2>
          <RouterLink to="/projects" class="text-button">
            项目中心
            <ArrowRight />
          </RouterLink>
        </div>
        <RouterLink
          v-for="p in data.projects.slice(0, 4)"
          :key="p.id"
          class="project-line"
          :to="'/projects/' + p.id"
        >
          <span class="project-label">
            <strong :title="p.name">{{ p.name }}</strong>
          </span>
          <small v-if="p.archived">已归档</small>
          <ArrowRight />
        </RouterLink>
        <p v-if="!data.projects.length" class="project-empty">
          <FolderOpen />
          建立项目，将论文、实验和报告放在一起。
        </p>
      </section>
      <ReadingPanel :items="data.reading" />
      <section class="panel project-panel">
        <div class="section-head">
          <h2>
            <FlaskConical />
            最近实验
          </h2>
          <RouterLink to="/experiments" class="text-button">
            实验中心
            <ArrowRight />
          </RouterLink>
        </div>
        <RouterLink
          v-for="r in data.runs"
          :key="r.id"
          class="project-line"
          :to="'/experiments?run=' + r.id"
        >
          <span class="project-label">
            <strong>{{ r.name }}</strong>
            <small>{{ r.dataset || r.filename }} · {{ r.row_count }} 轮</small>
          </span>
        </RouterLink>
        <p v-if="!data.runs.length" class="project-empty">
          <FlaskConical />
          导入训练日志或体验合成示例。
        </p>
      </section>
      <JobPanel :items="data.jobs" />
    </div>
    <div class="overview-tasks"><TaskBoard ref="board" :projects="data.projects" /></div>
  </template>
</template>
<style scoped>
.overview-tasks {
  margin-top: 16px;
}
.project-line .lucide {
  color: var(--muted);
}
</style>
