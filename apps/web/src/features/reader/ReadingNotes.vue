<script setup lang="ts">
import { computed, onBeforeUnmount, ref, shallowReactive, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NotebookPen } from '@lucide/vue'
import type { Paper } from '../../types/library'
import { errorText } from '../../api/http'
import { saveExcerpt } from './notes/saveExcerpt'
import NoteProject from './notes/NoteProject.vue'

const props = defineProps<{ paper: Paper; version: number; page: number; selection: string }>()
const router = useRouter()
const ids = props.paper.project_ids
const preselected = Number(useRoute().query.project)
const project = ref<number | null | undefined>(
  ids.includes(preselected) ? preselected : ids.length > 1 ? undefined : (ids[0] ?? null),
)
const clips = shallowReactive(new Map<number, Blob>())
const clip = computed(() => clips.get(props.page))
const saving = ref(false)
const error = ref<{ page: number; message: string }>()
const saved = ref<{ page: number; id: number }>()
let generation = 0
watch([() => props.page, () => props.selection, clip], () => {
  generation++
})
onBeforeUnmount(() => {
  generation++
})

async function write(image?: Blob) {
  if (saving.value || project.value === undefined) return
  const { page, paper, version, selection } = props
  const active = generation
  saving.value = true
  error.value = undefined
  try {
    const note = await saveExcerpt({
      id: paper.id,
      title: paper.title,
      version,
      page,
      project: project.value,
      image,
      text: selection,
    })
    if (image && clips.get(page) === image) clips.delete(page)
    saved.value = { id: note.id, page }
    if (generation === active) await router.push({ path: '/knowledge', query: { id: note.id } })
  } catch (e) {
    error.value = { page, message: errorText(e) }
  } finally {
    saving.value = false
  }
}
defineExpose({ capture: (image: Blob, page: number) => clips.set(page, image) })
</script>

<template>
  <NoteProject
    v-if="ids.length && (clip || selection)"
    v-model="project"
    :ids="ids"
    :disabled="saving"
  />
  <button v-if="clip" class="btn" :disabled="saving || project === undefined" @click="write(clip)">
    <NotebookPen />
    截图存为笔记
  </button>
  <button v-if="clip" class="text-button" :disabled="saving" @click="clips.delete(page)">
    清除截图
  </button>
  <button v-if="selection" class="btn" :disabled="saving || project === undefined" @click="write()">
    <NotebookPen />
    摘录到笔记
  </button>
  <small v-if="saving" role="status">正在保存笔记…</small>
  <small v-else-if="error?.page === page" role="alert">{{ error.message }}</small>
  <RouterLink v-else-if="saved" :to="{ path: '/knowledge', query: { id: saved.id } }">
    打开第 {{ saved.page }} 页笔记
  </RouterLink>
</template>
