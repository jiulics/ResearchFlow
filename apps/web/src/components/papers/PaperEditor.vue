<script setup lang="ts">
import { ref, reactive } from 'vue'
import { libraryApi } from '../../api/library'
import { errorText } from '../../api/http'
import { useCatalog } from '../../stores/catalog'
import { folderTree } from '../../utils/folders'
import type { Paper } from '../../types/library'
import { statusLabel } from '../../utils/display'
import EditorDialog from '../dialogs/EditorDialog.vue'
import RelationPicker from '../RelationPicker.vue'

const { paper, project, folder, tag } = defineProps<{
  paper?: Paper
  project?: number
  folder?: number
  tag?: number
}>()
const emit = defineEmits<{ close: []; saved: [summary: string] }>()
const db = useCatalog()
const identifier = ref('')
const searching = ref(false)
const lookupError = ref('')
const names = ref(paper?.authors.join('\n') ?? '')
const data = reactive({
  title: paper?.title ?? '',
  year: paper?.year ?? null,
  journal: paper?.journal ?? '',
  doi: paper?.doi ?? '',
  arxiv_id: paper?.arxiv_id ?? '',
  url: paper?.url ?? '',
  abstract: paper?.abstract ?? '',
  notes: paper?.notes ?? '',
  status: paper?.status ?? 'unread',
  project_ids: paper?.project_ids.slice() ?? (project ? [project] : []),
  folder_ids: paper?.folder_ids.slice() ?? (folder ? [folder] : []),
  tag_ids: paper?.tag_ids.slice() ?? (tag ? [tag] : []),
  run_ids: paper?.run_ids.slice() ?? [],
})

async function lookup() {
  if (!identifier.value || searching.value) return
  searching.value = true
  lookupError.value = ''
  try {
    const { authors, ...fields } = await libraryApi.lookup(identifier.value)
    names.value = authors.join('\n')
    Object.assign(data, fields)
  } catch (e) {
    lookupError.value = errorText(e)
  } finally {
    searching.value = false
  }
}

async function save() {
  const authors = names.value
    .split(/\n|;|；/)
    .map((s) => s.trim())
    .filter(Boolean)
  const result = await libraryApi.paper({ ...data, year: data.year || null, authors }, paper?.id)
  emit('saved', 'duplicate' in result && result.duplicate ? '该文献已在资料库中' : '文献信息已保存')
}
</script>

<template>
  <EditorDialog
    :title="paper ? '编辑文献' : '新建文献'"
    :save="save"
    :locked="searching"
    @close="emit('close')"
  >
    <div class="tools-row lookup">
      <input
        v-model.trim="identifier"
        name="identifier"
        aria-label="DOI 或 arXiv 编号"
        placeholder="DOI 或 arXiv 编号"
        @keydown.enter.prevent="lookup"
      />
      <button type="button" class="btn" :disabled="!identifier || searching" @click="lookup">
        {{ searching ? '检索中…' : '联网填充' }}
      </button>
    </div>
    <p v-if="lookupError" class="notice error" role="alert">{{ lookupError }}</p>
    <label>
      标题
      <input v-model.trim="data.title" required name="paper-title" maxlength="500" />
    </label>
    <label>
      作者
      <small>每行一位</small>
      <textarea v-model="names" name="paper-authors" rows="2" />
    </label>
    <div class="form-line">
      <label>
        期刊或会议
        <input v-model.trim="data.journal" name="journal" />
      </label>
      <label>
        年份
        <input type="number" min="1" max="9999" name="year" v-model.number="data.year" />
      </label>
    </div>
    <div class="form-line">
      <label>
        DOI
        <input v-model.trim="data.doi" name="doi" />
      </label>
      <label>
        arXiv
        <input v-model.trim="data.arxiv_id" name="arxiv" />
      </label>
    </div>
    <label>
      来源链接
      <input v-model.trim="data.url" name="url" type="url" />
    </label>
    <label>
      阅读状态
      <select v-model="data.status">
        <option v-for="(label, key) in statusLabel" :key="key" :value="key">{{ label }}</option>
      </select>
    </label>
    <RelationPicker title="所属项目" v-model="data.project_ids" :items="db.projects" />
    <RelationPicker title="文件夹" v-model="data.folder_ids" :items="folderTree(db.folders)" />
    <RelationPicker title="标签" v-model="data.tag_ids" :items="db.tags" />
    <RelationPicker title="关联实验" v-model="data.run_ids" :items="db.runs" />
    <label>
      摘要
      <textarea v-model="data.abstract" rows="4" />
    </label>
    <label>
      笔记
      <textarea v-model="data.notes" rows="3" />
    </label>
  </EditorDialog>
</template>
