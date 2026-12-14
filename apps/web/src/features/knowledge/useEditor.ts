import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { json, request, errorText } from '../../api/http'
import { send, download } from '../shared'
import { blank, collections, type Kind, type Draft } from './types'
export function useEditor(props: { kind: Kind }) {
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
    items.value.filter((x) =>
      (x.title + x.body).toLowerCase().includes(search.value.toLowerCase()),
    ),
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
    if (!force && saved && JSON.stringify(draft.value) !== saved && !confirm('放弃本次修改？'))
      return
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
  return {
    report,
    label,
    items,
    draft,
    list,
    search,
    mode,
    status,
    format,
    matches,
    links,
    select,
    save,
    remove,
    references,
  }
}
