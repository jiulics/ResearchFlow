<script setup lang="ts">
import { onMounted, onScopeDispose, ref, watch } from 'vue'
import { ImagePlus } from '@lucide/vue'
import { json, request, errorText } from '../../api/http'
import { localImage, upload } from './media'
import type { Draft } from './types'
type Figure = {
  id: number
  name: string
  version: number
  metric: string
  sources: { id: number; name: string; sha256: string }[]
}
const draft = defineModel<Draft>({ required: true })
const plots = ref<Figure[]>([])
const file = ref<HTMLInputElement>()
const message = ref('')
const selected = ref<Figure>()
const pending = ref(false)
defineExpose({ pending })
let generation = 0

function clear() {
  generation++
  pending.value = false
  selected.value = undefined
  message.value = ''
  if (file.value) file.value.value = ''
}
watch(draft, clear, { flush: 'sync' })
onScopeDispose(clear)

onMounted(async () => {
  try {
    plots.value = await json('/plots/saved')
  } catch (e) {
    message.value = errorText(e)
  }
})
async function insert(figure?: Figure) {
  if (pending.value) return
  const target = draft.value
  const local = file.value?.files?.[0]
  const label = figure ? figure.name + ' · v' + figure.version : local?.name
  if (!label) return
  const operation = ++generation
  const active = () => generation === operation && draft.value === target
  pending.value = true
  message.value = ''
  try {
    const blob = figure
      ? await (await request('/plots/saved/' + figure.id + '/image')).blob()
      : local
    if (!blob || !active()) return
    const imageId = await upload(blob)
    if (!active()) return
    // Commit the image and provenance together, appending to the latest typed text.
    target.body += localImage(label, imageId)
    if (figure) {
      target.evidence.push({
        kind: 'plot',
        id: figure.id,
        path: '/plots?saved=' + figure.id,
        label,
        text:
          figure.metric +
          '\n' +
          figure.sources.map((r) => r.name + ' · SHA-256 ' + r.sha256).join('\n'),
      })
      target.runs = [...new Set([...target.runs, ...figure.sources.map((r) => r.id)])]
    }
    message.value = '已插入 ' + label
  } catch (e) {
    if (active()) message.value = errorText(e)
  } finally {
    if (active()) {
      pending.value = false
      if (file.value) file.value.value = ''
    }
  }
}
</script>
<template>
  <div class="rf-actions">
    <input hidden type="file" ref="file" accept="image/png,image/jpeg" @change="insert()" />
    <button class="btn" :disabled="pending" @click="file?.click()">
      <ImagePlus />
      插入图片
    </button>
    <template v-if="plots.length">
      <select v-model="selected" :disabled="pending" aria-label="选择图表版本">
        <option :value="undefined">选择已保存的图表</option>
        <option v-for="p in plots" :key="p.id" :value="p">{{ p.name }} · v{{ p.version }}</option>
      </select>
      <button class="btn" :disabled="!selected || pending" @click="insert(selected)">
        插入图表与来源
      </button>
    </template>
    <small v-if="pending" role="status">正在插入图片，切换文档将取消本次插入。</small>
    <small v-else>{{ message }}</small>
  </div>
</template>
