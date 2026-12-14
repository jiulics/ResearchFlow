<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { Bell, X } from '@lucide/vue'
import { forgetProgress } from '../progress'
import { ended } from '../follow'
import { stages } from '../types'
import { cancel, clearReminders, reminders, type Reminder } from './session'
import './reminder.css'

const primary = computed(() => reminders.value[0])
const modal = ref<HTMLDialogElement>()
const link = (item: Reminder) => ({
  path: '/servers',
  query: { server: item.serverId, job: item.id },
})
const label = (item: Reminder) => item.name + ' · ' + stages[item.state]
const retry = (item: Reminder) =>
  item.state === 'missing'
    ? ' · 提醒已暂停，请手动刷新状态'
    : item.misses
      ? ' · 重试间隔 ' + Math.min(2, item.misses) + ' 分钟'
      : ''
function open(item: Reminder) {
  modal.value?.close()
  const job = document.getElementById('job-' + item.id)
  if (job?.getAttribute('aria-current') === 'true') {
    job.focus({ preventScroll: true })
    job.scrollIntoView({ block: 'center' })
  }
}
function dismiss(item: Reminder) {
  if (reminders.value.length === 1) modal.value?.close()
  cancel(item.path)
}
function reset() {
  forgetProgress()
  clearReminders()
}
onMounted(() => window.addEventListener('pagehide', reset))
onBeforeUnmount(() => {
  window.removeEventListener('pagehide', reset)
  reset()
})
</script>

<template>
  <div v-if="primary" class="training-reminders">
    <div role="status" aria-live="polite" aria-atomic="true">
      <RouterLink
        :to="link(primary)"
        class="training-alert"
        :data-state="primary.state"
        :aria-label="label(primary) + '，返回训练记录'"
        :title="primary.serverName + ' · ' + label(primary) + retry(primary)"
        @click="open(primary)"
      >
        <span>{{ primary.name }}</span>
        {{ stages[primary.state] }}
      </RouterLink>
    </div>
    <button
      class="icon"
      :aria-label="'查看训练提醒，共 ' + reminders.length + ' 项'"
      title="查看或取消训练提醒"
      @click="modal?.showModal()"
    >
      <Bell />
      <sup v-if="reminders.length > 1">{{ reminders.length }}</sup>
    </button>
    <dialog ref="modal" aria-label="本窗口训练提醒">
      <div class="modal-head">
        <Bell />
        <h2>本窗口训练提醒</h2>
        <button class="icon" aria-label="关闭提醒列表" @click="modal?.close()"><X /></button>
      </div>
      <div class="modal-content stack">
        <small>
          每 30 秒通过 SSH 只读核对，断线后间隔 1 至 2 分钟重试。刷新或关闭窗口后清空提醒。
        </small>
        <div v-for="item in reminders" :key="item.path" class="training-notice">
          <RouterLink :to="link(item)" @click="open(item)">
            <strong>{{ label(item) }}</strong>
            <small>{{ item.serverName }} · {{ item.id.slice(0, 8) }}{{ retry(item) }}</small>
          </RouterLink>
          <button class="btn" @click="dismiss(item)">
            {{ ended(item.state) ? '清除提醒' : '取消提醒' }}
          </button>
        </div>
      </div>
    </dialog>
  </div>
</template>
