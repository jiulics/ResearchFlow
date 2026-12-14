<script setup lang="ts">
import { ref } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowLeft, RefreshCw } from '@lucide/vue'
import { projectQuery } from './requests'
import type { Home } from './models'
import ReadingPanel from './ReadingPanel.vue'
import JobPanel from './JobPanel.vue'
import Resources from './Resources.vue'
import TaskBoard from '../planning/TaskBoard.vue'
import './projects.css'

const projectId = Number(useRoute().params.id)
const { data, busy, failure, reload } = projectQuery<Home>(() => '/projects/' + projectId + '/home')
const resources = ref<InstanceType<typeof Resources>>()
const board = ref<InstanceType<typeof TaskBoard>>()
async function refresh() {
  await Promise.all([reload(), resources.value?.reload(), board.value?.reload()])
}
</script>
<template>
  <div class="stack project-home">
    <div class="section-head">
      <RouterLink class="text-button" to="/projects">
        <ArrowLeft />
        项目中心
      </RouterLink>
      <button class="btn" :disabled="busy" @click="refresh">
        <RefreshCw />
        刷新项目
      </button>
    </div>
    <p v-if="failure" class="notice error" role="alert">{{ failure }}</p>
    <template v-if="data">
      <header class="panel project-hero" :style="{ '--project-hue': data.project.color }">
        <div class="stack">
          <div class="tools-row">
            <h1>{{ data.project.name }}</h1>
            <span v-if="data.project.archived" class="badge">已归档</span>
            <span class="badge" v-for="tag in data.project.tags" :key="tag">{{ tag }}</span>
          </div>
          <p v-if="data.project.description">{{ data.project.description }}</p>
          <p v-else>
            {{ data.counts.papers }} 篇文献 · {{ data.counts.runs }} 次实验 ·
            {{ data.counts.reports }} 份报告
          </p>
        </div>
        <div class="hero-progress" v-if="data.project.tasks">
          <small>研究计划</small>
          <strong>{{ data.project.completed }} / {{ data.project.tasks }} 项完成</strong>
          <progress
            :max="data.project.tasks"
            :value="data.project.completed"
            aria-label="项目完成情况"
          />
        </div>
      </header>
      <div class="project-columns">
        <div class="stack">
          <Resources ref="resources" :project="projectId" :counts="data.counts" @changed="reload" />
          <TaskBoard ref="board" :current="data.project" @changed="reload" />
        </div>
        <aside class="stack">
          <ReadingPanel :items="data.reading" :project="projectId" />
          <JobPanel :items="data.jobs" :project="projectId" :linked-count="data.counts.jobs" />
        </aside>
      </div>
    </template>
  </div>
</template>
<style scoped>
.project-hero {
  display: flex;
  gap: 24px;
  align-items: center;
  justify-content: space-between;
  padding: 24px 28px;
  overflow-wrap: anywhere;
  border-left: 5px solid var(--project-hue);
  background: linear-gradient(
    110deg,
    color-mix(in srgb, var(--project-hue) 7%, var(--surface)),
    var(--surface) 65%
  );
}
.project-hero .stack {
  gap: 7px;
  min-width: 0;
}
.project-hero p {
  line-height: 1.7;
  color: var(--body);
  font-size: 14px;
  white-space: pre-wrap;
}
.hero-progress {
  width: 175px;
  flex: none;
  display: grid;
  gap: 7px;
}
.hero-progress progress {
  width: 100%;
  accent-color: var(--teal);
  height: 8px;
}
.project-columns {
  display: grid;
  grid-template-columns: minmax(0, 1.55fr) minmax(320px, 1fr);
  gap: 16px;
  align-items: start;
}
@media (max-width: 1040px) {
  .project-columns {
    grid-template-columns: minmax(0, 1fr);
  }
}
@media (max-width: 620px) {
  .project-hero {
    padding: 18px;
    align-items: stretch;
    flex-direction: column;
    gap: 14px;
  }
  .hero-progress {
    width: 100%;
  }
}
</style>
