<script setup lang="ts">
import { onMounted, ref } from 'vue'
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
onMounted(async () => {
  try {
    plots.value = await json('/plots/saved')
  } catch (e) {
    message.value = errorText(e)
  }
})
async function insert(figure?: Figure) {
  try {
    const blob = figure
      ? await (await request('/plots/saved/' + figure.id + '/image')).blob()
      : file.value?.files?.[0]
    if (!blob) return
    const label = figure ? figure.name + ' · v' + figure.version : file.value!.files![0].name
    draft.value.body += localImage(label, await upload(blob))
    if (figure) {
      draft.value.evidence.push({
        kind: 'plot',
        id: figure.id,
        path: '/plots?saved=' + figure.id,
        label,
        text:
          figure.metric +
          '\n' +
          figure.sources.map((r) => r.name + ' · SHA-256 ' + r.sha256).join('\n'),
      })
      draft.value.runs = [...new Set([...draft.value.runs, ...figure.sources.map((r) => r.id)])]
    }
    message.value = '已插入 ' + label
  } catch (e) {
    message.value = errorText(e)
  } finally {
    if (file.value) file.value.value = ''
  }
}
</script>
<template>
  <div class="rf-actions">
    <input hidden type="file" ref="file" accept="image/png,image/jpeg" @change="insert()" />
    <button class="btn" @click="file?.click()">
      <ImagePlus />
      插入图片
    </button>
    <template v-if="plots.length">
      <select v-model="selected" aria-label="选择图表版本">
        <option :value="undefined">选择已保存的图表</option>
        <option v-for="p in plots" :key="p.id" :value="p">{{ p.name }} · v{{ p.version }}</option>
      </select>
      <button class="btn" :disabled="!selected" @click="insert(selected)">插入图表与来源</button>
    </template>
    <small>{{ message }}</small>
  </div>
</template>
