<script setup lang="ts">
import { reactive } from 'vue'
import { libraryApi } from '../../api/library'
import ResourcePicker from '../../features/projects/ResourcePicker.vue'
import { projectQuery } from '../../features/projects/requests'
import type { Project, Tag } from '../../types/library'
import EditorDialog from '../dialogs/EditorDialog.vue'
import RelationPicker from '../RelationPicker.vue'

const { project } = defineProps<{ project?: Project }>()
const emit = defineEmits<{ close: []; saved: [] }>()
const { data: tags, failure } = projectQuery<Tag[]>(() => '/tags')
const data = reactive({
  name: project?.name ?? '',
  description: project?.description ?? '',
  color: project?.color || '#2855eb',
  run_ids: [...(project?.run_ids ?? [])],
  paper_ids: [...(project?.paper_ids ?? [])],
  tag_ids: [...(project?.tag_ids ?? [])],
})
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
    <ResourcePicker title="关联文献" kind="papers" v-model="data.paper_ids" />
    <ResourcePicker title="关联实验" kind="runs" v-model="data.run_ids" />
    <small v-if="failure" role="alert">{{ failure }}</small>
    <RelationPicker title="项目标签" :items="tags ?? []" v-model="data.tag_ids" />
  </EditorDialog>
</template>
