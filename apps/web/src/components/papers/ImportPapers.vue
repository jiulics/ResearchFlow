<script setup lang="ts">
import { computed, ref } from 'vue'
import { useFileImport } from './imports/useFileImport'
import PairPreview from './imports/PairPreview.vue'
import { useIdentifierImport } from '../../composables/useIdentifierImport'
import { useLibrary } from './catalog'
import { folderTree } from '../../utils/folders'
import RelationPicker from '../RelationPicker.vue'
import EditorDialog from '../dialogs/EditorDialog.vue'
const props = defineProps<{ project?: number; folder?: number; tags: number[] }>()
const emit = defineEmits<{ close: []; imported: [summary: string] }>()
const db = useLibrary()
const targetProject = ref(props.project)
const targetFolder = ref(props.folder)
const targetTags = ref([...props.tags])
const inputKey = ref(0)
function stopPreview() {
  clear()
  inputKey.value++
}
const mode = ref<'files' | 'directory' | 'ids'>('files')
const directory = computed(() => mode.value === 'directory')
const { identifiers, summary, failed, running, cancel, importIds } = useIdentifierImport(db.reload)
const {
  files,
  select,
  clear,
  resolved,
  choices,
  reuse,
  pairs,
  selected,
  errors,
  failures,
  progress,
  loading,
  saveFiles,
} = useFileImport(db.reload)

function switchInput(value: 'files' | 'directory' | 'ids') {
  if (value === mode.value) return
  mode.value = value
  clear()
}
async function submit() {
  if (mode.value === 'ids') {
    emit('imported', await importIds(targetProject.value, targetFolder.value, targetTags.value))
    return
  }
  emit(
    'imported',
    await saveFiles({
      project: targetProject.value,
      folder: targetFolder.value,
      folders: db.folders.slice(),
      tags: targetTags.value,
    }),
  )
}
</script>
<template>
  <EditorDialog
    class="paper-import-dialog"
    title="导入文献"
    :save="submit"
    :locked="loading"
    :submit="mode === 'ids' ? '联网查询并导入' : '开始导入'"
    @close="emit('close')"
  >
    <div class="segment">
      <button type="button" :aria-pressed="mode === 'files'" @click="switchInput('files')">
        选择文件
      </button>
      <button type="button" :aria-pressed="directory" @click="switchInput('directory')">
        导入目录
      </button>
      <button type="button" :aria-pressed="mode === 'ids'" @click="switchInput('ids')">
        DOI / arXiv
      </button>
    </div>
    <template v-if="mode === 'ids'">
      <label>
        DOI 或 arXiv 编号 · 每行一个
        <textarea
          v-model="identifiers"
          name="identifiers"
          rows="5"
          required
          placeholder="支持 DOI、arXiv 编号及对应的摘要页链接"
        ></textarea>
      </label>
      <small>将依次向 Crossref 或 arXiv 查询书目并保存到本地，保留版本编号。</small>
      <p v-if="summary" role="status">{{ summary }}</p>
      <p v-for="message in failed" :key="message" class="footnote">{{ message }}</p>
    </template>
    <label v-else :key="inputKey" class="file-box">
      {{ directory ? '按原目录建立文件夹' : '支持 PDF、BibTeX、RIS、JSON' }}
      <input
        v-if="directory"
        type="file"
        webkitdirectory
        multiple
        required
        name="directory"
        @change="select"
      />
      <input
        v-else
        type="file"
        multiple
        required
        name="papers"
        accept=".pdf,.bib,.bibtex,.ris,.json"
        @change="select"
      />
      <small v-if="files.length">已选 {{ files.length }} 个可导入文件</small>
      <small v-else>同时选择 Zotero 导出的书目和 PDF，导入前可核对配对结果。</small>
    </label>
    <p v-if="errors.length" class="footnote" role="alert">
      以下文件解析失败，继续导入将跳过这些文件。
    </p>
    <p v-for="(message, index) in errors" :key="'preview-' + index" class="footnote">
      {{ message }}
    </p>
    <PairPreview
      v-if="pairs.length"
      :entries="resolved"
      :pairs="pairs"
      :choices="choices"
      v-model:reuse="reuse"
      v-model:selected="selected"
    />
    <div class="destinations">
      <label>
        添加到项目
        <select v-model="targetProject">
          <option :value="undefined">不指定项目</option>
          <option v-for="p in db.projects" :key="p.id" :value="p.id">{{ p.name }}</option>
        </select>
      </label>
      <label>
        目标文件夹
        <select v-model="targetFolder">
          <option :value="undefined">根目录</option>
          <option v-for="f in folderTree(db.folders)" :key="f.id" :value="f.id">
            {{ f.name }}
          </option>
        </select>
      </label>
    </div>
    <RelationPicker title="导入标签" v-model="targetTags" :items="db.tags" />
    <p v-if="progress" role="status">{{ progress }}</p>
    <p v-for="(message, index) in failures" :key="index" class="footnote">{{ message }}</p>
    <template #actions>
      <button v-if="loading" class="btn" type="button" @click="stopPreview">停止核对</button>
      <button v-if="running" class="btn" type="button" @click="cancel">停止后续查询</button>
    </template>
  </EditorDialog>
</template>

<style scoped>
.destinations {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}
.paper-import-dialog :deep(.modal-actions) {
  position: sticky;
  bottom: 0;
  background: white;
  padding-top: 12px;
  padding-bottom: 14px;
  border-top: 1px solid var(--edge);
  flex-wrap: wrap;
}
@media (max-width: 480px) {
  .destinations {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
