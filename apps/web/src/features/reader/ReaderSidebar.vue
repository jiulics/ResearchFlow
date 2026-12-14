<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { citation } from './passageNote'
import { type PDFDocumentProxy } from 'pdfjs-dist'
import { ocr, type Entry, type Mark } from './pdf'
import { send } from '../shared'
import { request, json, errorText } from '../../api/http'
import type { Paper } from '../../types/library'
import ReadingQuestions from './questions/ReadingQuestions.vue'
import PaperSearch from './PaperSearch.vue'
import AnnotationIndex from './AnnotationIndex.vue'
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
const emit = defineEmits<{ jump: [page: number, mark?: Mark]; refresh: []; add: [note: string] }>()
const tab = ref('批注'),
  note = ref(''),
  status = ref(''),
  body = ref('')
const route = useRoute()
watch(
  () => route.query.find,
  (value) => {
    if (typeof value === 'string' && value.trim()) tab.value = '搜索'
  },
  { immediate: true },
)
const reference = computed(() => citation(route.query, props.version, props.page))
watch(
  reference,
  (value) => {
    if (value) tab.value = '翻译'
  },
  { immediate: true },
)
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
    <div class="rf-actions reader-sections">
      <button
        v-for="name in ['批注', '翻译', '问答', '目录', '搜索', '文字']"
        :key="name"
        class="btn"
        :class="{ primary: tab === name }"
        @click="tab = name"
      >
        {{ name }}
      </button>
    </div>
    <ReadingQuestions
      v-show="tab === '问答'"
      :visible="tab === '问答'"
      v-bind="{ base, version, page, selection, paper: paper.id }"
      @locate="emit('jump', $event.page, $event)"
    />
    <TranslationPanel
      v-show="tab === '翻译'"
      :visible="tab === '翻译'"
      @clear="emit('jump', page)"
      @locate="emit('jump', $event.page, $event)"
      v-bind="{
        paperId: paper.id,
        projectIds: paper.project_ids,
        base,
        page,
        pages: doc.numPages,
        selection,
        title,
        reference,
      }"
    />
    <AnnotationIndex
      v-if="tab === '批注'"
      :marks="marks"
      :page="page"
      @locate="emit('jump', $event.page, $event)"
      @refresh="emit('refresh')"
      @edit="edit"
      @remove="remove"
    >
      <CopyAnnotation v-bind="{ paper, version, page }" @refresh="emit('refresh')" />
      <blockquote v-if="selection">{{ selection }}</blockquote>
      <textarea v-model="note" rows="4" placeholder="记录阅读想法，或在原文中选取一段文字…" />
      <button class="btn primary" :disabled="!note.trim()" @click="addNote">添加批注</button>
    </AnnotationIndex>
    <PaperSearch
      v-show="tab === '搜索'"
      :base="base"
      :current-page="page"
      @jump="(n, mark) => emit('jump', n, mark)"
    />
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
