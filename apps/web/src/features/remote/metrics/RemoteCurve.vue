<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Activity, Import, Pause, Play, RefreshCw, X } from '@lucide/vue'
import LiveCurve from '../../experiments/live/LiveCurve.vue'
import '../../experiments/live/live.css'
import { manualOnly } from '../follow'
import { jobPath } from '../reminders/session'
import { stages, type Job, type JobResult } from '../types'
import ArchiveDialog from './ArchiveDialog.vue'
import { useCurve } from './useCurve'

const props = defineProps<{ serverId: number; job: Job }>()
const emit = defineEmits<{ close: []; updated: [job: Job]; archived: [result: JobResult] }>()
const base = jobPath(props.serverId, props.job.id)
const singleRead = computed(() => manualOnly(props.job.state))
const { path, busy, tracking, view, warning, failure, hasValues, start, pause, refresh } = useCurve(
  base,
  (job) => emit('updated', job),
  () => singleRead.value,
)
const modal = ref<HTMLDialogElement>()
const locked = ref(false)
const archived = computed(() =>
  props.job.results?.find(
    (row) => row.sha256 === view.value?.receipt.sha256 && row.relative_path === path.value,
  ),
)
const status = computed(() => {
  if (busy.value) return '读取中'
  if (tracking.value) return failure.value ? '等待重连' : '跟踪中'
  return view.value ? '已暂停' : '等待读取'
})
function lock() {
  pause()
  locked.value = true
}
onMounted(() => modal.value?.showModal())
</script>

<template>
  <dialog ref="modal" class="live-monitor" aria-label="远程训练曲线" @close="emit('close')">
    <div class="modal-head">
      <Activity />
      <h2>远程训练曲线</h2>
      <span id="live-status" :class="{ watching: tracking && !failure }">{{ status }}</span>
      <button class="icon" aria-label="关闭训练曲线" @click="modal?.close()"><X /></button>
    </div>
    <div class="live-body">
      <div class="live-file-info">
        <strong>{{ job.name }} · {{ job.id.slice(0, 8) }}</strong>
        <small>上次核对 · {{ stages[job.state] }}</small>
      </div>
      <form class="source" @submit.prevent="start">
        <input
          aria-label="指标 CSV 相对路径"
          placeholder="runs/detect/train/results.csv"
          required
          maxlength="512"
          :disabled="busy"
          v-model.trim="path"
        />
        <template v-if="tracking">
          <button type="button" class="btn" @click="pause">
            <Pause />
            暂停
          </button>
          <button
            type="button"
            class="icon"
            aria-label="立即刷新指标"
            :disabled="busy"
            @click="refresh"
          >
            <RefreshCw />
          </button>
        </template>
        <button v-else type="submit" class="btn" :class="{ primary: !view }" :disabled="busy">
          <Play />
          {{ singleRead ? '单次读取' : view ? '继续跟踪' : '读取并跟踪' }}
        </button>
      </form>
      <p
        v-if="failure || warning"
        role="alert"
        class="notice"
        :class="failure ? 'error' : 'warning'"
      >
        {{ failure || warning }}
        <span v-if="tracking">将自动重试。</span>
        <span v-if="view">下方保留上次核对的版本。</span>
      </p>
      <template v-if="view">
        <div class="live-file-info">
          <small role="status">
            {{ view.update }} · {{ new Date(view.receipt.observed_at).toLocaleTimeString() }}
          </small>
          <small v-if="view.data.size < view.size">
            已读取 {{ view.data.size }} / {{ view.size }} 字节
          </small>
          <small v-else-if="tracking">每 10 秒核对一次</small>
        </div>
        <div class="live-figure" v-if="view.csv.rows.length"><LiveCurve :csv="view.csv" /></div>
        <p v-else class="empty">等待第一条完整指标记录</p>
        <div class="live-footer">
          <div>
            <p>
              完整记录 {{ view.receipt.length }} 字节 · SHA-256
              {{ view.receipt.sha256.slice(0, 12) }}
            </p>
            <small id="live-pending" v-if="view.csv.pending.length">
              待续读 {{ view.csv.pending.length }} 字节，归档时跳过
            </small>
            <RouterLink
              v-if="archived"
              :to="'/experiments?run=' + archived.run_id"
              class="text-button"
            >
              打开实验 #{{ archived.run_id }}
            </RouterLink>
          </div>
          <button class="btn primary" :disabled="!hasValues || busy" @click="lock">
            <Import />
            锁定并导入
          </button>
        </div>
      </template>
      <div v-else class="live-empty">
        <Activity />
        <h3>选择任务目录中的 CSV</h3>
        <p>
          填写相对路径，例如 runs/detect/train/results.csv。文件需包含 epoch 和数值指标，使用 UTF-8
          编码，最大 10 MiB。
        </p>
        <small v-if="singleRead">仅读取一次，不会自动刷新。可手动继续读取或锁定完整记录。</small>
        <small v-else>
          开始后每 10 秒通过 SSH 核对一次，关闭窗口即停止。可随时把完整记录导入实验。
        </small>
      </div>
    </div>
    <ArchiveDialog
      v-if="locked && view"
      :base="base"
      :view="view"
      :path="path"
      @archived="emit('archived', $event)"
      @close="locked = false"
    />
  </dialog>
</template>

<style scoped>
.source {
  display: flex;
  gap: 8px;
  align-items: center;
}
.source input {
  flex: 1;
}
.live-footer p {
  overflow-wrap: anywhere;
}
</style>
