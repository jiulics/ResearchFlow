<script setup lang="ts">
import { ref, watch } from 'vue'
import { type PDFDocumentProxy } from 'pdfjs-dist'
import { ocr, type Entry, type Mark } from './pdf'
import { send } from '../shared'
import { request, json, errorText } from '../../api/http'
import type { Paper } from '../../types/library'
import CopyAnnotation from './CopyAnnotation.vue'
import TranslationPanel from './TranslationPanel.vue'
const props = defineProps<{
  paper: Paper
  version: number
  doc: PDFDocumentProxy
  base: string
  page: number
  marks: Mark[]
  selection: string
  title: string
  entries: Entry[]
}>()
const emit = defineEmits<{ jump: [page: number]; refresh: []; add: [note: string] }>()
const tab = ref('批注'),
  note = ref(''),
  query = ref(''),
  status = ref(''),
  body = ref('')
const matches = ref<{ page: number; snippet: string }[]>([])
const busy = ref(false)
async function perform(fn: () => Promise<void>) {
  busy.value = true
  status.value = ''
  try {
    await fn()
  } catch (e) {
    status.value = errorText(e)
  } finally {
    busy.value = false
  }
}
function search() {
  return perform(async () => {
    matches.value = await json(props.base + '/search?q=' + encodeURIComponent(query.value))
    status.value = '找到 ' + matches.value.length + ' 页'
  })
}
function pagePath() {
  return props.base + '/pages/' + props.page
}
watch(
  () => [tab.value, props.page],
  () => {
    status.value = ''
    if (tab.value === '文字')
      perform(async () => {
        const path = pagePath()
        body.value = ''
        const text = await json<{ body: string }>(path)
        if (pagePath() === path) body.value = text.body
      })
  },
)
function scan() {
  return perform(async () => {
    const path = pagePath()
    const text = await ocr(props.doc, props.page, (msg) => {
      status.value = msg
    })
    if (!text) throw new Error('没有识别到文字')
    await send(path, { body: text }, 'PUT')
    if (path === pagePath()) body.value = text
    status.value = '本页 OCR 文字已保存'
  })
}
function edit(mark: Mark) {
  return perform(async () => {
    const text = prompt('编辑批注', mark.text)
    if (text === null) return
    await send('/annotations/' + mark.id, { text }, 'PATCH')
    emit('refresh')
  })
}
function remove(id: number) {
  return perform(async () => {
    if (!confirm('删除这条批注？')) return
    await request('/annotations/' + id, { method: 'DELETE' })
    emit('refresh')
  })
}
function addNote() {
  emit('add', note.value)
  note.value = ''
}
defineExpose({
  show: (section: string) => {
    tab.value = section
  },
})
</script>
<template>
  <aside class="reader-side rf-stack">
    <div class="rf-actions">
      <button
        v-for="name in ['批注', '翻译', '目录', '搜索', '文字']"
        :key="name"
        class="btn"
        :class="{ primary: tab === name }"
        @click="tab = name"
      >
        {{ name }}
      </button>
    </div>
    <TranslationPanel
      v-show="tab === '翻译'"
      v-bind="{ projectIds: paper.project_ids, base, page, pages: doc.numPages, selection, title }"
    />
    <template v-if="tab === '批注'">
      <small>第 {{ page }} 页 · {{ marks.length }} 条批注</small>
      <CopyAnnotation v-bind="{ paper, version, page }" @refresh="emit('refresh')" />
      <blockquote v-if="selection">{{ selection }}</blockquote>
      <textarea v-model="note" rows="4" placeholder="记录阅读想法，或在原文中选取一段文字…" />
      <button class="btn primary" :disabled="!note.trim()" @click="addNote">添加批注</button>
      <div v-for="mark in marks" :key="mark.id" class="rf-card">
        <button class="text-button" @click="emit('jump', mark.page)">第 {{ mark.page }} 页</button>
        <blockquote v-if="mark.quote">{{ mark.quote }}</blockquote>
        <p>{{ mark.text }}</p>
        <div class="rf-actions">
          <button class="text-button" @click="edit(mark)">编辑</button>
          <button class="text-button" @click="remove(mark.id)">删除</button>
        </div>
      </div>
    </template>
    <template v-if="tab === '搜索'">
      <form class="rf-actions" @submit.prevent="search">
        <input v-model="query" placeholder="搜索全文" required />
        <button class="btn" :disabled="busy">查找</button>
      </form>
      <button
        v-for="match in matches"
        :key="match.page"
        class="rf-card"
        @click="emit('jump', match.page)"
      >
        P.{{ match.page }} · {{ match.snippet }}
      </button>
    </template>
    <template v-if="tab === '目录'">
      <button
        v-for="(item, i) in entries"
        :key="i"
        class="rf-card"
        @click="emit('jump', item.page)"
      >
        P.{{ item.page }} · {{ item.title }}
      </button>
      <div v-if="!entries.length" class="rf-actions">
        <button v-for="n in doc.numPages" :key="n" class="btn" @click="emit('jump', n)">
          {{ n }}
        </button>
      </div>
    </template>
    <template v-if="tab === '文字'">
      <button class="btn" :disabled="busy" @click="scan">本地 OCR · 中英文</button>
      <p class="rf-text-body">{{ body || '扫描页可通过 OCR 提取文字。' }}</p>
    </template>
    <small role="status">{{ status }}</small>
  </aside>
</template>
