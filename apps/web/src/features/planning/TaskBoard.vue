<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { CheckCheck, Plus, Trash2 } from '@lucide/vue'
import { useCatalog } from '../../stores/catalog'
import { json, request, errorText } from '../../api/http'
import { send } from '../shared'
import '../workspace.css'
type Task = {
  id: number
  title: string
  project_id: number | null
  stage: string
  due: string | null
  done: boolean
  project?: string
}
const db = useCatalog()
const today = new Date().toLocaleDateString('sv-SE')
const tasks = ref<Task[]>([]),
  project = ref<number | null>(null),
  due = ref(''),
  stage = ref('实验'),
  title = ref(''),
  error = ref('')
const visible = computed(() =>
  tasks.value.filter((t) => !project.value || t.project_id === project.value),
)
const pending = computed(() => visible.value.filter((t) => !t.done).length)
const path = '/planning/tasks'
async function refresh(action?: () => Promise<unknown>) {
  try {
    error.value = ''
    await action?.()
    tasks.value = await json(path)
  } catch (e) {
    error.value = errorText(e)
  }
}
function add() {
  refresh(async () => {
    await send(path, {
      title: title.value,
      project_id: project.value,
      stage: stage.value,
      due: due.value || null,
    })
    title.value = ''
  })
}
function toggle(t: Task) {
  refresh(() => send(path + '/' + t.id, { ...t, done: !t.done }, 'PUT'))
}
function remove(id: number) {
  refresh(() => request(path + '/' + id, { method: 'DELETE' }))
}
onMounted(() => refresh())
</script>
<template>
  <section class="panel rf-stack board">
    <div class="section-head">
      <h2>
        <CheckCheck />
        研究计划
        <small>{{ pending }} 项待办</small>
      </h2>
      <select v-model="project" aria-label="筛选和指定项目">
        <option :value="null">全部项目</option>
        <option v-for="item in db.projects" :key="item.id" :value="item.id">{{ item.name }}</option>
      </select>
    </div>
    <form class="rf-actions" @submit.prevent="add">
      <input placeholder="下一项研究任务" required v-model.trim="title" maxlength="300" />
      <select v-model="stage" aria-label="研究阶段">
        <option v-for="s in ['选题', '调研', '实验', '分析', '撰写', '投稿', '其他']" :key="s">
          {{ s }}
        </option>
      </select>
      <input type="date" aria-label="截止日期" v-model="due" />
      <button class="btn primary" :disabled="!title">
        <Plus />
        添加
      </button>
    </form>
    <p v-if="error" class="notice error">{{ error }}</p>
    <progress v-if="visible.length" :value="visible.length - pending" :max="visible.length" />
    <div class="task" v-for="t in visible" :key="t.id">
      <label :class="{ done: t.done }">
        <input type="checkbox" :checked="t.done" @change="toggle(t)" />
        {{ t.title }}
      </label>
      <small>{{ t.project }} · {{ t.stage }}</small>
      <small :class="{ overdue: t.due && t.due <= today && !t.done }">{{ t.due }}</small>
      <button class="icon" aria-label="删除待办" @click="remove(t.id)"><Trash2 /></button>
    </div>
  </section>
</template>
<style scoped>
.board {
  padding: 22px;
  margin-top: 22px;
}
.board form input:first-child {
  flex: 1;
  min-width: 190px;
}
progress {
  height: 6px;
  width: 100%;
  accent-color: var(--teal);
}
.task {
  display: flex;
  gap: 8px;
  align-items: center;
  flex-wrap: wrap;
}
.task label {
  flex: 1;
  min-width: 150px;
  cursor: pointer;
}
.done {
  text-decoration: line-through;
  color: var(--muted);
}
.overdue {
  color: #d85d28;
}
</style>
