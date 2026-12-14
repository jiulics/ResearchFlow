<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { Plus, Upload, Download, RefreshCw, X, Highlighter, Search } from '@lucide/vue'
import { useRoute, useRouter } from 'vue-router'
import { provideLibrary } from '../components/papers/catalog'
import { selectedTags } from '../utils/paperFilters'
import { usePaperFilters } from '../composables/usePaperFilters'
import { libraryApi } from '../api/library'
import { errorText } from '../api/http'
import type { Paper } from '../types/library'
import { download } from '../features/shared'
import SmartCollections from '../components/papers/SmartCollections.vue'
import PaperEditor from '../components/papers/PaperEditor.vue'
import PaperFiles from '../components/papers/PaperFiles.vue'
import LibrarySidebar from '../components/papers/LibrarySidebar.vue'
import type { Preview } from '../components/papers/tagMerge/preview'
import ImportPapers from '../components/papers/ImportPapers.vue'
import PaperSearch from '../components/papers/PaperSearch.vue'
import PaperList from '../components/papers/PaperList.vue'

const route = useRoute()
const router = useRouter()
const { filters, view, project, folder, tag, deleted, navigate, apply } = usePaperFilters()
const db = provideLibrary(filters)
const editor = ref<Paper | null>()
const details = ref<number>()
const importing = ref(false)
const message = ref('')
const error = ref('')
const busy = ref(false)
const format = ref('bibtex')
const mergeRevision = ref(0)

function merged({ source, target }: Preview) {
  const tags = selectedTags(filters.value)
  if (tags.includes(source.id)) {
    const remapped = tags.map((id) => (id === source.id ? target.id : id))
    apply({ ...filters.value, tag: undefined, tags: remapped })
  }
  mergeRevision.value++
  saved('已将「' + source.name + '」合并到「' + target.name + '」')
}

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
  busy.value = true
  error.value = ''
  try {
    await download(
      '/bibliography/export',
      'references.' + (format.value === 'bibtex' ? 'bib' : format.value),
      { filters: filters.value, format: format.value },
    )
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}

async function edit(id: number) {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    editor.value = await libraryApi.detail(id)
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}

function closeDetails() {
  details.value = undefined
  if (route.query.paper) void router.replace({ query: { ...route.query, paper: undefined } })
}

function saved(summary: string) {
  message.value = summary
  error.value = ''
  db.reload()
}

onMounted(() => db.reload())
watch(
  () => route.query.paper,
  (key) => {
    const id = Number(key)
    details.value = Number.isSafeInteger(id) && id > 0 ? id : undefined
  },
  { immediate: true },
)
</script>

<template>
  <div class="page-heading">
    <h1>文献中心</h1>
    <div class="page-actions">
      <RouterLink v-if="!deleted" class="btn" :to="{ path: '/fulltext', query: { ...filters } }">
        <Search />
        全文检索
      </RouterLink>
      <RouterLink class="btn" to="/annotations">
        <Highlighter />
        批注总览
      </RouterLink>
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
      :tags="filters.tags"
      :project="project"
      :folder="folder"
      :tag="tag"
      @navigate="navigate"
      @merged="merged"
    >
      <SmartCollections :key="mergeRevision" :filters="filters" @apply="apply" />
    </LibrarySidebar>
    <section class="panel paper-panel">
      <div v-if="view === 'inbox'" class="section-head inbox-tools">
        <h2>收件箱</h2>
        <button class="btn" :disabled="busy" @click="synchronize">
          <RefreshCw />
          同步扩展收藏
        </button>
      </div>
      <PaperSearch :filters="filters" @apply="apply" />
      <div class="section-head paper-export">
        <small v-if="db.searching" role="status">正在检索…</small>
        <small v-else>{{ db.results.total }} 篇文献</small>
        <div class="tools-row" v-if="!deleted">
          <select v-model="format" aria-label="书目格式">
            <option value="bibtex">BibTeX</option>
            <option value="ris">RIS</option>
            <option value="json">CSL JSON</option>
          </select>
          <button
            class="text-button"
            :disabled="!db.results.total || db.searching || busy"
            @click="exportReferences"
          >
            <Download />
            导出书目
          </button>
        </div>
      </div>
      <PaperList :trash="deleted" @edit="edit" @detail="details = $event" />
    </section>
  </div>
  <PaperEditor
    v-if="editor !== undefined"
    :paper="editor ?? undefined"
    :project="project"
    :folder="folder"
    :tags="selectedTags(filters)"
    @saved="saved"
    @close="editor = undefined"
  />
  <ImportPapers
    v-if="importing"
    :project="project"
    :folder="folder"
    :tags="selectedTags(filters)"
    @imported="message = $event"
    @close="importing = false"
  />
  <PaperFiles v-if="details" :key="details" :id="details" @close="closeDetails" />
</template>
