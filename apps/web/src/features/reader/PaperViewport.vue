<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref, computed, nextTick, watch } from 'vue'
import type { PDFDocumentProxy } from 'pdfjs-dist'
import type { Picked, Mark } from './pdf'
import { inView } from './annotations'
import { usePageWidth } from './usePageWidth'
import PdfSheet from './PdfSheet.vue'
const props = defineProps<{
  doc: PDFDocumentProxy
  page: number
  zoom: number
  fit: boolean
  crop: boolean
  mode: string
  marks: Mark[]
}>()
const emit = defineEmits<{
  picked: [value: Picked]
  cropped: []
  error: [value: string]
  focus: [value: number]
  scale: [value: number]
  clip: [content: Blob, page: number]
}>()
const root = ref<HTMLElement>(),
  height = ref(842)
const measured = ref<Record<number, number>>({})
const shown = ref(new Set<number>())
const continuous = computed(() => props.mode === '连续')
const double = computed(() => props.mode === '双页')
const { scale, width, current, measure, gap } = usePageWidth(root, props)
watch(current, (value) => emit('scale', value), { immediate: true })
const pages = computed(() => {
  if (continuous.value) return Array.from({ length: props.doc.numPages }, (_, n) => n + 1)
  if (!double.value) return [props.page]
  const first = props.page % 2 ? props.page : props.page - 1
  return first === props.doc.numPages ? [first] : [first, first + 1]
})
let observer: IntersectionObserver | undefined
let timer: number | undefined
const target = ref<Mark>()
function marksFor(n: number) {
  const pageMarks = props.marks.filter((m) => m.page === n)
  const temporary = target.value
  if (temporary?.page === n && temporary.id < 0) pageMarks.push(temporary)
  return pageMarks
}
function focusSheet(n: number) {
  if (target.value && target.value.id < 0) target.value = undefined
  emit('focus', n)
}
function pick(n: number, selection: Picked) {
  if (selection.quote) focusSheet(n)
  emit('picked', selection)
}
function ready(n: number, size: { height: number; width: number }) {
  measured.value[n] = size.height
  measure(n, size.width)
  nextTick(() => align(n))
}
function align(n: number) {
  if (target.value?.page === n && root.value) inView(root.value, target.value)
}
watch(
  () => props.page,
  (page) => {
    if (target.value?.page !== page) target.value = undefined
  },
)
function reveal(mark?: Mark) {
  target.value = mark
  const container = root.value
  if (!container) return
  const item = container.querySelector<HTMLElement>('[data-sheet="' + props.page + '"]')
  if (continuous.value && item) container.scrollTop = item.offsetTop - 24
  else container.scrollTop = 0
  if (mark) nextTick(() => align(mark.page))
}
async function reset() {
  observer?.disconnect()
  await nextTick()
  if (continuous.value) {
    const page = await props.doc.getPage(1)
    height.value = page.getViewport({ scale: 1 }).height
    await nextTick()
    if (!root.value) return
    observer = new IntersectionObserver(
      (items) => {
        for (const item of items) {
          const key = Number(item.target.getAttribute('data-sheet'))
          if (item.isIntersecting) shown.value.add(key)
          else shown.value.delete(key)
        }
      },
      { root: root.value, rootMargin: '400px 0px' },
    )
    root.value.querySelectorAll('[data-sheet]').forEach((node) => observer!.observe(node))
  }
  reveal(target.value)
}
function scroll() {
  if (!continuous.value) return
  clearTimeout(timer)
  timer = window.setTimeout(() => {
    const node = root.value
    if (!node) return
    const center = node.scrollTop + node.clientHeight * 0.4
    const found = [...node.querySelectorAll<HTMLElement>('[data-sheet]')].find(
      (el) => el.offsetTop + el.offsetHeight > center,
    )
    if (found) emit('focus', Number(found.dataset.sheet))
  }, 180)
}
onMounted(reset)
onBeforeUnmount(() => {
  clearTimeout(timer)
  observer?.disconnect()
})
watch(() => [props.mode, props.zoom, props.fit], reset)
watch(width, () => {
  if (props.fit && continuous.value) nextTick(() => reveal(target.value))
})
defineExpose({ reveal })
</script>
<template>
  <div class="paper-scroll" ref="root" :class="{ spread: double }" @scroll="scroll">
    <div
      v-for="n in pages"
      :data-sheet="n"
      :key="n"
      :style="
        continuous
          ? { minHeight: (measured[n] ?? height) * scale(n) + 'px', marginBottom: '16px' }
          : {}
      "
      @pointerdown.capture="focusSheet(n)"
    >
      <PdfSheet
        v-if="!continuous || shown.has(n)"
        :key="n + '-' + scale(n)"
        :doc="doc"
        :page="n"
        :zoom="scale(n)"
        :focused="target?.id"
        @ready="ready(n, $event)"
        :crop="crop"
        :marks="marksFor(n)"
        @picked="pick(n, $event)"
        @cropped="emit('cropped')"
        @error="emit('error', $event)"
        @clip="emit('clip', $event, n)"
      />
    </div>
  </div>
</template>
<style scoped>
.paper-scroll {
  position: relative;
}
.spread {
  display: flex;
  gap: v-bind("gap + 'px'");
  justify-content: safe center;
}
</style>
