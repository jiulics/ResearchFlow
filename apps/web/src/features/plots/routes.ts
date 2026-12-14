import { ChartSpline } from '@lucide/vue'
import type { RouteRecordRaw } from 'vue-router'

export const plotRoutes: RouteRecordRaw[] = [
  {
    path: '/plots',
    name: 'plots',
    meta: { title: '科研绘图', icon: ChartSpline },
    component: () => import('./PlotPage.vue'),
  },
]
