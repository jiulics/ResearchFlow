import type { RouteRecordRaw } from 'vue-router'
import { BookOpen, BrainCircuit, NotebookPen, FileChartColumn } from '@lucide/vue'

import { plotRoutes } from './plots/routes'
import { remoteRoutes } from './remote/routes'
export const featureRoutes: RouteRecordRaw[] = [
  {
    path: '/tour',
    name: 'tour',
    component: () => import('./example/TourPage.vue'),
    meta: { title: '示例项目', nav: false },
  },
  ...remoteRoutes,
  ...plotRoutes,
  {
    path: '/archive',
    name: 'archive',
    component: () => import('./experiments/ArchivePage.vue'),
    meta: { title: '实验档案', nav: false },
  },
  {
    path: '/fulltext',
    name: 'fulltext',
    component: () => import('./fulltext/FullTextPage.vue'),
    meta: { title: '全文检索', nav: false },
  },
  {
    path: '/annotations',
    name: 'annotations',
    component: () => import('./annotations/AnnotationPage.vue'),
    meta: { title: '批注总览', nav: false },
  },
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
