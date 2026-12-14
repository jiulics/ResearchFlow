<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { CheckCheck, Pencil, Plus, Trash2 } from '@lucide/vue'
import { errorText, request } from '../../api/http'
import { send } from '../shared'
import { usePage } from '../projects/requests'
import Pager from '../projects/Pager.vue'
import type { ProjectOption, Task } from '../projects/models'
import TaskEdit from './TaskEdit.vue'
import './tasks.css'

const props = defineProps<{ current?: ProjectOption; projects?: ProjectOption[] }>()
const emit = defineEmits<{ changed: [] }>()
const project = ref<number | null>(null)
const selected = computed(() => props.current?.id ?? project.value)
const { page, data, busy, failure, reload } = usePage<Task, { completed: number }>(
  () => '/projects/tasks' + (selected.value ? '?project_id=' + selected.value : ''),
)
const pending = computed(() => (data.value ? data.value.total - data.value.completed : 0))
const title = ref('')
const due = ref('')
const stage = ref('实验')
const editing = ref<Task>()
const saving = ref(false)
const error = ref('')
const stages = ['选题', '调研', '实验', '分析', '撰写', '投稿', '其他']
const path = '/planning/tasks'
const today = new Date().toLocaleDateString('sv-SE')

watch(
  () => props.projects,
  (items) => {
    if (items && project.value && !items.some((item) => item.id === project.value))
      project.value = null
  },
)
async function changed() {
  emit('changed')
  await reload()
}
async function update(action: () => Promise<unknown>) {
  if (saving.value) return
  saving.value = true
  error.value = ''
  try {
    await action()
    await changed()
  } catch (e) {
    error.value = errorText(e)
  } finally {
    saving.value = false
  }
}
function add() {
  void update(async () => {
    await send(path, {
      title: title.value,
      stage: stage.value,
      project_id: selected.value,
      due: due.value || null,
    })
    title.value = due.value = ''
    if (page.value !== 1) page.value = 1
  })
}
function toggle(item: Task) {
  void update(() => send(path + '/' + item.id, { ...item, done: !item.done }, 'PUT'))
}
function remove(item: Task) {
  if (confirm('删除待办「' + item.title + '」？'))
    void update(() => request(path + '/' + item.id, { method: 'DELETE' }))
}
defineExpose({ reload })
</script>
<template>
  <section class="panel project-panel project-tasks" aria-label="研究计划">
    <div class="section-head">
      <h2>
        <CheckCheck />
        研究计划
        <small v-if="data">{{ pending }} 项待办</small>
      </h2>
      <select v-if="!current" v-model="project" aria-label="筛选和指定项目" :disabled="saving">
        <option :value="null">全部项目</option>
        <option v-for="item in projects" :key="item.id" :value="item.id">{{ item.name }}</option>
      </select>
    </div>
    <form @submit.prevent="add">
      <fieldset class="task-input" :disabled="saving">
        <input
          placeholder="下一项研究任务"
          aria-label="下一项研究任务"
          required
          v-model.trim="title"
          maxlength="300"
        />
        <select v-model="stage" aria-label="研究阶段">
          <option v-for="s in stages" :key="s">{{ s }}</option>
        </select>
        <input type="date" aria-label="截止日期" v-model="due" />
        <button class="btn primary" :disabled="!title">
          <Plus />
          添加
        </button>
      </fieldset>
    </form>
    <p v-if="error || failure" class="notice error" role="alert">{{ error || failure }}</p>
    <template v-if="data">
      <div v-if="data.total && !current" class="task-count">
        <progress :max="data.total" :value="data.completed" aria-label="计划完成情况" />
        <small>{{ data.completed }} / {{ data.total }} 项完成</small>
      </div>
      <div :inert="busy || saving" :aria-busy="busy || saving">
        <div
          v-for="item in data.items"
          :key="item.id"
          class="project-line task-entry"
          :data-task-id="item.id"
        >
          <label :class="{ done: item.done }">
            <input type="checkbox" :checked="item.done" @change="toggle(item)" />
            {{ item.title }}
          </label>
          <small v-if="!current && item.project">{{ item.project }}</small>
          <span class="badge">{{ item.stage }}</span>
          <small v-if="item.due" :class="{ overdue: item.due < today && !item.done }">
            {{ item.due === today ? '今天到期' : item.due }}
          </small>
          <div class="task-actions">
            <button class="icon" aria-label="编辑待办" @click="editing = item"><Pencil /></button>
            <button class="icon" aria-label="删除待办" @click="remove(item)"><Trash2 /></button>
          </div>
        </div>
      </div>
      <Pager :data="data" :busy="busy || saving" title="研究计划" v-model="page" />
    </template>
    <TaskEdit
      v-if="editing"
      :item="editing"
      :stages="stages"
      :projects="current ? undefined : projects"
      @saved="changed"
      @close="editing = undefined"
    />
  </section>
</template>
