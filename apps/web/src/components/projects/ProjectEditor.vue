<script setup lang="ts">
import { reactive } from 'vue'
import { libraryApi } from '../../api/library'
import { useCatalog } from '../../stores/catalog'
import type { Project } from '../../types/library'
import EditorDialog from '../dialogs/EditorDialog.vue'
import RelationPicker from '../RelationPicker.vue'

const { project } = defineProps<{ project?: Project }>()
const emit = defineEmits<{ close: []; saved: [] }>()
const db = useCatalog()
const data = reactive({
  name: project?.name ?? '',
  description: project?.description ?? '',
  color: project?.color || '#2855eb',
  run_ids: [...(project?.run_ids ?? [])],
  paper_ids: [...(project?.paper_ids ?? [])],
  tag_ids: [...(project?.tag_ids ?? [])],
})
const papers = db.papers.map((p) => ({ id: p.id, name: p.title }))
</script>

<template>
  <EditorDialog
    :title="project ? '编辑项目' : '新建项目'"
    :save="() => libraryApi.project(data, project?.id)"
    @close="emit('close')"
    @saved="emit('saved')"
  >
    <div class="form-line">
      <label>
        项目名称
        <input
          name="project-name"
          required
          v-model.trim="data.name"
          maxlength="500"
          placeholder="输入项目名称"
        />
      </label>
      <label>
        项目颜色
        <input type="color" v-model="data.color" />
      </label>
    </div>
    <label>
      项目简介
      <textarea
        name="project-description"
        v-model.trim="data.description"
        rows="3"
        placeholder="研究方向、目标或进展"
      ></textarea>
    </label>
    <RelationPicker title="关联文献" :items="papers" v-model="data.paper_ids" />
    <RelationPicker title="关联实验" :items="db.runs" v-model="data.run_ids" />
    <RelationPicker title="项目标签" :items="db.tags" v-model="data.tag_ids" />
  </EditorDialog>
</template>
