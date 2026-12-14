<script setup lang="ts">
import { computed, ref, shallowRef } from 'vue'
import { libraryApi } from '../../api/library'
import { errorText } from '../../api/http'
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
const files = shallowRef<File[]>([])
const mode = ref<'files' | 'directory' | 'ids'>('files')
const directory = computed(() => mode.value === 'directory')
const { identifiers, summary, failed, running, cancel, importIds } = useIdentifierImport(db.reload)
const progress = ref('')
const failures = ref<string[]>([])
function switchInput(value: 'files' | 'directory' | 'ids') {
  if (value === mode.value) return
  mode.value = value
  files.value = []
  progress.value = ''
  failures.value = []
}
function select(event: Event) {
  files.value = [...((event.target as HTMLInputElement).files ?? [])].filter((f) =>
    /\.(pdf|bib|bibtex|ris|json)$/i.test(f.name),
  )
  progress.value = ''
  failures.value = []
}
async function submit() {
  if (mode.value === 'ids') {
    emit('imported', await importIds(targetProject.value, targetFolder.value, targetTags.value))
    return
  }
  if (!files.value.length) throw new Error('请选择 PDF、BibTeX、RIS 或 JSON 文件。')
  const folders = db.folders.slice()
  const errors: string[] = []
  let added = 0
  let duplicates = 0
  let i = 0
  for (const file of files.value) {
    progress.value = `正在导入 ${++i} / ${files.value.length}`
    try {
      let folder = targetFolder.value
      const names = file.webkitRelativePath.split('/').slice(0, -1)
      for (const name of names) {
        const parent_id = folder ?? null
        let match = folders.find((f) => f.name === name && f.parent_id === parent_id)
        if (!match) {
          match = await libraryApi.folder({ name, parent_id })
          folders.push(match)
        }
        folder = match.id
      }
      if (/\.pdf$/i.test(file.name)) {
        const p = await libraryApi.file(file, targetProject.value, folder, targetTags.value)
        if (p.duplicate) duplicates++
        else added++
      } else {
        const result = await libraryApi.bibliography(
          file,
          targetProject.value,
          folder,
          targetTags.value,
        )
        added += result.imported
        duplicates += result.duplicates
      }
    } catch (e) {
      errors.push(file.name + ' · ' + errorText(e))
    }
  }
  const summary = `新增 ${added} 篇，重复 ${duplicates} 篇`
  await db.reload()
  if (errors.length) {
    progress.value = summary
    failures.value = errors
    throw new Error(`${errors.length} 个文件导入失败`)
  }
  emit('imported', summary)
}
</script>
<template>
  <EditorDialog
    title="导入文献"
    :save="submit"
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
    <label v-else class="file-box">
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
    </label>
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
        <option v-for="f in folderTree(db.folders)" :key="f.id" :value="f.id">{{ f.name }}</option>
      </select>
    </label>
    <RelationPicker title="导入标签" v-model="targetTags" :items="db.tags" />
    <p v-if="progress" role="status">{{ progress }}</p>
    <p v-for="(message, index) in failures" :key="index" class="footnote">{{ message }}</p>
    <template #actions>
      <button v-if="running" class="btn" type="button" @click="cancel">停止后续查询</button>
    </template>
  </EditorDialog>
</template>
