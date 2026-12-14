<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { libraryApi } from '../../../api/library'

const props = defineProps<{ ids: number[]; disabled: boolean }>()
const project = defineModel<number | null>()
const names = ref(new Map<number, string>())
onMounted(async () => {
  try {
    const projects = await libraryApi.projects()
    for (const item of projects) {
      if (props.ids.includes(item.id)) names.value.set(item.id, item.name)
    }
  } catch {
    // IDs remain available when the project list cannot be loaded.
  }
})
</script>

<template>
  <select v-model="project" class="btn note-project" aria-label="笔记项目" :disabled="disabled">
    <option :value="undefined" disabled>选择笔记项目</option>
    <option :value="null">不关联项目</option>
    <option v-for="id in ids" :key="id" :value="id">{{ names.get(id) ?? '项目 #' + id }}</option>
  </select>
</template>

<style scoped>
.note-project {
  max-width: min(220px, 100%);
  text-overflow: ellipsis;
}
</style>
