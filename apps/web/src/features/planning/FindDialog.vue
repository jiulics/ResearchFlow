<script setup lang="ts">
import { nextTick, onMounted, onBeforeUnmount, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Search } from '@lucide/vue'
import { useFinder } from './useFinder'

const router = useRouter()
const dialog = ref<HTMLDialogElement>()
const input = ref<HTMLInputElement>()
const list = ref<HTMLDivElement>()
const { opened, composing, query, results, busy, error, selected, choose } = useFinder((row) => {
  close()
  const target = router.resolve(row.to)
  const current = router.currentRoute.value
  if (target.path === '/library' && current.path === target.path && target.query.paper)
    void router.push({ path: target.path, query: { ...current.query, ...target.query } })
  else void router.push(row.to)
})

function close() {
  opened.value = false
  dialog.value?.close()
}

function open() {
  if (opened.value) return
  query.value = ''
  composing.value = false
  opened.value = true
  dialog.value?.showModal()
  input.value?.focus()
}

function shortcut(e: KeyboardEvent) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k' && !e.isComposing) {
    e.preventDefault()
    open()
  }
}

async function navigate(e: KeyboardEvent) {
  if (e.isComposing || e.keyCode === 229 || composing.value) return
  if (e.key === 'Escape') {
    e.preventDefault()
    close()
    return
  }
  if (e.key === 'Enter') {
    e.preventDefault()
    choose()
    return
  }
  const count = results.value.length
  if (!count || (e.key !== 'ArrowDown' && e.key !== 'ArrowUp')) return
  e.preventDefault()
  selected.value = (selected.value + (e.key === 'ArrowDown' ? 1 : -1) + count) % count
  await nextTick()
  list.value?.children[selected.value]?.scrollIntoView({ block: 'nearest' })
}

onMounted(() => window.addEventListener('keydown', shortcut))
onBeforeUnmount(() => window.removeEventListener('keydown', shortcut))
</script>
<template>
  <button class="icon" title="全局搜索 Ctrl+K" aria-label="全局搜索" @click="open">
    <Search />
  </button>
  <dialog
    ref="dialog"
    aria-label="检索资料"
    @click.self="close"
    @cancel="composing ? $event.preventDefault() : close()"
  >
    <div class="search-bar">
      <input
        type="search"
        placeholder="搜索文献、实验、项目和笔记"
        aria-label="搜索工作区"
        role="combobox"
        aria-controls="lookup-results"
        :aria-expanded="opened"
        :aria-activedescendant="results.length ? 'lookup-' + selected : undefined"
        maxlength="500"
        ref="input"
        v-model="query"
        @compositionstart="composing = true"
        @compositionend="composing = false"
        @keydown="navigate"
      />
      <button type="button" class="btn" @click="close">关闭</button>
    </div>
    <p v-if="error" role="alert">{{ error }}</p>
    <div
      class="matches"
      role="listbox"
      id="lookup-results"
      ref="list"
      aria-label="匹配资料"
      :aria-busy="busy"
    >
      <button
        v-for="(row, i) in results"
        :key="row.to"
        :id="'lookup-' + i"
        role="option"
        :aria-selected="selected === i"
        @click="choose(i)"
      >
        <small>{{ row.category }}</small>
        {{ row.title }}
      </button>
    </div>
    <small v-if="busy" role="status">正在查找…</small>
    <small v-else-if="!results.length && !composing && !error" role="status">没有匹配的资料</small>
    <small v-else class="hint">↑ ↓ 选择 · Enter 打开 · Esc 关闭</small>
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
.search-bar {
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
.matches button[aria-selected='true'] {
  background: var(--tint);
  color: var(--blue);
}
.hint,
[role='status'] {
  display: block;
  margin-top: 12px;
  color: var(--muted);
}
small {
  color: var(--blue);
  margin-right: 12px;
}
</style>
