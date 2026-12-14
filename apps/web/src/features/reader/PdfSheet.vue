<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref } from 'vue'
import { TextLayer, type PDFDocumentProxy, type RenderTask } from 'pdfjs-dist/legacy/build/pdf.mjs'
import { type Mark, type Picked, position, selection } from './pdf'
import { saveBlob } from '../shared'
import { errorText } from '../../api/http'
const props = defineProps<{
  doc: PDFDocumentProxy
  page: number
  zoom: number
  marks: Mark[]
  focused?: number
  crop: boolean
}>()
const emit = defineEmits<{
  ready: [size: { height: number; width: number }]
  picked: [value: Picked]
  error: [value: string]
  cropped: []
  clip: [image: Blob]
}>()
const container = ref<HTMLElement>()
const canvas = ref<HTMLCanvasElement>()
const rendered = ref(false)
const layer = ref<HTMLElement>()
let task: RenderTask | undefined
let text: TextLayer | undefined
let disposed = false
const box = ref<number[]>([])
let anchor: number[] = []
onBeforeUnmount(() => {
  disposed = true
  task?.cancel()
  text?.cancel()
})
onMounted(async () => {
  try {
    const page = await props.doc.getPage(props.page)
    if (disposed) return
    const scale = props.zoom
    const viewport = page.getViewport({ scale })
    const surface = canvas.value!
    const density = Math.min(
      window.devicePixelRatio || 1,
      2,
      4800 / Math.max(viewport.width, viewport.height),
    )
    surface.width = Math.floor(viewport.width * density)
    surface.height = Math.floor(viewport.height * density)
    const sheet = container.value!
    sheet.style.width = viewport.width + 'px'
    sheet.style.height = viewport.height + 'px'
    sheet.style.setProperty('--total-scale-factor', String(scale * page.userUnit))
    const { width, height } = page.getViewport({ scale: 1 })
    emit('ready', { width, height })
    task = page.render({ canvas: surface, viewport, transform: [density, 0, 0, density, 0, 0] })
    await task.promise
    if (disposed) return
    rendered.value = true
    text = new TextLayer({
      container: layer.value!,
      viewport,
      textContentSource: page.streamTextContent(),
    })
    await text.render()
  } catch (e) {
    if (!disposed) emit('error', errorText(e))
  }
})
function collect() {
  if (layer.value && !props.crop) emit('picked', selection(layer.value))
}
function point(e: PointerEvent) {
  const rect = container.value!.getBoundingClientRect()
  return [(e.clientX - rect.x) / rect.width, (e.clientY - rect.y) / rect.height].map((n) =>
    Math.max(0, Math.min(n, 1)),
  )
}
function start(e: PointerEvent) {
  if (!props.crop) return
  container.value!.setPointerCapture(e.pointerId)
  anchor = point(e)
}
function drag(e: PointerEvent) {
  if (!anchor.length || !props.crop) return
  const [x, y] = point(e),
    [a, b] = anchor
  box.value = [Math.min(x, a), Math.min(y, b), Math.abs(x - a), Math.abs(y - b)]
}
function finish() {
  if (!props.crop) {
    collect()
    return
  }
  const image = canvas.value!
  const [x, y, w, h] = box.value
  if (w > 0.005 && h > 0.005) {
    const output = document.createElement('canvas')
    output.width = image.width * w
    output.height = image.height * h
    output.getContext('2d')!.drawImage(image, -x * image.width, -y * image.height)
    output.toBlob((blob) => {
      if (blob) {
        emit('clip', blob)
        saveBlob(blob, 'figure-page-' + props.page + '.png')
      }
    })
  }
  anchor = []
  box.value = []
  emit('cropped')
}
</script>
<template>
  <div
    ref="container"
    class="pdf-sheet"
    :class="{ cropping: crop }"
    @pointerdown="start"
    @pointermove="drag"
    @pointerup="finish"
    @keyup="collect"
  >
    <canvas
      ref="canvas"
      :role="rendered ? 'img' : undefined"
      :aria-label="rendered ? 'PDF 第 ' + page + ' 页' : undefined"
    />
    <div ref="layer" class="rf-text"></div>
    <template v-for="mark in marks" :key="mark.id">
      <i
        v-for="(rect, i) in mark.rects"
        :key="i"
        :data-annotation="mark.id"
        :class="{ 'is-target': mark.id === focused }"
        :style="{
          ...position(rect),
          background: mark.kind === 'underline' ? 'transparent' : mark.color,
          borderBottom: mark.kind === 'underline' ? '2px solid #1861de' : '',
        }"
      />
    </template>
    <i v-if="box.length" :style="position(box)" class="crop-box" />
  </div>
</template>
<style scoped src="./sheet.css"></style>
