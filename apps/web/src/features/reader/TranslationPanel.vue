<script setup lang="ts">
import { ref, computed, watch, onBeforeUnmount } from 'vue'
import { Languages, Download } from '@lucide/vue'
import { json, errorText } from '../../api/http'
import { download, send, defaultModel } from '../shared'
type Row = {
  page: number
  translated: string
  original: string
  language: string
  fingerprint: string
}
type Job = {
  id: string
  current: number
  total: number
  state: string
  message: string
  result?: { empty: number[] }
}
const props = defineProps<{
  base: string
  page: number
  pages: number
  selection: string
  title: string
}>()
const cfg = ref(defaultModel()),
  language = ref('中文'),
  rows = ref<Row[]>([])
const draft = ref(''),
  result = ref(''),
  message = ref(''),
  format = ref('paired')
const active = ref(false),
  job = ref<Job>(),
  busy = ref(false)
const current = computed(() => rows.value.find((row) => row.page === props.page))
const key = computed(() => props.base + '/translations?language=' + language.value)
let timer: number | undefined
async function load() {
  const url = key.value
  const data = await json<Row[]>(url)
  if (key.value === url) rows.value = data
}
async function safe(fn: () => Promise<void>) {
  message.value = ''
  try {
    await fn()
  } catch (e) {
    message.value = errorText(e)
    active.value = false
  }
}
watch(
  key,
  () =>
    safe(async () => {
      cfg.value = await json('/model')
      await load()
      const pending = sessionStorage.getItem(key.value)
      if (pending) await poll(pending)
    }),
  { immediate: true },
)
watch(current, (row) => {
  draft.value = row?.translated || ''
})
watch(
  () => [props.selection, props.page, language.value],
  () => {
    result.value = ''
  },
)
onBeforeUnmount(() => clearTimeout(timer))
async function poll(id: string) {
  const last = job.value?.current
  job.value = await json<Job>('/work/' + id)
  const j = job.value
  active.value = !['done', 'failed', 'cancelled'].includes(j.state)
  if (last !== j.current || !active.value) await load()
  if (active.value) timer = window.setTimeout(() => safe(() => poll(id)), 850)
  else {
    sessionStorage.removeItem(key.value)
    message.value =
      j.state === 'failed'
        ? j.message
        : j.state === 'cancelled'
          ? '任务已取消'
          : j.result?.empty.length
            ? '扫描页需先识别文字，第 ' + j.result.empty.join('、') + ' 页'
            : '翻译完成'
  }
}
function begin(mode: string) {
  return safe(async () => {
    if (mode === 'page' && current.value && !confirm('重新翻译会替换本页译文，继续吗？')) return
    busy.value = true
    try {
      const data = await send<{ id: string; translated: string }>(props.base + '/translate', {
        language: language.value,
        page: props.page,
        selection: mode === 'selection' ? props.selection : '',
        all_pages: mode === 'all',
        refresh: mode === 'page',
      })
      if (data.id) {
        sessionStorage.setItem(key.value, data.id)
        await poll(data.id)
      } else result.value = data.translated
    } finally {
      busy.value = false
    }
  })
}
function control(action: string) {
  return safe(async () => {
    await send('/work/' + job.value!.id + '/' + action, {})
  })
}
function save() {
  return safe(async () => {
    await send(
      props.base + '/translations/' + props.page,
      { ...current.value, translated: draft.value },
      'PUT',
    )
    await load()
    message.value = '已保存校订'
  })
}
function exportFile() {
  return safe(() =>
    download(
      props.base + '/export?language=' + language.value + '&format=' + format.value,
      props.title + '-' + language.value + '.' + (format.value === 'paired' ? 'pdf' : format.value),
    ),
  )
}
</script>
<template>
  <div class="rf-stack">
    <h2>
      <Languages />
      对照翻译
      <small>{{ rows.length }} / {{ pages }} 页</small>
    </h2>
    <RouterLink v-if="!cfg.configured" to="/settings">配置翻译模型和术语表 →</RouterLink>
    <small v-else>{{ cfg.model }} · {{ cfg.url }}</small>
    <div class="rf-actions">
      <select v-model="language" :disabled="busy || active" aria-label="目标语言">
        <option v-for="item in ['中文', '英文', '日文', '德文', '法文']" :key="item">
          {{ item }}
        </option>
      </select>
      <button
        class="btn"
        :disabled="!selection || busy || active || !cfg.configured"
        @click="begin('selection')"
      >
        选段
      </button>
      <button
        class="btn primary"
        :disabled="busy || active || !cfg.configured"
        @click="begin('page')"
      >
        {{ current ? '重译本页' : '翻译本页' }}
      </button>
      <button class="btn" :disabled="busy || active || !cfg.configured" @click="begin('all')">
        {{ rows.length ? '续译全文' : '翻译全文' }}
      </button>
    </div>
    <div v-if="active && job" class="rf-actions">
      <progress :value="job.current" :max="job.total" />
      {{ job.current }} / {{ job.total }}
      <button class="btn" @click="control(job.state === 'paused' ? 'resume' : 'pause')">
        {{ job.state === 'paused' ? '继续' : '暂停' }}
      </button>
      <button class="btn" @click="control('cancel')">取消</button>
    </div>
    <p role="status">{{ busy ? '正在翻译…' : message }}</p>
    <blockquote v-if="result">{{ result }}</blockquote>
    <template v-if="current">
      <small>第 {{ page }} 页 · {{ language }}译文</small>
      <textarea v-model="draft" rows="16" aria-label="校订译文" />
      <button class="btn" :disabled="!draft.trim() || draft === current.translated" @click="save">
        保存校订
      </button>
    </template>
    <div v-if="rows.length" class="rf-actions">
      <select v-model="format" aria-label="导出文件类型">
        <option value="paired">原文与译文 PDF</option>
        <option value="pdf">译文 PDF</option>
        <option value="md">双语 Markdown</option>
        <option value="txt">双语文本</option>
      </select>
      <button class="btn" @click="exportFile">
        <Download />
        导出已译页
      </button>
    </div>
  </div>
</template>
