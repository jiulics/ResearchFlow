<script setup lang="ts">
import { ref, shallowRef, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { History, Save, X } from '@lucide/vue'
import { errorText, json } from '../../api/http'
import type { Run } from '../../types/experiment'
import { send } from '../shared'
import type { Plot, Version } from './models'
import PlotVersion from './PlotVersion.vue'

const props = defineProps<{ plot: Plot; runs: Run[]; ready: boolean }>()
const emit = defineEmits<{ restore: [config: Plot] }>()
const route = useRoute()
const router = useRouter()
const modal = ref<HTMLDialogElement>()
const title = ref('')
const history = shallowRef<Version[]>([])
const selected = shallowRef<Version>()
const busy = ref(false)
const error = ref('')
const status = ref('')

function choose(version: Version) {
  selected.value = version
  title.value = version.name
  status.value = ''
}

async function open(id?: number) {
  error.value = ''
  status.value = ''
  selected.value = undefined
  title.value ||= props.plot.title || props.plot.metric
  modal.value?.showModal()
  busy.value = true
  try {
    history.value = await json<Version[]>('/plots/saved')
    selected.value = history.value[0]
    if (id) {
      const found = history.value.find((item) => item.id === id)
      if (found) choose(found)
      else error.value = '未找到该图表版本'
    }
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}
async function save() {
  busy.value = true
  error.value = ''
  status.value = ''
  try {
    const version = await send<Version>('/plots/saved', { name: title.value, config: props.plot })
    history.value = [version, ...history.value]
    choose(version)
    status.value = `已保存「${version.name}」第 ${version.version} 版`
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}
function restore() {
  if (!selected.value) return
  emit('restore', selected.value.config)
  modal.value?.close()
}
function clearLink() {
  if (route.path === '/plots' && route.query.saved)
    void router.replace({ query: { ...route.query, saved: undefined } })
}

function linked() {
  const id = Number(route.query.saved)
  if (id) open(id)
}
onMounted(linked)
watch(() => route.query.saved, linked)
</script>

<template>
  <button id="plot-history" class="btn" @click="open()">
    <History />
    保存与版本
  </button>
  <dialog
    class="plot-history"
    ref="modal"
    aria-label="保存与版本"
    @close="clearLink"
    @cancel="busy && $event.preventDefault()"
  >
    <div class="modal-head">
      <History />
      <h2>保存与版本</h2>
      <button class="icon" :disabled="busy" @click="modal?.close()" aria-label="关闭版本">
        <X />
      </button>
    </div>
    <div class="modal-content">
      <form class="tools-row" @submit.prevent="save">
        <input
          id="plot-name"
          aria-label="图表名称"
          v-model.trim="title"
          placeholder="图表名称"
          maxlength="120"
          required
        />
        <button
          type="submit"
          id="plot-save"
          class="btn primary"
          :disabled="!ready || busy || !title"
        >
          <Save />
          保存当前图表
        </button>
      </form>
      <p class="footnote">同名保存会新增版本。每版保留图像、来源记录和绘图设置。</p>
      <p class="notice error" role="alert" v-if="error">{{ error }}</p>
      <p role="status" v-if="status || busy">{{ busy ? '处理中…' : status }}</p>
      <div class="version-layout" v-if="history.length">
        <div class="version-list">
          <button
            v-for="item in history"
            :key="item.id"
            :data-version="item.id"
            :aria-pressed="item.id === selected?.id"
            @click="choose(item)"
            :disabled="busy"
          >
            <strong>{{ item.name }} · v{{ item.version }}</strong>
            <small>{{ new Date(item.created_at).toLocaleString('zh-CN') }}</small>
          </button>
        </div>
        <PlotVersion v-if="selected" :version="selected" :runs="runs" @restore="restore" />
      </div>
      <p v-else-if="!busy" class="empty">暂无已保存的图表</p>
    </div>
  </dialog>
</template>
