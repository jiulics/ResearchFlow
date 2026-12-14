<script setup lang="ts">
import { reactive } from 'vue'
import EditorDialog from '../../components/dialogs/EditorDialog.vue'
import type { ProjectOption, Task } from '../projects/models'
import { send } from '../shared'

const props = defineProps<{ item: Task; stages: string[]; projects?: ProjectOption[] }>()
const emit = defineEmits<{ close: []; saved: [] }>()
const draft = reactive({ ...props.item })
async function save() {
  await send('/planning/tasks/' + draft.id, { ...draft, due: draft.due || null }, 'PUT')
  emit('saved')
}
</script>
<template>
  <EditorDialog title="编辑待办" :save="save" @close="emit('close')">
    <label>
      任务名称
      <input v-model.trim="draft.title" required maxlength="300" />
    </label>
    <label v-if="projects">
      所属项目
      <select v-model="draft.project_id">
        <option :value="null">不指定项目</option>
        <option v-for="p in projects" :key="p.id" :value="p.id">{{ p.name }}</option>
      </select>
    </label>
    <div class="form-line">
      <label>
        研究阶段
        <select v-model="draft.stage">
          <option v-for="s in stages" :key="s">{{ s }}</option>
        </select>
      </label>
      <label>
        截止日期
        <input v-model="draft.due" type="date" />
      </label>
    </div>
  </EditorDialog>
</template>
