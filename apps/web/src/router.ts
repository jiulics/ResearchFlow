import type { Component } from 'vue'
import { createRouter, createWebHashHistory, type RouteRecordRaw } from 'vue-router'
import { LayoutDashboard, Folders, BookOpen, FlaskConical, Settings } from '@lucide/vue'
import { featureRoutes } from './features/routes'

declare module 'vue-router' {
  interface RouteMeta {
    title?: string
    icon?: Component
    nav?: boolean
    fullBleed?: boolean
  }
}

const routes: RouteRecordRaw[] = [
  {
    path: '/overview',
    name: 'overview',
    meta: { title: '工作台', icon: LayoutDashboard },
    component: () => import('./pages/Overview.vue'),
  },
  {
    path: '/projects',
    name: 'projects',
    meta: { title: '项目中心', icon: Folders },
    component: () => import('./pages/Projects.vue'),
  },
  {
    path: '/projects/:id',
    name: 'project-home',
    meta: { title: '项目首页', nav: false },
    component: () => import('./features/projects/ProjectHome.vue'),
  },
  {
    path: '/library',
    name: 'library',
    meta: { title: '文献中心', icon: BookOpen },
    component: () => import('./pages/Library.vue'),
  },
  {
    path: '/experiments',
    name: 'experiments',
    meta: { title: '实验中心', icon: FlaskConical },
    component: () => import('./pages/Experiments.vue'),
  },
  ...featureRoutes,
  {
    path: '/settings',
    name: 'settings',
    meta: { title: '设置', icon: Settings },
    component: () => import('./pages/Settings.vue'),
  },
]
export const navigation = routes.filter(
  (route) => route.meta?.nav !== false && route.meta?.title && !route.path.includes(':'),
)
export const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: '/', redirect: '/experiments' },
    ...routes,
    { path: '/:pathMatch(.*)*', redirect: '/overview' },
  ],
})
router.afterEach((route) => {
  document.title = route.meta.title + ' · 研流 ResearchFlow'
})
