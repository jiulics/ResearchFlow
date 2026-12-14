<script setup lang="ts">
import { ref, watch } from 'vue'
import { useGlossary } from './glossary/useGlossary'
import ProjectGlossary from './glossary/ProjectGlossary.vue'

const props = defineProps<{
  ids: number[]
  paperId: number
  selection?: string
  disabled: boolean
}>()
const emit = defineEmits<{ saved: [] }>()
const project = defineModel<number | null>({ required: true })
const { options, selected, active, entries, error, projects, load, save } = useGlossary(
  () => props.ids,
  project,
  () => props.paperId,
  () => emit('saved'),
)
const picked = ref(props.selection)
watch(
  [() => props.paperId, project, () => props.selection],
  ([paper, id, text], [previous, owner, old]) => {
    if (previous !== paper || (owner !== null && owner !== id)) picked.value = ''
    else if (text !== old) picked.value = text
  },
)
</script>
<template>
  <details class="project-glossary">
    <summary>项目术语 · {{ selected?.name || (project ? '项目 #' + project : '通用') }}</summary>
    <div class="rf-stack">
      <select v-model="project" :disabled="disabled" aria-label="项目术语库">
        <option :value="null">只使用通用术语</option>
        <option v-for="p in options" :key="p.id" :value="p.id">
          {{ p.name }}{{ entries.get(p.id)?.draft || entries.get(p.id)?.quick ? ' · 未保存' : '' }}
        </option>
      </select>
      <template v-if="error">
        <small role="alert">{{ error }}</small>
        <button class="text-button" @click="projects">重新读取项目</button>
      </template>
      <ProjectGlossary
        v-if="active"
        :key="paperId + '-' + active.id"
        :selection="picked"
        :entry="active"
        :disabled="disabled"
        @save="save(active)"
        @reload="load(active)"
      />
    </div>
  </details>
</template>

<style scoped>
.project-glossary {
  min-width: 0;
  overflow-wrap: anywhere;
}
.project-glossary summary {
  cursor: pointer;
  font-weight: 600;
}
.project-glossary :deep(.rf-stack) {
  gap: 9px;
  min-width: 0;
}
.project-glossary > div {
  padding-top: 10px;
}
.project-glossary :deep(textarea) {
  line-height: 1.6;
  tab-size: 4;
}
</style>
