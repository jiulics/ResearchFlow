<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ArrowLeft, X } from '@lucide/vue'
import { projectQuery, usePage, useSearch } from '../../projects/requests'
import Pager from '../../projects/Pager.vue'
import { stamp } from '../../projects/links'
import { stages, type Stage } from '../../remote/types'
import type { Citation, JobCitation } from '../types'
import NoteSelection from './NoteSelection.vue'
import './sources.css'

type Choice = {
  id: string | number
  name: string
  state?: Stage
  updated_at: string
  version?: number
}
const props = defineProps<{ kind: 'note' | 'job'; project: number | null; exclude?: number }>()
const emit = defineEmits<{ close: []; insert: [item: Citation, quote: boolean] }>()
const dialog = ref<HTMLDialogElement>()
const restrict = ref(!!props.project)
const quote = ref(true)
const active = ref<Choice>()
const title = computed(() => (props.kind === 'note' ? '笔记' : '训练任务'))
const { input, query } = useSearch()
const { data, page, busy, failure } = usePage<Choice>(() => {
  const p = new URLSearchParams({ kind: props.kind, q: query.value })
  if (restrict.value && props.project) p.set('project_id', String(props.project))
  if (props.exclude && props.kind === 'note') p.set('exclude_id', String(props.exclude))
  return '/documents/sources?' + p
})
const preview = projectQuery<JobCitation>(() =>
  props.kind === 'job' && active.value
    ? '/documents/sources/jobs/' + encodeURIComponent(active.value.id)
    : '',
)
const job = preview.data
const ready = computed(() => job.value && job.value.id === active.value?.id && !preview.busy.value)
onMounted(() => dialog.value?.showModal())
function insert(source: Citation) {
  emit('insert', source, quote.value)
}
</script>
<template>
  <dialog ref="dialog" class="citation-dialog" :aria-label="'引用' + title" @close="emit('close')">
    <header class="rf-actions">
      <button v-if="active" class="icon" aria-label="返回来源列表" @click="active = undefined">
        <ArrowLeft />
      </button>
      <h2>引用{{ title }}</h2>
      <button class="icon" aria-label="关闭" @click="dialog?.close()"><X /></button>
    </header>
    <div class="rf-stack citation-content">
      <template v-if="!active">
        <div class="rf-actions">
          <input
            type="search"
            :aria-label="'搜索' + title + '来源'"
            :placeholder="'搜索' + title"
            v-model="input"
            maxlength="500"
          />
          <label v-if="project">
            <input type="checkbox" v-model="restrict" />
            仅本项目
          </label>
        </div>
        <p v-if="failure" class="notice error" role="alert">{{ failure }}</p>
        <div v-else-if="data" class="rf-stack citation-options" :inert="busy" :aria-busy="busy">
          <button class="rf-card" v-for="item in data.items" :key="item.id" @click="active = item">
            <strong>{{ item.name }}</strong>
            <small>
              {{
                item.state
                  ? String(item.id).slice(0, 8) + ' · ' + (stages[item.state] || '待核对')
                  : 'v' + item.version
              }}
              · {{ stamp(item.updated_at) }}
            </small>
          </button>
          <p v-if="!data.total">没有匹配的{{ title }}</p>
          <Pager :data="data" v-model="page" :busy="busy" :title="title" />
        </div>
      </template>
      <template v-else>
        <label>
          <input type="checkbox" v-model="quote" />
          正文同时插入{{ kind === 'note' ? '摘录' : '任务摘要' }}
        </label>
        <NoteSelection v-if="kind === 'note'" :id="Number(active.id)" @insert="insert" />
        <template v-else-if="ready && job">
          <h3>{{ job.label }}</h3>
          <p class="rf-card">{{ job.text }}</p>
          <div class="rf-actions citation-footer">
            <small>按这次本地记录引用</small>
            <button class="btn primary" @click="insert(job)">插入来源</button>
          </div>
        </template>
        <p v-else-if="preview.failure.value" role="alert" class="notice error">
          {{ preview.failure.value }}
        </p>
        <p v-else role="status">正在读取本地任务…</p>
      </template>
    </div>
  </dialog>
</template>
