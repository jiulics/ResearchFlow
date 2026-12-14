<script setup lang="ts">
import { nextTick, computed, ref, shallowRef, onMounted, onBeforeUnmount } from 'vue'
import { useRoute } from 'vue-router'
import { Highlighter, Underline, Scan } from '@lucide/vue'
import ReaderNavigation from './ReaderNavigation.vue'
import type { PDFDocumentProxy } from 'pdfjs-dist'
import type { Paper } from '../../types/library'
import { json, errorText } from '../../api/http'
import { send } from '../shared'
import { useReaderLink } from '../annotations/useReaderLink'
import { useReadingPosition } from '../projects/reading'
import PaperViewport from './PaperViewport.vue'
import ReadingNotes from './ReadingNotes.vue'
import type { SavedNote } from './notes/useNoteDrafts'
import ReaderSidebar from './ReaderSidebar.vue'
import { openPdf, outline, type Entry, type Picked, type Mark } from './pdf'
import '../workspace.css'
import { colors } from './annotations'
import './reader.css'
const route = useRoute()
const id = Number(route.params.id)
const paper = ref<Paper>()
const doc = shallowRef<PDFDocumentProxy>()
const marks = ref<Mark[]>([]),
  entries = ref<Entry[]>([])
const panel = ref<InstanceType<typeof ReaderSidebar>>()
const scroller = ref<InstanceType<typeof PaperViewport>>()
const notes = ref<InstanceType<typeof ReadingNotes>>()
const layout = ref('单页'),
  color = ref('#ffe58f')
const version = ref(0),
  page = ref(1),
  zoom = ref(1),
  scale = ref(1),
  fit = ref(window.matchMedia('(max-width: 860px)').matches),
  crop = ref(false)
const picked = ref<Picked>({ quote: '', rects: [] }),
  status = ref('')
const reading = useReadingPosition(id, (message) => {
  status.value = message
})
const reveal = useReaderLink(id, version, marks, jump, status)
const prefix = '/papers/' + id
const base = computed(() => '/reading/' + id + '/' + version.value)

let listing = 0
async function refresh() {
  const request = ++listing
  try {
    const rows = await json<Mark[]>(prefix + '/annotations?version_id=' + version.value)
    if (request === listing) marks.value = rows
  } catch (e) {
    if (request === listing) status.value = errorText(e)
  }
}
async function open() {
  try {
    status.value = '正在打开 PDF…'
    paper.value = await json<Paper>(prefix)
    const target = Number(route.query.version) || paper.value.version_id
    if (!target) throw new Error('请在文献中心添加 PDF')
    version.value = target
    const start = await reading.resume(paper.value, target, Number(route.query.page))
    doc.value = await openPdf(id, target)
    page.value = Math.min(doc.value.numPages, Math.max(1, start))
    status.value = ''
    void reading.record(target, page.value)
    await refresh()
    // resume() already applied the page. Replaying it would clear a faster paragraph highlight.
    if (route.query.annotation || route.query.origin) await reveal()
    entries.value = await outline(doc.value)
  } catch (e) {
    status.value = errorText(e)
  }
}
function jump(n: number, mark?: Mark) {
  focus(n)
  nextTick(() => scroller.value?.reveal(mark))
}
function focus(n: number) {
  if (n === page.value) return
  if (!doc.value || !Number.isInteger(n) || n < 1 || n > doc.value.numPages) return
  page.value = n
  crop.value = false
  picked.value = { quote: '', rects: [] }

  void reading.record(version.value, n)
}
function afterSave({ page: savedPage, selection }: SavedNote) {
  if (page.value === savedPage && picked.value.rects === selection.rects) {
    picked.value = { quote: '', rects: [] }
    const range = window.getSelection()
    if (range?.anchorNode?.parentElement?.closest('.rf-text')) range.removeAllRanges()
  }
  void refresh()
}
async function annotate(kind: string) {
  const selection = picked.value
  const savedPage = page.value
  try {
    await send(prefix + '/annotations', {
      kind,
      color: color.value,
      ...selection,
      page: savedPage,
      version_id: version.value,
    })
    if (!panel.value) return
    if (picked.value === selection) panel.value.show('批注')
    afterSave({ page: savedPage, selection })
  } catch (e) {
    status.value = errorText(e)
  }
}
onMounted(open)
onBeforeUnmount(() => {
  doc.value?.loadingTask.destroy()
})
</script>
<template>
  <section class="reader-view">
    <header class="reader-head rf-actions">
      <RouterLink to="/library">文献中心</RouterLink>
      <strong :title="paper?.title">{{ paper?.title }}</strong>
      <small v-if="paper">PDF #{{ version }}</small>
    </header>
    <p v-if="status" class="notice" role="status">{{ status }}</p>
    <template v-if="doc && paper">
      <div class="reader-tools rf-actions">
        <ReaderNavigation
          v-model:mode="layout"
          v-model:zoom="zoom"
          v-model:fit="fit"
          :page="page"
          :pages="doc.numPages"
          :scale="scale"
          @jump="jump"
        />
        <select class="btn" aria-label="高亮颜色" v-model="color">
          <option v-for="(name, value) in colors" :key="value" :value="value">{{ name }}</option>
        </select>
        <button class="btn" :disabled="!picked.quote" @click="annotate('highlight')">
          <Highlighter />
          高亮
        </button>
        <button class="btn" :disabled="!picked.quote" @click="annotate('underline')">
          <Underline />
          下划线
        </button>
        <button class="btn" :class="{ primary: crop }" @click="crop = !crop">
          <Scan />
          {{ crop ? '拖选区域' : '截图' }}
        </button>
        <ReadingNotes ref="notes" v-bind="{ paper, version, page, selection: picked.quote }" />
        <button class="btn" @click="panel?.show('翻译')">对照翻译</button>
      </div>
      <div class="reader-desk">
        <PaperViewport
          ref="scroller"
          :mode="layout"
          v-bind="{ doc, page, zoom, fit, crop, marks }"
          @scale="scale = $event"
          @focus="focus"
          @picked="picked = $event"
          @error="status = $event"
          @cropped="crop = false"
          @clip="(blob, n) => notes?.capture(blob, n)"
        />
        <ReaderSidebar
          ref="panel"
          v-bind="{
            paper,
            version,
            doc,
            base,
            page,
            entries,
            marks,
            selection: picked.quote,
            rects: picked.rects,
            color,
            title: paper.title,
          }"
          @jump="jump"
          @saved="afterSave"
          @refresh="refresh"
        />
      </div>
    </template>
  </section>
</template>
