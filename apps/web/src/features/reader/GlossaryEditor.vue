<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import { json, errorText } from '../../api/http'
import type { Project } from '../../types/library'
import { send } from '../shared'
const props = defineProps<{ ids: number[]; disabled: boolean }>()
const emit = defineEmits<{ saved: [] }>()
const project = defineModel<number | null>({ required: true })
const options = ref<Project[]>([]),
  body = ref(''),
  message = ref('')
onMounted(async () => {
  try {
    options.value = (await json<Project[]>('/projects')).filter((p) => props.ids.includes(p.id))
  } catch (e) {
    message.value = errorText(e)
  }
})
watch(
  project,
  async (id) => {
    body.value = ''
    message.value = ''
    if (!id) return
    try {
      const data = await json<{ body: string }>('/glossaries/' + id)
      if (project.value === id) body.value = data.body
    } catch (e) {
      message.value = errorText(e)
    }
  },
  { immediate: true },
)
async function save() {
  const id = project.value
  try {
    await send('/glossaries/' + id, { body: body.value }, 'PUT')
    if (project.value !== id) return
    emit('saved')
    message.value = '项目术语已保存'
  } catch (e) {
    message.value = errorText(e)
  }
}
</script>
<template>
  <details>
    <summary>项目术语 · {{ options.find((p) => p.id === project)?.name || '通用' }}</summary>
    <select v-model="project" :disabled="disabled" aria-label="项目术语库">
      <option :value="null">只使用通用术语</option>
      <option v-for="p in options" :key="p.id" :value="p.id">{{ p.name }}</option>
    </select>
    <template v-if="project">
      <textarea rows="5" v-model="body" placeholder="例如  precision = 精确率" />
      <button class="btn" :disabled="disabled" @click="save">保存项目术语</button>
    </template>
    <small>{{ message }}</small>
  </details>
</template>
