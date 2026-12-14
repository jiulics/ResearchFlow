import type { RouteRecordRaw } from 'vue-router'
import { BookOpen, BrainCircuit, NotebookPen, FileChartColumn } from '@lucide/vue'

import { remoteRoutes } from './remote/routes'
export const featureRoutes: RouteRecordRaw[] = [
  ...remoteRoutes,
  {
    path: '/reader/:id',
    name: 'reader',
    component: () => import('./reader/ReaderPage.vue'),
    meta: { title: '论文阅读', icon: BookOpen, nav: false, fullBleed: true },
  },
  {
    path: '/knowledge',
    name: 'knowledge',
    component: () => import('./knowledge/NotebookPage.vue'),
    meta: { title: '知识笔记', icon: NotebookPen },
  },
  {
    path: '/assistant',
    name: 'assistant',
    component: () => import('./ai/AssistantPage.vue'),
    meta: { title: 'AI 科研助手', icon: BrainCircuit },
  },
  {
    path: '/reports',
    name: 'reports',
    component: () => import('./knowledge/ReportsPage.vue'),
    meta: { title: '成果中心', icon: FileChartColumn },
  },
]
