<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Plus, Upload, Download, RefreshCw, X } from '@lucide/vue'
import { useRoute } from 'vue-router'
import { useCatalog } from '../stores/catalog'
import { usePaperFilters } from '../composables/usePaperFilters'
import { libraryApi } from '../api/library'
import { errorText } from '../api/http'
import type { Paper } from '../types/library'
import { download } from '../features/shared'
import SmartCollections from '../components/papers/SmartCollections.vue'
import PaperEditor from '../components/papers/PaperEditor.vue'
import PaperFiles from '../components/papers/PaperFiles.vue'
import LibrarySidebar from '../components/papers/LibrarySidebar.vue'
import ImportPapers from '../components/papers/ImportPapers.vue'
import PaperList from '../components/papers/PaperList.vue'

const db = useCatalog()
const route = useRoute()
const { search, order, view, project, folder, tag, deleted, navigate, apply, filtered } =
  usePaperFilters()
const editor = ref<Paper | null>()
const details = ref<number>()
const importing = ref(false)
const message = ref('')
const error = ref('')
const busy = ref(false)
const format = ref('bibtex')

async function synchronize() {
  busy.value = true
  error.value = ''
  try {
    const { count, failed } = await libraryApi.capture()
    message.value = `已同步 ${count} 篇收藏` + (failed ? `，${failed} 篇失败` : '')
    await db.reload()
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}

async function exportReferences() {
  const params = new URLSearchParams({ format: format.value })
  if (filtered.value.length !== db.papers.length)
    filtered.value.forEach((p) => params.append('paper_id', String(p.id)))
  busy.value = true
  error.value = ''
  try {
    await download(
      '/bibliography/export?' + params,
      'references.' + (format.value === 'bibtex' ? 'bib' : format.value),
    )
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}

function saved(summary: string) {
  message.value = summary
  error.value = ''
  db.reload()
}

onMounted(async () => {
  await db.reload()
  const id = Number(route.query.paper)
  if (db.papers.some((p) => p.id === id)) details.value = id
})
</script>

<template>
  <div class="page-heading">
    <h1>文献中心</h1>
    <div class="page-actions">
      <button class="btn" id="new-paper" @click="editor = null">
        <Plus />
        新建文献
      </button>
      <button class="btn primary" id="import-papers" @click="importing = true">
        <Upload />
        导入文献
      </button>
    </div>
  </div>
  <p v-if="error || db.error" class="notice error page-message" role="alert">
    {{ error || db.error }}
  </p>
  <p v-if="message" class="notice page-message" role="status">
    {{ message }}
    <button class="icon" aria-label="关闭提示" @click="message = ''"><X /></button>
  </p>
  <div class="library-layout">
    <LibrarySidebar
      :view="view"
      :project="project"
      :folder="folder"
      :tag="tag"
      @navigate="navigate"
    >
      <SmartCollections :filters="{ search, order, view, project, folder, tag }" @apply="apply" />
    </LibrarySidebar>
    <section class="panel paper-panel">
      <div v-if="view === 'inbox'" class="section-head inbox-tools">
        <h2>收件箱</h2>
        <button class="btn" :disabled="busy" @click="synchronize">
          <RefreshCw />
          同步扩展收藏
        </button>
      </div>
      <div class="tools-row library-tools">
        <input
          id="paper-search"
          v-model="search"
          type="search"
          aria-label="搜索文献"
          placeholder="搜索标题、作者、DOI、摘要与笔记"
        />
        <select v-model="order" aria-label="排序">
          <option value="recent">最近更新</option>
          <option value="year">年份降序</option>
          <option value="title">按标题</option>
        </select>
      </div>
      <div class="section-head paper-export">
        <small>{{ filtered.length }} 篇文献</small>
        <div class="tools-row" v-if="!deleted">
          <select v-model="format" aria-label="书目格式">
            <option value="bibtex">BibTeX</option>
            <option value="ris">RIS</option>
            <option value="json">CSL JSON</option>
          </select>
          <button
            class="text-button"
            :disabled="!filtered.length || busy"
            @click="exportReferences"
          >
            <Download />
            导出书目
          </button>
        </div>
      </div>
      <PaperList
        :items="filtered"
        :trash="deleted"
        @edit="editor = $event"
        @detail="details = $event"
      />
    </section>
  </div>
  <PaperEditor
    v-if="editor !== undefined"
    :paper="editor ?? undefined"
    :project="project"
    :folder="folder"
    :tag="tag"
    @saved="saved"
    @close="editor = undefined"
  />
  <ImportPapers
    v-if="importing"
    :project="project"
    :folder="folder"
    @imported="message = $event"
    @close="importing = false"
  />
  <PaperFiles v-if="details" :id="details" @close="details = undefined" />
</template>
