import type { RouteRecordRaw } from 'vue-router'
import { Server } from '@lucide/vue'

export const remoteRoutes: RouteRecordRaw[] = [
  {
    path: '/servers',
    name: 'servers',
    component: () => import('./ServerPage.vue'),
    meta: { title: '服务器', icon: Server },
  },
]
