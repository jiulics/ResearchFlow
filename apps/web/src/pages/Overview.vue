<script setup lang="ts">
import TaskBoard from '../features/planning/TaskBoard.vue'
import { isExample } from '../api/workspaceMode'
import { onMounted, computed } from 'vue'
import { ArrowRight, BookOpen, FolderOpen, FlaskConical, BookMarked, RefreshCw } from '@lucide/vue'
import { useCatalog } from '../stores/catalog'
import { displayDate, statusLabel } from '../utils/display'
const db = useCatalog()
const stats = computed(() => [
  {
    label: '进行中项目',
    value: db.projects.filter((p) => !p.archived).length,
    to: '/projects',
    icon: FolderOpen,
  },
  { label: '全部文献', value: db.papers.length, to: '/library', icon: BookOpen },
  {
    label: '正在阅读',
    value: db.papers.filter((p) => p.status === 'reading').length,
    to: '/library?view=reading',
    icon: BookMarked,
  },
  { label: '实验记录', value: db.runs.length, to: '/experiments', icon: FlaskConical },
])
const recentPapers = computed(() =>
  [...db.papers].sort((a, b) => b.updated_at.localeCompare(a.updated_at)).slice(0, 5),
)
const today = new Intl.DateTimeFormat('zh-CN', { dateStyle: 'full' }).format(new Date())
onMounted(db.reload)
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
      <button class="btn" :disabled="db.loading" @click="db.reload">
        <RefreshCw />
        刷新
      </button>
    </div>
  </div>
  <p v-if="db.error" class="notice error page-message" role="alert">{{ db.error }}</p>
  <section class="summary-grid">
    <RouterLink v-for="s in stats" :key="s.label" class="panel" :to="s.to">
      <component :is="s.icon" />
      <span>{{ s.label }}</span>
      <strong>{{ db.loading ? '…' : s.value }}</strong>
    </RouterLink>
  </section>
  <div class="overview-panels">
    <section class="panel">
      <div class="section-head">
        <h2>
          <BookOpen />
          最近文献
        </h2>
        <RouterLink to="/library" class="text-button">
          文献中心
          <ArrowRight />
        </RouterLink>
      </div>
      <RouterLink
        v-for="p in recentPapers"
        :key="p.id"
        class="recent-item"
        :to="p.version_id ? '/reader/' + p.id : '/library?paper=' + p.id"
      >
        <strong>{{ p.title }}</strong>
        <small>{{ statusLabel[p.status] }} · {{ displayDate(p.updated_at) }}</small>
      </RouterLink>
      <div v-if="!db.papers.length" class="empty">
        <BookOpen />
        导入 PDF 或书目，开始整理文献。
      </div>
    </section>
    <section class="panel">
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
        v-for="r in db.runs.slice(0, 5)"
        :key="r.id"
        class="recent-item"
        :to="'/experiments?run=' + r.id"
      >
        <strong>{{ r.name }}</strong>
        <small>{{ r.dataset || r.filename }} · {{ r.row_count }} 轮</small>
      </RouterLink>
      <div v-if="!db.runs.length" class="empty">
        <FlaskConical />
        导入训练日志或体验合成示例。
      </div>
    </section>
  </div>
  <TaskBoard />
</template>
