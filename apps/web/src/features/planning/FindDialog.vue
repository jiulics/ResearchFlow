<script setup lang="ts">
import { nextTick, onMounted, onBeforeUnmount, ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { Search } from '@lucide/vue'
import { navigation } from '../../router'
import { collections, type Draft } from '../knowledge/types'
import { json, errorText } from '../../api/http'
type Entry = { title: string; category: string; to: string; terms?: string }
const router = useRouter()
const dialog = ref<HTMLDialogElement>(),
  input = ref<HTMLInputElement>(),
  query = ref(''),
  error = ref(''),
  records = ref<Entry[]>([])
const results = computed(() =>
  records.value
    .filter((r) =>
      (r.title + r.category + (r.terms || ''))
        .toLowerCase()
        .includes(query.value.trim().toLowerCase()),
    )
    .slice(0, 32),
)
function go(row?: Entry) {
  if (row) {
    dialog.value?.close()
    router.push(row.to)
  }
}
function shortcut(e: KeyboardEvent) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    open()
  }
}
async function open() {
  query.value = ''
  error.value = ''
  dialog.value?.showModal()
  await nextTick()
  input.value?.focus()
  try {
    const [papers, runs, projects] = await collections()
    const docs = await json<Draft[]>('/documents')
    records.value = [
      ...navigation.map((r) => ({ title: r.meta?.title || '', category: '导航', to: r.path })),
      ...projects.map((p) => ({
        title: p.name,
        category: '项目',
        to: '/projects?name=' + encodeURIComponent(p.name),
      })),
      ...papers.map((p) => ({
        title: p.title,
        category: '文献',
        to: p.version_id ? '/reader/' + p.id : '/library?paper=' + p.id,
        terms: [...p.authors, p.doi, p.abstract].join(' '),
      })),
      ...runs.map((r) => ({
        title: r.name,
        category: '实验',
        to: '/experiments?run=' + r.id,
        terms: r.filename,
      })),
      ...docs.map((d) => ({
        title: d.title,
        category: d.kind === 'note' ? '笔记' : '报告',
        to: (d.kind === 'note' ? '/knowledge' : '/reports') + '?id=' + d.id,
        terms: d.body,
      })),
    ]
  } catch (e) {
    error.value = errorText(e)
  }
}
onMounted(() => window.addEventListener('keydown', shortcut))
onBeforeUnmount(() => window.removeEventListener('keydown', shortcut))
</script>
<template>
  <button class="icon" title="全局搜索 Ctrl+K" aria-label="全局搜索" @click="open">
    <Search />
  </button>
  <dialog ref="dialog" aria-label="检索资料" @click.self="dialog?.close()">
    <form @submit.prevent="go(results[0])">
      <input type="search" placeholder="搜索文献、实验、项目和笔记" ref="input" v-model="query" />
      <button type="button" class="btn" @click="dialog?.close()">关闭</button>
    </form>
    <p v-if="error">{{ error }}</p>
    <div class="matches">
      <button v-for="row in results" :key="row.to" @click="go(row)">
        <small>{{ row.category }}</small>
        {{ row.title }}
      </button>
    </div>
  </dialog>
</template>
<style scoped>
dialog {
  width: min(600px, 94vw);
  padding: 18px;
  border: 1px solid var(--edge);
  border-radius: 14px;
  background: var(--surface);
  color: var(--ink);
}
form {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
}
input {
  flex: 1;
  min-width: 0;
  padding: 10px;
  border: 1px solid var(--edge);
  border-radius: 8px;
}
.matches {
  display: grid;
  max-height: 55vh;
  overflow: auto;
}
.matches button {
  border: none;
  background: none;
  text-align: left;
  color: inherit;
  padding: 10px;
  border-radius: 8px;
  overflow-wrap: anywhere;
}
.matches button:hover,
.matches button:focus {
  background: var(--soft);
}
small {
  color: var(--blue);
  margin-right: 12px;
}
</style>
