<script setup lang="ts">
import { ref, watch } from 'vue'
import { NotebookPen, Check } from '@lucide/vue'
import { errorText } from '../../api/http'
import { send } from '../shared'
import { passageNote, type NoteContext } from './passageNote'
import type { Layout } from './parallel'

const props = defineProps<{
  context: NoteContext
  layout: Layout
  index: number
  translation: string
  disabled: boolean
  dirty: boolean
}>()
const saving = ref(false)
const saved = ref<number>()
const failure = ref('')
let revision = 0
watch(
  [
    () => props.layout,
    () => props.translation,
    () => props.context.project,
    () => props.context.language,
  ],
  () => {
    revision++
    saved.value = undefined
    failure.value = ''
  },
)

function checkDraft(event: MouseEvent) {
  if (props.dirty && !confirm('本页还有未保存的校订。要放弃这些校订并打开笔记吗？')) {
    event.preventDefault()
  }
}
async function save() {
  if (saving.value || !props.translation.trim()) return
  const pending = revision
  saving.value = true
  failure.value = ''
  try {
    const note = await passageNote(props.context, props.layout, props.index, props.translation)
    const result = await send<{ id: number }>('/documents', note)
    if (pending === revision) saved.value = result.id
  } catch (error) {
    if (pending === revision) failure.value = errorText(error)
  } finally {
    saving.value = false
  }
}
</script>
<template>
  <div class="passage-note">
    <template v-if="saved">
      <span role="status">
        <Check />
        已存入知识笔记
      </span>
      <RouterLink @click.capture="checkDraft" :to="{ path: '/knowledge', query: { id: saved } }">
        打开笔记
      </RouterLink>
      <small v-if="dirty">笔记已收录当前译文。离开前请保存本页校订。</small>
    </template>
    <button
      v-else
      class="text-button"
      :disabled="disabled || saving || !translation.trim()"
      @click="save"
    >
      <NotebookPen />
      {{ saving ? '正在保存…' : '存为双语笔记' }}
    </button>
    <small v-if="failure" role="alert" class="notice error">{{ failure }}</small>
  </div>
</template>
