<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { NotebookPen } from '@lucide/vue'
import { localImage, upload } from '../knowledge/media'
import { blank, type Draft } from '../knowledge/types'
import { errorText } from '../../api/http'
import { send } from '../shared'
import type { Paper } from '../../types/library'
const props = defineProps<{ paper: Paper; version: number; page: number; selection: string }>()
const router = useRouter(),
  clip = ref<{ image: Blob; page: number }>()
const error = ref('')
async function write() {
  try {
    const page = clip.value?.page || props.page
    const label = props.paper.title + ' · 第 ' + page + ' 页'
    const body = clip.value
      ? localImage(label, await upload(clip.value.image))
      : '> ' + props.selection.replaceAll('\n', '\n> ')
    const path = '/reader/' + props.paper.id + '?version=' + props.version + '&page=' + page
    const result = await send<Draft>('/documents', {
      ...blank('note'),
      title: label,
      body,
      papers: [props.paper.id],
      project_id: props.paper.project_ids[0] || null,
      evidence: [
        {
          kind: 'paper',
          id: props.paper.id,
          path,
          label,
          text: clip.value ? '论文截图' : props.selection,
        },
      ],
    })
    await router.push({ path: '/knowledge', query: { id: result.id } })
  } catch (e) {
    error.value = errorText(e)
  }
}
defineExpose({ capture: (image: Blob, page: number) => (clip.value = { image, page }) })
</script>
<template>
  <button v-if="clip || selection" class="btn" @click="write">
    <NotebookPen />
    {{ clip ? '截图存为笔记' : '摘录到笔记' }}
  </button>
  <button v-if="clip" class="text-button" @click="clip = undefined">清除截图</button>
  <small v-if="error">{{ error }}</small>
</template>
