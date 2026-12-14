<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Save, Plus, Download, Trash2 } from '@lucide/vue'
import { json, request, errorText } from '../../api/http'
import { send, download } from '../shared'
import { blank, templates, collections, type Kind, type Draft } from './types'
import Sources from './Sources.vue'
import MarkdownView from './MarkdownView.vue'
import '../workspace.css'
const props = defineProps<{ kind: Kind }>()
const route = useRoute()
const report = props.kind === 'report',
  label = report ? '报告' : '笔记'
const items = ref<Draft[]>([]),
  draft = ref<Draft>(blank(props.kind))
const list = ref<Awaited<ReturnType<typeof collections>>>([[], [], [], []])
const search = ref(''),
  mode = ref('编辑'),
  status = ref(''),
  format = ref(report ? 'docx' : 'md')
const matches = computed(() =>
  items.value.filter((x) => (x.title + x.body).toLowerCase().includes(search.value.toLowerCase())),
)
const storage = 'rf.draft.' + props.kind
const links = computed(() => [
  {
    field: 'papers' as const,
    label: '文献',
    options: list.value[0].map((p) => ({ id: p.id, name: p.title })),
  },
  { field: 'runs' as const, label: '实验', options: list.value[1] },
  { field: 'tags' as const, label: '标签', options: list.value[3] },
])
let saved = ''
function select(item = blank(props.kind), force = false) {
  if (!force && saved && JSON.stringify(draft.value) !== saved && !confirm('放弃本次修改？')) return
  saved = JSON.stringify(item)
  draft.value = JSON.parse(saved)
  status.value = ''
  mode.value = '编辑'
}
async function load() {
  items.value = await json('/documents?kind=' + props.kind)
}
onMounted(async () => {
  try {
    await load()
    list.value = await collections()
    const cached = sessionStorage.getItem(storage)
    const item = items.value.find((d) => d.id === Number(route.query.id))
    select(item || items.value[0], true)
    if (!item && cached) draft.value = JSON.parse(cached)
  } catch (e) {
    status.value = errorText(e)
  }
})
watch(draft, (value) => sessionStorage.setItem(storage, JSON.stringify(value)), { deep: true })
watch(
  () => route.query.id,
  (id) => select(items.value.find((d) => d.id === Number(id))),
)
async function save(exporting = false) {
  const id = draft.value.id
  if (!draft.value.title.trim()) {
    status.value = '请输入标题'
    return
  }
  try {
    const result = await send<Draft>(
      id ? '/documents/' + id : '/documents',
      draft.value,
      id ? 'PUT' : 'POST',
    )
    select(result, true)
    await load()
    status.value = '已保存'
    if (exporting)
      await download(
        '/documents/' + result.id + '/export?format=' + format.value,
        result.title + '.' + format.value,
      )
  } catch (e) {
    status.value = errorText(e)
  }
}
async function remove() {
  if (!confirm('删除《' + draft.value.title + '》？')) return
  try {
    await request('/documents/' + draft.value.id, { method: 'DELETE' })
    await load()
    select(items.value[0], true)
  } catch (e) {
    status.value = errorText(e)
  }
}
function references() {
  const entries = list.value[0].filter((p) => draft.value.papers.includes(p.id))
  const lines = entries.map(
    (p, i) =>
      '[' +
      (i + 1) +
      '] ' +
      [p.authors.join(', '), p.title, p.journal, p.year, p.doi || p.arxiv_id || p.url]
        .filter(Boolean)
        .join('. '),
  )
  if (lines.length) draft.value.body += '\n\n## 参考文献\n\n' + lines.join('\n\n')
}
</script>
<template>
  <section class="rf-stack">
    <h1>{{ report ? '成果中心' : '知识笔记' }}</h1>
    <div class="rf-grid">
      <aside class="rf-stack">
        <button class="btn primary" @click="select()">
          <Plus />
          新建{{ label }}
        </button>
        <input v-model="search" :placeholder="'搜索' + label" />
        <div class="rf-stack rf-scroll">
          <button
            v-for="item in matches"
            :key="item.id"
            class="rf-card"
            :class="{ selected: item.id === draft.id }"
            @click="select(item)"
          >
            <strong>{{ item.title }}</strong>
            <br />
            <small>{{ item.body.slice(0, 55) }}</small>
          </button>
        </div>
      </aside>
      <div class="rf-stack panel">
        <div class="rf-actions">
          <button
            v-for="option in ['编辑', '预览']"
            :key="option"
            class="btn"
            :class="{ primary: option === mode }"
            @click="mode = option"
          >
            {{ option }}
          </button>
          <select aria-label="所属项目" v-model="draft.project_id">
            <option :value="null">独立文档</option>
            <option v-for="p in list[2]" :key="p.id" :value="p.id">{{ p.name }}</option>
          </select>
          <button class="btn" @click="save()">
            <Save />
            保存{{ label }}
          </button>
          <button v-if="draft.id" class="icon" aria-label="删除文档" @click="remove">
            <Trash2 />
          </button>
        </div>
        <p role="status" v-if="status">{{ status }}</p>
        <template v-if="mode === '编辑'">
          <input v-model="draft.title" placeholder="文档标题" class="rf-title" />
          <div v-if="!draft.body" class="rf-actions">
            <small>插入模板</small>
            <button
              class="btn"
              v-for="(value, key) in templates"
              :key="key"
              @click="draft.body = value"
            >
              {{ key }}
            </button>
          </div>
          <textarea
            v-model="draft.body"
            aria-label="Markdown 正文"
            placeholder="支持 Markdown 和 $LaTeX$ 公式"
            rows="13"
          />
          <details v-for="link in links" :key="link.field">
            <summary>关联{{ link.label }} · {{ draft[link.field].length }}</summary>
            <div class="rf-actions">
              <label v-for="item in link.options" :key="item.id">
                <input type="checkbox" v-model="draft[link.field]" :value="item.id" />
                {{ item.name }}
              </label>
            </div>
            <button
              v-if="link.field === 'papers' && draft.papers.length"
              class="btn"
              @click="references"
            >
              插入参考文献
            </button>
          </details>
        </template>
        <template v-else>
          <h2>{{ draft.title }}</h2>
          <MarkdownView :body="draft.body" />
        </template>
        <Sources :items="draft.evidence" />
        <div class="rf-actions">
          <select v-model="format" aria-label="文档格式">
            <option value="docx">Word</option>
            <option value="pdf">PDF</option>
            <option value="md">Markdown</option>
          </select>
          <button class="btn" @click="save(true)">
            <Download />
            保存并导出
          </button>
        </div>
      </div>
    </div>
  </section>
</template>
<style scoped>
.rf-title {
  font-weight: 600;
  font-size: 19px;
}
summary {
  cursor: pointer;
  color: var(--body);
}
</style>
