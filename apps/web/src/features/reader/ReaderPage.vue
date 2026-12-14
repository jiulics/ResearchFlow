<script setup lang="ts">
import { computed, ref, shallowRef, onMounted, onBeforeUnmount, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ChevronLeft, ChevronRight, Highlighter, Underline, Scan, Minus, Plus } from '@lucide/vue'
import type { PDFDocumentProxy } from 'pdfjs-dist'
import type { Paper } from '../../types/library'
import { json, errorText } from '../../api/http'
import { send } from '../shared'
import PdfSheet from './PdfSheet.vue'
import ReaderSidebar from './ReaderSidebar.vue'
import { openPdf, outline, type Entry, type Picked, type Mark } from './pdf'
import '../workspace.css'
import './reader.css'
const route = useRoute()
const id = Number(route.params.id)
const paper = ref<Paper>()
const doc = shallowRef<PDFDocumentProxy>()
const marks = ref<Mark[]>([]),
  entries = ref<Entry[]>([])
const panel = ref<InstanceType<typeof ReaderSidebar>>()
const scroller = ref<HTMLElement>()
const version = ref(0),
  page = ref(1),
  zoom = ref(1),
  crop = ref(false)
const picked = ref<Picked>({ quote: '', rects: [] }),
  status = ref('')
const prefix = '/papers/' + id
const base = computed(() => '/reading/' + id + '/' + version.value)
const visible = computed(() => marks.value.filter((m) => m.page === page.value))
async function refresh() {
  try {
    marks.value = await json(prefix + '/annotations?version_id=' + version.value)
  } catch (e) {
    status.value = errorText(e)
  }
}
async function open() {
  try {
    status.value = '正在打开 PDF…'
    paper.value = await json<Paper>(prefix)
    const target = Number(route.query.version) || paper.value.version_id
    if (!target) throw new Error('请在文献中心添加 PDF')
    version.value = target
    doc.value = await openPdf(id, target)
    const start =
      Number(route.query.page) || (target === paper.value.version_id ? paper.value.page : 1)
    page.value = Math.min(doc.value.numPages, Math.max(1, start))
    status.value = ''
    await refresh()
    entries.value = await outline(doc.value)
  } catch (e) {
    status.value = errorText(e)
  }
}
function jump(n: number) {
  if (!doc.value || !Number.isInteger(n) || n < 1 || n > doc.value.numPages) return
  page.value = n
  crop.value = false
  picked.value = { quote: '', rects: [] }
  scroller.value?.scrollTo(0, 0)
  if (paper.value?.version_id === version.value) {
    const statusUpdate = paper.value.status === 'unread' ? { status: 'reading' } : {}
    send(prefix, { page: n, ...statusUpdate }, 'PATCH').catch((e) => {
      status.value = errorText(e)
    })
  }
}
async function annotate(kind: string, text = '') {
  try {
    await send(prefix + '/annotations', {
      kind,
      text,
      ...picked.value,
      page: page.value,
      version_id: version.value,
    })
    picked.value = { quote: '', rects: [] }
    window.getSelection()?.removeAllRanges()
    panel.value?.show('批注')
    await refresh()
  } catch (e) {
    status.value = errorText(e)
  }
}
onMounted(open)
watch(
  () => route.query.page,
  (n) => jump(Number(n)),
)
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
        <button class="icon" aria-label="上一页" :disabled="page === 1" @click="jump(page - 1)">
          <ChevronLeft />
        </button>
        <input
          type="number"
          aria-label="页码"
          min="1"
          :max="doc.numPages"
          :value="page"
          @change="jump(Number(($event.target as HTMLInputElement).value))"
        />
        / {{ doc.numPages }}
        <button
          class="icon"
          aria-label="下一页"
          :disabled="page === doc.numPages"
          @click="jump(page + 1)"
        >
          <ChevronRight />
        </button>
        <button class="icon" aria-label="缩小" :disabled="zoom <= 0.5" @click="zoom -= 0.125">
          <Minus />
        </button>
        <button class="btn" @click="zoom = 1">{{ Math.round(zoom * 100) }}%</button>
        <button class="icon" aria-label="放大" :disabled="zoom >= 3" @click="zoom += 0.125">
          <Plus />
        </button>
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
        <button class="btn" @click="panel?.show('翻译')">对照翻译</button>
      </div>
      <div class="reader-desk">
        <div ref="scroller" class="paper-scroll">
          <PdfSheet
            :key="page + '-' + zoom"
            v-bind="{ doc, page, zoom, crop, marks: visible }"
            @picked="picked = $event"
            @error="status = $event"
            @cropped="crop = false"
          />
        </div>
        <ReaderSidebar
          ref="panel"
          v-bind="{ doc, base, page, entries, marks, selection: picked.quote, title: paper.title }"
          @jump="jump"
          @add="annotate('note', $event)"
          @refresh="refresh"
        />
      </div>
    </template>
  </section>
</template>
