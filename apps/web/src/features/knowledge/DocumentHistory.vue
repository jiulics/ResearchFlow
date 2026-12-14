<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Download, History, RotateCcw, X } from '@lucide/vue'
import { json, errorText } from '../../api/http'
import { send } from '../shared'
import { exportVersion, localTime, versionPath, type Revision, type Snapshot } from './history'
import type { Draft } from './types'
import MarkdownView from './MarkdownView.vue'
import VersionSources from './VersionSources.vue'
import Sources from './Sources.vue'

const props = defineProps<{ id: number; version: number; dirty: boolean }>()
const documentId = props.id
const emit = defineEmits<{ close: []; restored: [value: Draft]; stale: [] }>()
const dialog = ref<HTMLDialogElement>()
const history = ref<Revision[]>([])
const snapshot = ref<Snapshot>()
const selected = ref(0)
const format = ref('docx')
const message = ref('')
const busy = ref(false)
const latest = computed(() => history.value[0]?.version)
const stale = computed(() => documentId !== props.id || latest.value !== props.version)

async function open(version: number) {
  selected.value = version
  snapshot.value = undefined
  message.value = ''
  try {
    const item = await json<Snapshot>(versionPath(documentId, version))
    if (selected.value === version) snapshot.value = item
  } catch (error) {
    if (selected.value === version) message.value = errorText(error)
  }
}

async function load() {
  try {
    history.value = await json('/documents/' + documentId + '/versions')
    if (stale.value) emit('stale')
    await open(latest.value)
  } catch (error) {
    message.value = errorText(error)
  }
}
onMounted(() => {
  dialog.value?.showModal()
  load()
})

async function exportSelected() {
  const item = snapshot.value
  if (!item || busy.value || item.version !== selected.value || documentId !== props.id) return
  busy.value = true
  message.value = ''
  try {
    await exportVersion(documentId, item.version, item.title + '-v' + item.version, format.value)
  } catch (error) {
    message.value = errorText(error)
  } finally {
    busy.value = false
  }
}

async function restore() {
  const version = snapshot.value?.version
  if (
    !version ||
    version !== selected.value ||
    busy.value ||
    props.dirty ||
    stale.value ||
    version === latest.value
  )
    return
  if (!confirm('将 v' + version + ' 恢复为新版本？当前版本和历史记录都会保留。')) return
  busy.value = true
  try {
    const item = await send<Draft>(versionPath(documentId, version) + '/restore', {
      expected_version: props.version,
    })
    emit('restored', item)
    dialog.value?.close()
  } catch (error) {
    await load()
    message.value = errorText(error)
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <dialog
    class="revision-dialog"
    ref="dialog"
    aria-labelledby="history-label"
    @close="emit('close')"
    @cancel="busy && $event.preventDefault()"
  >
    <header class="rf-actions">
      <History />
      <h2 id="history-label">版本历史</h2>
      <small>共 {{ history.length }} 版</small>
      <button class="icon" aria-label="关闭版本历史" :disabled="busy" @click="dialog?.close()">
        <X />
      </button>
    </header>
    <div class="revision-content">
      <nav aria-label="选择历史版本">
        <button
          v-for="item in history"
          :key="item.version"
          class="rf-card"
          :class="{ selected: item.version === selected }"
          :disabled="busy"
          :aria-pressed="item.version === selected"
          @click="open(item.version)"
        >
          <strong>v{{ item.version }}</strong>
          <small v-if="item.version === latest">当前</small>
          <small v-if="item.source_version">· 来自 v{{ item.source_version }}</small>
          <span>{{ item.title }}</span>
          <time>{{ localTime(item.created_at) }}</time>
        </button>
      </nav>
      <div v-if="snapshot" :key="snapshot.version" class="rf-stack revision-preview">
        <h2>{{ snapshot.title }}</h2>
        <small>只读预览 · v{{ snapshot.version }} · {{ localTime(snapshot.created_at) }}</small>
        <MarkdownView :body="snapshot.document.body" />
        <Sources :items="snapshot.document.evidence" />
        <VersionSources :sources="snapshot.sources" :checksum="snapshot.sha256" />
      </div>
      <p v-else-if="!message" role="status">正在打开版本…</p>
    </div>
    <footer>
      <p v-if="message" role="alert">{{ message }}</p>
      <p v-else-if="stale && latest">文档已有更新，请返回编辑器打开最新版本。</p>
      <p v-else-if="dirty">编辑器中有未保存的修改。保存后即可恢复其他版本。</p>
      <div class="rf-actions">
        <select v-model="format" aria-label="历史版本导出格式" :disabled="busy">
          <option value="docx">Word</option>
          <option value="pdf">PDF</option>
          <option value="md">Markdown</option>
          <option value="json">JSON 快照</option>
        </select>
        <button class="btn" :disabled="busy || !snapshot" @click="exportSelected">
          <Download />
          导出此版本
        </button>
        <button
          class="btn primary"
          :disabled="busy || !snapshot || selected === latest || dirty || stale"
          @click="restore"
        >
          <RotateCcw />
          恢复为新版本
        </button>
      </div>
    </footer>
  </dialog>
</template>

<style scoped src="./history.css"></style>
