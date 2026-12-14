<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { translationTarget } from './search/translationTarget'
import { citation } from './passageNote'
import { type PDFDocumentProxy } from 'pdfjs-dist'
import type { Entry, Mark } from './pdf'
import { send } from '../shared'
import { request, errorText } from '../../api/http'
import type { Paper } from '../../types/library'
import ReadingQuestions from './questions/ReadingQuestions.vue'
import PaperSearch from './PaperSearch.vue'
import AnnotationIndex from './AnnotationIndex.vue'
import NoteEditor from './notes/NoteEditor.vue'
import { useNoteDrafts, type SavedNote } from './notes/useNoteDrafts'
import CopyAnnotation from './CopyAnnotation.vue'
import TranslationPanel from './TranslationPanel.vue'
import ScanBatch from './scan/ScanBatch.vue'
import TextPanel from './text/TextPanel.vue'
const props = defineProps<{
  paper: Paper
  version: number
  doc: PDFDocumentProxy
  base: string
  page: number
  marks: Mark[]
  selection: string
  rects: number[][]
  color: string
  title: string
  entries: Entry[]
}>()
const emit = defineEmits<{
  jump: [page: number, mark?: Mark]
  refresh: []
  saved: [note: SavedNote]
}>()
const tab = ref('批注'),
  status = ref('')
const editor = useNoteDrafts(props, (note) => emit('saved', note))
const route = useRoute()
watch(
  () => route.query.find,
  (value) => {
    if (typeof value === 'string' && value.trim()) tab.value = '搜索'
  },
  { immediate: true },
)
const reference = computed(() => citation(route.query, props.version, props.page))
const target = computed(() => translationTarget(route.query, props.version, props.page))
watch(
  [reference, target],
  ([note, result]) => {
    if (note || result) tab.value = '翻译'
  },
  { immediate: true },
)
async function perform(fn: () => Promise<void>) {
  status.value = ''
  try {
    await fn()
  } catch (e) {
    status.value = errorText(e)
  }
}
watch([tab, () => props.page], () => {
  status.value = ''
})

// A background recognition can finish while a different panel is already showing this page.
const refreshText = ref(false)
async function sourceChanged(number: number) {
  if (number !== props.page || !['翻译', '问答'].includes(tab.value)) return
  refreshText.value = true
  await nextTick()
  refreshText.value = false
}
function openReviewedPage(number: number, scan: boolean) {
  if (scan) tab.value = '文字'
  emit('jump', number)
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
      :visible="tab === '问答' && !refreshText"
      v-bind="{ base, version, page, selection, paper: paper.id }"
      @locate="emit('jump', $event.page, $event)"
    />
    <TranslationPanel
      v-show="tab === '翻译'"
      :visible="tab === '翻译' && !refreshText"
      @clear="emit('jump', page)"
      @jump="openReviewedPage"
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
        target,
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
      <NoteEditor :editor="editor" @jump="emit('jump', $event)" />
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
    <TextPanel
      v-show="tab === '文字'"
      :visible="tab === '文字'"
      v-bind="{ base, page, doc }"
      @jump="emit('jump', $event)"
      @changed="sourceChanged"
    >
      <template #batch="binding">
        <ScanBatch v-bind="binding" :base="base" :doc="doc" @jump="emit('jump', $event)" />
      </template>
    </TextPanel>
    <small v-if="status" role="status">{{ status }}</small>
  </aside>
</template>
