<script setup lang="ts">
import type { Paper } from '../../types/library'
import { ref, onMounted } from 'vue'
import { X, Download, Trash2 } from '@lucide/vue'
import { useLibrary } from './catalog'
import { libraryApi } from '../../api/library'
import { errorText } from '../../api/http'
import { bytes, displayDate } from '../../utils/display'
import { download } from '../../features/shared'
const props = defineProps<{ id: number }>()
const emit = defineEmits<{ close: [] }>()
const db = useLibrary()
const paper = ref<Paper>()
const modal = ref<HTMLDialogElement>()
const failure = ref('')
const busy = ref(false)
async function action(fn: () => Promise<unknown>) {
  busy.value = true
  failure.value = ''
  try {
    await fn()
    await Promise.all([load(), db.reload()])
  } catch (e) {
    failure.value = errorText(e)
  } finally {
    busy.value = false
  }
}
function upload(event: Event, kind: 'versions' | 'attachments') {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (file) action(() => libraryApi.attach(props.id, file, kind))
  input.value = ''
}
function remove(id: number) {
  if (window.confirm('确定删除这份附件？')) action(() => libraryApi.remove('attachments', id))
}
async function load() {
  try {
    const result = await libraryApi.detail(props.id)
    if (result.deleted_at) throw new Error('这篇文献已在回收站，请先恢复。')
    paper.value = result
  } catch (e) {
    failure.value = errorText(e)
  }
}
onMounted(() => {
  modal.value?.showModal()
  void load()
})
</script>
<template>
  <dialog class="paper-files" ref="modal" aria-label="文献详情" @close="emit('close')">
    <div class="modal-head">
      <h2>文献详情</h2>
      <button class="icon" aria-label="关闭" @click="modal?.close()"><X /></button>
    </div>
    <section v-if="paper" class="modal-content stack">
      <h3>{{ paper.title }}</h3>
      <p class="footnote">
        {{ [paper.authors.join('、'), paper.journal, paper.year].filter(Boolean).join(' · ') }}
      </p>
      <p v-if="paper.doi">DOI {{ paper.doi }}</p>
      <p v-if="paper.arxiv_id">arXiv {{ paper.arxiv_id }}</p>
      <a
        v-if="paper.url"
        :href="paper.url"
        rel="noopener noreferrer"
        target="_blank"
        class="footnote"
      >
        {{ paper.url }}
      </a>
      <section v-if="paper.pdf_urls?.length" class="stack">
        <strong>原文 PDF 链接</strong>
        <a
          v-for="link in paper.pdf_urls"
          :key="link"
          :href="link"
          target="_blank"
          rel="noopener noreferrer"
          class="footnote"
        >
          {{ link }} ↗
        </a>
      </section>
      <details v-if="paper.abstract">
        <summary>摘要</summary>
        <p>{{ paper.abstract }}</p>
      </details>
      <details v-if="paper.notes">
        <summary>笔记</summary>
        <p>{{ paper.notes }}</p>
      </details>
      <RouterLink
        v-for="r in db.runs.filter((r) => paper?.run_ids.includes(r.id))"
        :key="r.id"
        class="text-button"
        :to="'/experiments?run=' + r.id"
      >
        查看实验 {{ r.name }}
      </RouterLink>
      <h4>PDF 版本</h4>
      <div v-for="v in paper.versions" :key="v.id" class="section-head">
        <div>
          {{ v.filename }}
          <span v-if="paper.version_id === v.id" class="badge">当前版本</span>
          <small class="footnote">
            {{ displayDate(v.created_at) }} · {{ v.page_count }} 页 · {{ bytes(v.size) }}
          </small>
        </div>
        <div class="tools-row">
          <RouterLink class="text-button" :to="'/reader/' + id + '?version=' + v.id">
            阅读此版
          </RouterLink>
          <button
            v-if="v.id !== paper.version_id"
            class="text-button"
            :disabled="busy"
            @click="action(() => libraryApi.paper({ version_id: v.id }, id))"
          >
            设为当前
          </button>
          <button
            class="icon"
            title="下载 PDF"
            :disabled="busy"
            @click="action(() => download('/papers/' + id + '/pdf?version_id=' + v.id, v.filename))"
          >
            <Download />
          </button>
        </div>
      </div>
      <label>
        上传 PDF 版本
        <input
          :disabled="busy"
          type="file"
          name="version"
          accept=".pdf"
          @change="upload($event, 'versions')"
        />
      </label>
      <h4>附件</h4>
      <div v-for="a in paper.attachments" :key="a.id" class="section-head">
        <span>{{ a.filename }} · {{ bytes(a.size) }}</span>
        <div>
          <button
            class="icon"
            title="下载附件"
            :disabled="busy"
            @click="action(() => download('/attachments/' + a.id, a.filename))"
          >
            <Download />
          </button>
          <button class="icon" title="删除附件" :disabled="busy" @click="remove(a.id)">
            <Trash2 />
          </button>
        </div>
      </div>
      <label>
        上传附件
        <input
          :disabled="busy"
          type="file"
          name="attachment"
          @change="upload($event, 'attachments')"
        />
      </label>
    </section>
    <p v-else-if="!failure" class="modal-content">正在读取文献…</p>
    <p v-if="failure" class="notice error" role="alert">{{ failure }}</p>
  </dialog>
</template>
