<script setup lang="ts">
import { ref, computed, onMounted, shallowRef } from 'vue'
import { Activity, FileUp, Pause, Play, RefreshCw, FileClock, X, Import } from '@lucide/vue'
import type { Run } from '../../../types/experiment'
import type { Snapshot } from './source'
import { useLiveLog } from './useLiveLog'
import SaveSnapshot from './SaveSnapshot.vue'
import LiveCurve from './LiveCurve.vue'
import DirectoryPicker from './DirectoryPicker.vue'
import './live.css'
const emit = defineEmits<{ close: []; imported: [run: Run] }>()
const dialog = ref<HTMLDialogElement>()
const snapshot = shallowRef<Snapshot>()
const {
  automatic,
  handle,
  paused,
  busy,
  log,
  manual,
  failure,
  choose,
  update,
  pause,
  pickManual,
  path,
  track,
  reset,
} = useLiveLog()
const status = computed(() => {
  if (failure.value) return '读取异常'
  if (!handle.value) return log.value ? '手动刷新' : '等待选择'
  return paused.value ? '已暂停' : '跟踪中'
})
const valid = computed(() =>
  log.value?.csv.rows.some((r) => Object.values(r.values).some((v) => v !== null)),
)
async function prepare() {
  const selected = handle.value
  const view = selected && !paused.value ? await update() : log.value
  if (!view || selected !== handle.value || view !== log.value) return
  if (!failure.value && valid.value) snapshot.value = view
}
function done(run: Run) {
  emit('imported', run)
  dialog.value?.close()
}
onMounted(() => dialog.value?.showModal())
</script>

<template>
  <dialog class="live-monitor" ref="dialog" aria-label="实时训练曲线" @close="emit('close')">
    <div class="modal-head">
      <Activity />
      <h2>实时训练曲线</h2>
      <span id="live-status" :class="{ watching: handle && !paused && !failure }">
        {{ status }}
      </span>
      <button class="icon" aria-label="关闭实时曲线" @click="dialog?.close()"><X /></button>
    </div>
    <div class="live-body">
      <DirectoryPicker :active="path" @select="track" @reset="reset">
        <template #single>
          <button v-if="automatic" class="btn" id="live-choose" @click="choose">
            <FileUp />
            {{ handle ? '更换日志' : '选择 CSV' }}
          </button>
        </template>
        <button class="text-button" id="live-manual" @click="manual?.click()">手动刷新文件</button>
        <input hidden type="file" accept=".csv" ref="manual" id="live-file" @change="pickManual" />
        <template v-if="handle">
          <button class="btn live-pause" id="live-pause" @click="pause">
            <Play v-if="paused" />
            <Pause v-else />
            {{ paused ? '恢复' : '暂停' }}
          </button>
          <button
            class="icon"
            :disabled="busy || paused"
            aria-label="立即刷新日志"
            @click="update()"
          >
            <RefreshCw />
          </button>
        </template>
      </DirectoryPicker>
      <p v-if="failure" role="alert" class="notice error">{{ failure }}</p>
      <template v-if="log">
        <div class="live-file-info">
          <strong>{{ path || log.name }}</strong>
          <small id="live-progress">{{ log.update }} · {{ log.changedAt }}</small>
        </div>
        <div class="live-figure" v-if="log.csv.rows.length">
          <LiveCurve :csv="log.csv" />
        </div>
        <p class="empty" v-else>等待第一条以换行符结束的记录</p>
        <div class="live-footer">
          <div>
            <p>
              已处理
              <strong id="live-offset">{{ log.offset }}</strong>
              / {{ log.data.size }} 字节
            </p>
            <small id="live-pending" v-if="log.csv.pending.length">
              末行尚未写完，暂存 {{ log.csv.pending.length }} 字节
            </small>
            <small v-else>
              {{ handle ? '每 2 秒检查一次文件变化' : '再次选择同一文件以获取更新' }}
            </small>
          </div>
          <button
            id="live-import"
            class="btn primary"
            :disabled="!valid || !!failure || busy"
            @click="prepare"
          >
            <Import />
            导入快照
          </button>
        </div>
      </template>
      <div v-else-if="!path" class="live-empty">
        <FileClock />
        <h3>从训练目录或一份 CSV 开始</h3>
        <p>
          选择训练目录查找各次实验的 results.csv、metrics.csv，或直接选择日志。表头需含 epoch
          和数值指标，每行以换行符结束。支持 UTF-8 文件，最大 10 MiB。
        </p>
        <small>
          {{
            automatic
              ? '授权后每 2 秒检查一次变化。'
              : '当前环境使用手动刷新，请在日志更新后重新选择文件。'
          }}关闭窗口即结束读取。点击「导入快照」可保存完整记录。
        </small>
      </div>
    </div>
    <SaveSnapshot
      v-if="snapshot"
      :snapshot="snapshot"
      :display-path="path"
      @close="snapshot = undefined"
      @imported="done"
    />
  </dialog>
</template>
